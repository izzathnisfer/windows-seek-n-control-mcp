#!/usr/bin/env python
"""
Window Click Tool
Moves the cursor to a position within a window and performs clicks.

Coordinates are RELATIVE to the window (0,0 = top-left of window).

Usage:
    python click.py "window title" --x 100 --y 200              # Left click at (100, 200)
    python click.py "window title" --x 100 --y 200 --right      # Right click
    python click.py "window title" --x 100 --y 200 --double     # Double click
    python click.py "window title" --x 100 --y 200 --move-only  # Just move, no click
    
Examples:
    python click.py "notepad" --x 50 --y 100
    python click.py "file ex" --x 200 --y 300 --double
    python click.py "chrome" --x 100 --y 50 --right
"""

import argparse
import sys
import time
import ctypes
from ctypes import wintypes

try:
    import win32gui
    import win32api
    import win32con
except ImportError:
    print("Error: pywin32 is required. Install it with: pip install pywin32")
    sys.exit(1)


# Constants for mouse input
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_ABSOLUTE = 0x8000


def find_window_by_phrase(phrase: str) -> tuple[int, str] | None:
    """
    Find a window whose title contains the given phrase (case-insensitive).
    Returns tuple of (hwnd, window_title) or None if not found.
    """
    matching_windows = []
    
    def enum_callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title and phrase.lower() in title.lower():
                matching_windows.append((hwnd, title))
        return True
    
    win32gui.EnumWindows(enum_callback, None)
    
    if not matching_windows:
        return None
    
    return matching_windows[0]


def get_window_rect(hwnd: int) -> tuple[int, int, int, int]:
    """Get the window rectangle (left, top, right, bottom)."""
    return win32gui.GetWindowRect(hwnd)


def bring_window_to_front(hwnd: int) -> bool:
    """Bring the window to the foreground."""
    try:
        # If window is minimized, restore it
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            time.sleep(0.1)
        
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.05)
        return True
    except Exception as e:
        print(f"Warning: Could not bring window to front: {e}")
        return False


def move_cursor(x: int, y: int):
    """Move cursor to absolute screen position."""
    win32api.SetCursorPos((x, y))


def click(button: str = 'left', double: bool = False):
    """
    Perform a mouse click at the current cursor position.
    
    Args:
        button: 'left', 'right', or 'middle'
        double: If True, perform a double click
    """
    if button == 'left':
        down_event = win32con.MOUSEEVENTF_LEFTDOWN
        up_event = win32con.MOUSEEVENTF_LEFTUP
    elif button == 'right':
        down_event = win32con.MOUSEEVENTF_RIGHTDOWN
        up_event = win32con.MOUSEEVENTF_RIGHTUP
    elif button == 'middle':
        down_event = win32con.MOUSEEVENTF_MIDDLEDOWN
        up_event = win32con.MOUSEEVENTF_MIDDLEUP
    else:
        raise ValueError(f"Unknown button: {button}")
    
    clicks = 2 if double else 1
    
    for _ in range(clicks):
        win32api.mouse_event(down_event, 0, 0, 0, 0)
        time.sleep(0.01)
        win32api.mouse_event(up_event, 0, 0, 0, 0)
        if double:
            time.sleep(0.05)


