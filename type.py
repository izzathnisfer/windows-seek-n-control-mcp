#!/usr/bin/env python
"""
Window Keyboard Tool
Types text and sends keystrokes to a window.

Usage:
    python type.py "window title" --text "Hello World"     # Type text
    python type.py "window title" --key enter              # Press Enter
    python type.py "window title" --key ctrl+c             # Key combination
    python type.py "window title" --text "test" --key enter  # Type and press Enter
    
Examples:
    python type.py "notepad" --text "Hello World!"
    python type.py "notepad" --key enter
    python type.py "notepad" --key ctrl+s
    python type.py "chrome" --key alt+f4
"""

import argparse
import sys
import time

try:
    import win32gui
    import win32api
    import win32con
except ImportError:
    print("Error: pywin32 is required. Install it with: pip install pywin32")
    sys.exit(1)

try:
    import ctypes
    from ctypes import wintypes
except ImportError:
    print("Error: ctypes is required")
    sys.exit(1)


# Virtual Key Codes
VK_CODES = {
    # Letters (auto-generated below)
    # Numbers
    '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
    '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
    
    # Function keys
    'f1': win32con.VK_F1, 'f2': win32con.VK_F2, 'f3': win32con.VK_F3,
    'f4': win32con.VK_F4, 'f5': win32con.VK_F5, 'f6': win32con.VK_F6,
    'f7': win32con.VK_F7, 'f8': win32con.VK_F8, 'f9': win32con.VK_F9,
    'f10': win32con.VK_F10, 'f11': win32con.VK_F11, 'f12': win32con.VK_F12,
    
    # Special keys
    'enter': win32con.VK_RETURN, 'return': win32con.VK_RETURN,
    'tab': win32con.VK_TAB,
    'space': win32con.VK_SPACE,
    'backspace': win32con.VK_BACK, 'back': win32con.VK_BACK,
    'delete': win32con.VK_DELETE, 'del': win32con.VK_DELETE,
    'insert': win32con.VK_INSERT, 'ins': win32con.VK_INSERT,
    'escape': win32con.VK_ESCAPE, 'esc': win32con.VK_ESCAPE,
    'home': win32con.VK_HOME,
    'end': win32con.VK_END,
    'pageup': win32con.VK_PRIOR, 'pgup': win32con.VK_PRIOR,
    'pagedown': win32con.VK_NEXT, 'pgdn': win32con.VK_NEXT,
    
    # Arrow keys
    'up': win32con.VK_UP,
    'down': win32con.VK_DOWN,
    'left': win32con.VK_LEFT,
    'right': win32con.VK_RIGHT,
    
    # Modifier keys
    'shift': win32con.VK_SHIFT,
    'ctrl': win32con.VK_CONTROL, 'control': win32con.VK_CONTROL,
    'alt': win32con.VK_MENU, 'menu': win32con.VK_MENU,
    'win': win32con.VK_LWIN, 'windows': win32con.VK_LWIN,
    'lwin': win32con.VK_LWIN, 'rwin': win32con.VK_RWIN,
    
    # Other common keys
    'capslock': win32con.VK_CAPITAL, 'caps': win32con.VK_CAPITAL,
    'numlock': win32con.VK_NUMLOCK,
    'scrolllock': win32con.VK_SCROLL,
    'printscreen': win32con.VK_SNAPSHOT, 'prtsc': win32con.VK_SNAPSHOT,
    'pause': win32con.VK_PAUSE,
    
    # Punctuation (using VK codes - raw hex values)
    'plus': 0xBB,      # VK_OEM_PLUS
    'minus': 0xBD,     # VK_OEM_MINUS
    'comma': 0xBC,     # VK_OEM_COMMA
    'period': 0xBE,    # VK_OEM_PERIOD
}

# Add letter keys A-Z
for i, letter in enumerate('abcdefghijklmnopqrstuvwxyz'):
    VK_CODES[letter] = 0x41 + i