def click_in_window(hwnd: int, rel_x: int, rel_y: int, 
                    button: str = 'left', double: bool = False,
                    move_only: bool = False) -> tuple[int, int]:
    """
    Move cursor to a position relative to the window and click.
    
    Args:
        hwnd: Window handle
        rel_x: X position relative to window's top-left
        rel_y: Y position relative to window's top-left
        button: 'left', 'right', or 'middle'
        double: If True, perform double click
        move_only: If True, only move cursor without clicking
        
    Returns:
        Tuple of absolute screen coordinates (x, y)
    """
    # Get window position
    left, top, right, bottom = get_window_rect(hwnd)
    
    # Calculate absolute screen position
    abs_x = left + rel_x
    abs_y = top + rel_y
    
    # Validate position is within window bounds
    if abs_x < left or abs_x > right:
        print(f"Warning: X position {rel_x} is outside window width ({right - left})")
    if abs_y < top or abs_y > bottom:
        print(f"Warning: Y position {rel_y} is outside window height ({bottom - top})")
    
    # Bring window to front
    bring_window_to_front(hwnd)
    
    # Move cursor
    move_cursor(abs_x, abs_y)
    time.sleep(0.05)  # Small delay after move
    
    # Click if requested
    if not move_only:
        click(button, double)
    
    return abs_x, abs_y


def list_windows():
    """List all visible windows with their titles."""
    print("\nAvailable windows:")
    
    def enum_callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title:
                left, top, right, bottom = win32gui.GetWindowRect(hwnd)
                width = right - left
                height = bottom - top
                print(f"  - '{title}' ({width}x{height})")
        return True
    
    win32gui.EnumWindows(enum_callback, None)


def main():
    parser = argparse.ArgumentParser(
        description='Move cursor and click within a window',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python click.py "notepad" --x 100 --y 200           # Left click at (100, 200)
  python click.py "file ex" --x 50 --y 100 --right    # Right click
  python click.py "chrome" --x 200 --y 50 --double    # Double click
  python click.py "explorer" --x 100 --y 100 --move-only  # Just move cursor
  
Coordinates are relative to the window's top-left corner.
        """
    )
    
    parser.add_argument('window', nargs='?', help='Window title phrase to search for')
    parser.add_argument('--x', type=int, required=False, help='X position relative to window')
    parser.add_argument('--y', type=int, required=False, help='Y position relative to window')
    parser.add_argument('--right', action='store_true', help='Perform right click instead of left')
    parser.add_argument('--middle', action='store_true', help='Perform middle click')
    parser.add_argument('--double', action='store_true', help='Perform double click')
    parser.add_argument('--move-only', action='store_true', help='Only move cursor, do not click')
    parser.add_argument('--list', action='store_true', help='List all visible windows')
    parser.add_argument('--info', action='store_true', help='Show window info (dimensions)')
    
    args = parser.parse_args()
    
    # List windows mode
    if args.list:
        list_windows()
        return
    
    # Validate window argument
    if not args.window:
        print("Error: Window title phrase is required")
        parser.print_help()
        sys.exit(1)
    
    # Find the window
    print(f"Searching for window containing: '{args.window}'")
    result = find_window_by_phrase(args.window)
    
    if not result:
        print(f"Error: No window found containing '{args.window}'")
        list_windows()
        sys.exit(1)
    
    hwnd, window_title = result
    left, top, right, bottom = get_window_rect(hwnd)
    width = right - left
    height = bottom - top
    
    print(f"Found window: '{window_title}'")
    print(f"  Position: ({left}, {top})")
    print(f"  Size: {width}x{height}")
    
    # Info mode - just show window info
    if args.info:
        return
    
    # Validate coordinates for click/move
    if args.x is None or args.y is None:
        print("\nError: Both --x and --y are required for click/move operations")
        print("Use --info to just see window information")
        sys.exit(1)
    
    # Determine button type
    if args.right:
        button = 'right'
    elif args.middle:
        button = 'middle'
    else:
        button = 'left'
    
    # Perform the action
    action = "Moving cursor to" if args.move_only else f"{'Double ' if args.double else ''}{button.capitalize()} clicking at"
    print(f"\n{action} window-relative position ({args.x}, {args.y})")
    
    abs_x, abs_y = click_in_window(
        hwnd, 
        args.x, 
        args.y, 
        button=button,
        double=args.double,
        move_only=args.move_only
    )
    
    print(f"Absolute screen position: ({abs_x}, {abs_y})")
    print("Done!")


if __name__ == '__main__':
    main()