# Input structure for SendInput (properly sized for 64-bit Windows)
class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ('wVk', wintypes.WORD),
        ('wScan', wintypes.WORD),
        ('dwFlags', wintypes.DWORD),
        ('time', wintypes.DWORD),
        ('dwExtraInfo', ctypes.POINTER(ctypes.c_ulong))
    ]

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ('dx', wintypes.LONG),
        ('dy', wintypes.LONG),
        ('mouseData', wintypes.DWORD),
        ('dwFlags', wintypes.DWORD),
        ('time', wintypes.DWORD),
        ('dwExtraInfo', ctypes.POINTER(ctypes.c_ulong))
    ]

class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ('uMsg', wintypes.DWORD),
        ('wParamL', wintypes.WORD),
        ('wParamH', wintypes.WORD)
    ]

class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ('mi', MOUSEINPUT),
        ('ki', KEYBDINPUT),
        ('hi', HARDWAREINPUT)
    ]

class INPUT(ctypes.Structure):
    _fields_ = [
        ('type', wintypes.DWORD),
        ('_input', _INPUT_UNION)
    ]

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008


def find_window_by_phrase(phrase: str) -> tuple[int, str] | None:
    """Find a window whose title contains the given phrase."""
    matching_windows = []
    
    def enum_callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title and phrase.lower() in title.lower():
                matching_windows.append((hwnd, title))
        return True
    
    win32gui.EnumWindows(enum_callback, None)
    return matching_windows[0] if matching_windows else None


def bring_window_to_front(hwnd: int) -> bool:
    """Bring the window to the foreground."""
    try:
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            time.sleep(0.5)
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(1.0)  # Wait for window to fully focus
        return True
    except Exception as e:
        print(f"Warning: Could not bring window to front: {e}")
        return False


def send_key(vk_code: int, key_up: bool = False):
    """Send a single key event."""
    extra = ctypes.c_ulong(0)
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp._input.ki.wVk = vk_code
    inp._input.ki.wScan = 0
    inp._input.ki.dwFlags = KEYEVENTF_KEYUP if key_up else 0
    inp._input.ki.time = 0
    inp._input.ki.dwExtraInfo = ctypes.pointer(extra)
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def send_unicode_char(char: str):
    """Send a single Unicode character."""
    extra = ctypes.c_ulong(0)
    
    # Key down
    inp_down = INPUT()
    inp_down.type = INPUT_KEYBOARD
    inp_down._input.ki.wVk = 0
    inp_down._input.ki.wScan = ord(char)
    inp_down._input.ki.dwFlags = KEYEVENTF_UNICODE
    inp_down._input.ki.time = 0
    inp_down._input.ki.dwExtraInfo = ctypes.pointer(extra)
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp_down), ctypes.sizeof(INPUT))
    
    time.sleep(0.01)
    
    # Key up
    inp_up = INPUT()
    inp_up.type = INPUT_KEYBOARD
    inp_up._input.ki.wVk = 0
    inp_up._input.ki.wScan = ord(char)
    inp_up._input.ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
    inp_up._input.ki.time = 0
    inp_up._input.ki.dwExtraInfo = ctypes.pointer(extra)
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp_up), ctypes.sizeof(INPUT))


def press_key(key_name: str):
    """Press and release a single key."""
    key_lower = key_name.lower()
    
    if key_lower in VK_CODES:
        vk = VK_CODES[key_lower]
        send_key(vk, key_up=False)
        time.sleep(0.01)
        send_key(vk, key_up=True)
    else:
        print(f"Warning: Unknown key '{key_name}'")


def press_key_combo(combo: str):
    """
    Press a key combination like 'ctrl+c' or 'ctrl+shift+s'.
    """
    parts = [p.strip().lower() for p in combo.split('+')]
    
    if not parts:
        return
    
    # Identify modifiers and the main key
    modifiers = []
    main_key = None
    
    modifier_names = {'ctrl', 'control', 'alt', 'shift', 'win', 'windows', 'lwin', 'rwin'}
    
    for part in parts:
        if part in modifier_names:
            modifiers.append(part)
        else:
            main_key = part
    
    # Press modifiers down
    for mod in modifiers:
        if mod in VK_CODES:
            send_key(VK_CODES[mod], key_up=False)
            time.sleep(0.01)
    
    # Press and release main key
    if main_key:
        if main_key in VK_CODES:
            send_key(VK_CODES[main_key], key_up=False)
            time.sleep(0.01)
            send_key(VK_CODES[main_key], key_up=True)
        else:
            # Try as single character
            if len(main_key) == 1:
                send_unicode_char(main_key)
            else:
                print(f"Warning: Unknown key '{main_key}'")
    
    time.sleep(0.01)
    
    # Release modifiers (in reverse order)
    for mod in reversed(modifiers):
        if mod in VK_CODES:
            send_key(VK_CODES[mod], key_up=True)
            time.sleep(0.01)


def type_text(text: str, delay: float = 2):
    """
    Type a string of text using Unicode input.
    """
    for char in text:
        if char == '\n':
            press_key('enter')
        elif char == '\t':
            press_key('tab')
        else:
            send_unicode_char(char)
        time.sleep(delay)


def list_keys():
    """Print all available key names."""
    print("\nAvailable key names:")
    
    categories = {
        'Modifiers': ['ctrl', 'alt', 'shift', 'win'],
        'Navigation': ['up', 'down', 'left', 'right', 'home', 'end', 'pageup', 'pagedown'],
        'Editing': ['enter', 'tab', 'space', 'backspace', 'delete', 'insert'],
        'Function': ['f1', 'f2', 'f3', 'f4', 'f5', 'f6', 'f7', 'f8', 'f9', 'f10', 'f11', 'f12'],
        'Other': ['escape', 'capslock', 'numlock', 'printscreen', 'pause'],
    }
    
    for category, keys in categories.items():
        print(f"\n  {category}:")
        print(f"    {', '.join(keys)}")
    
    print("\n  Letters: a-z")
    print("  Numbers: 0-9")
    print("\nKey combinations use '+': ctrl+c, ctrl+shift+s, alt+f4")


def list_windows():
    """List all visible windows."""
    print("\nAvailable windows:")
    
    def enum_callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title:
                print(f"  - {title}")
        return True
    
    win32gui.EnumWindows(enum_callback, None)


def main():
    parser = argparse.ArgumentParser(
        description='Type text and send keystrokes to a window',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python type.py "notepad" --text "Hello World!"
  python type.py "notepad" --key enter
  python type.py "notepad" --key ctrl+s
  python type.py "notepad" --text "test" --key enter
  python type.py "chrome" --key ctrl+t
  python type.py --keys  # List all available keys
        """
    )
    
    parser.add_argument('window', nargs='?', help='Window title phrase')
    parser.add_argument('--text', '-t', help='Text to type')
    parser.add_argument('--key', '-k', action='append', help='Key or key combo to press (can use multiple)')
    parser.add_argument('--delay', type=float, default=0.05, help='Delay between keystrokes (default: 0.02s)')
    parser.add_argument('--keys', action='store_true', help='List all available key names')
    parser.add_argument('--list', action='store_true', help='List all visible windows')
    
    args = parser.parse_args()
    
    # List keys mode
    if args.keys:
        list_keys()
        return
    
    # List windows mode
    if args.list:
        list_windows()
        return
    
    # Validate window argument
    if not args.window:
        print("Error: Window title phrase is required")
        parser.print_help()
        sys.exit(1)
    
    # Validate we have something to do
    if not args.text and not args.key:
        print("Error: Either --text or --key is required")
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
    print(f"Found window: '{window_title}'")
    
    # Bring window to front
    if not bring_window_to_front(hwnd):
        print("Warning: Window may not be in focus")
    
    # Type text if provided
    if args.text:
        print(f"Typing: '{args.text}'")
        type_text(args.text, delay=args.delay)
    
    # Press keys if provided
    if args.key:
        for key in args.key:
            if '+' in key:
                print(f"Pressing combo: {key}")
                press_key_combo(key)
            else:
                print(f"Pressing key: {key}")
                press_key(key)
            time.sleep(0.05)
    
    print("Done!")


if __name__ == '__main__':
    main()
