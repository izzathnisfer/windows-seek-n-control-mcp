#!/usr/bin/env python
"""
Windows Seek-n-Control MCP Server

An industry-standard MCP (Model Context Protocol) server that provides Windows
desktop automation tools for AI agents. Enables LLMs to:
- Capture screenshots and extract text via OCR
- Click at positions within windows
- Type text and send keystrokes
- List and query window information

Usage:
    # Direct execution (stdio transport)
    python server.py
    
    # With MCP development tools
    uv run mcp dev server.py
    
    # Install in Claude Desktop
    uv run mcp install server.py --name "Windows Control"
"""

import os
import sys
import time
import base64
from datetime import datetime
from typing import Optional
from io import BytesIO

# Ensure we can import from the same directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    print("Error: MCP SDK not installed. Install with: pip install 'mcp[cli]'", file=sys.stderr)
    sys.exit(1)

try:
    import win32gui
    import win32ui
    import win32con
    import win32api
except ImportError:
    print("Error: pywin32 is required. Install with: pip install pywin32", file=sys.stderr)
    sys.exit(1)

try:
    from PIL import Image
except ImportError:
    print("Error: Pillow is required. Install with: pip install Pillow", file=sys.stderr)
    sys.exit(1)

try:
    import pytesseract
    import shutil
    # Auto-detect Tesseract path on Windows
    if not shutil.which("tesseract"):
        possible_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")
        ]
        for path in possible_paths:
            if os.path.exists(path):
                pytesseract.pytesseract.tesseract_cmd = path
                break
    OCR_AVAILABLE = True
except ImportError:
    pytesseract = None
    OCR_AVAILABLE = False

import ctypes
from ctypes import wintypes

# ============================================================================
# MCP Server Setup
# ============================================================================

mcp = FastMCP("Windows Seek-n-Control")

# ============================================================================
# Helper Functions (from existing CLI tools)
# ============================================================================

def find_window_by_phrase(phrase: str) -> tuple[int, str] | None:
    """Find a window whose title contains the given phrase (case-insensitive)."""
    matching_windows = []
    
    def enum_callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title and phrase.lower() in title.lower():
                matching_windows.append((hwnd, title))
        return True
    
    win32gui.EnumWindows(enum_callback, None)
    return matching_windows[0] if matching_windows else None


def get_all_windows() -> list[dict]:
    """Get all visible windows with their info."""
    windows = []
    
    def enum_callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title:
                left, top, right, bottom = win32gui.GetWindowRect(hwnd)
                windows.append({
                    "title": title,
                    "width": right - left,
                    "height": bottom - top,
                    "x": left,
                    "y": top
                })
        return True
    
    win32gui.EnumWindows(enum_callback, None)
    return windows


def bring_window_to_front(hwnd: int) -> bool:
    """Bring the window to the foreground."""
    try:
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            time.sleep(0.1)
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.05)
        return True
    except Exception:
        return False


def capture_window(hwnd: int) -> Image.Image | None:
    """Capture a screenshot of the specified window."""
    try:
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        width = right - left
        height = bottom - top
        
        if width <= 0 or height <= 0:
            return None
        
        try:
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.1)
        except Exception:
            pass
        
        hwnd_dc = win32gui.GetWindowDC(hwnd)
        mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
        save_dc = mfc_dc.CreateCompatibleDC()
        
        bitmap = win32ui.CreateBitmap()
        bitmap.CreateCompatibleBitmap(mfc_dc, width, height)
        save_dc.SelectObject(bitmap)
        
        result = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 2)
        
        if result == 0:
            save_dc.BitBlt((0, 0), (width, height), mfc_dc, (0, 0), win32con.SRCCOPY)
        
        bmp_info = bitmap.GetInfo()
        bmp_str = bitmap.GetBitmapBits(True)
        
        image = Image.frombuffer(
            'RGB',
            (bmp_info['bmWidth'], bmp_info['bmHeight']),
            bmp_str, 'raw', 'BGRX', 0, 1
        )
        
        win32gui.DeleteObject(bitmap.GetHandle())
        save_dc.DeleteDC()
        mfc_dc.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwnd_dc)
        
        return image
        
    except Exception:
        return None


def extract_text_from_image(image: Image.Image) -> str:
    """Extract text from an image using OCR."""
    if not OCR_AVAILABLE or pytesseract is None:
        return ""
    try:
        return pytesseract.image_to_string(image).strip()
    except Exception:
        return ""


# Virtual Key Codes for keyboard input
VK_CODES = {
    '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
    '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
    'f1': win32con.VK_F1, 'f2': win32con.VK_F2, 'f3': win32con.VK_F3,
    'f4': win32con.VK_F4, 'f5': win32con.VK_F5, 'f6': win32con.VK_F6,
    'f7': win32con.VK_F7, 'f8': win32con.VK_F8, 'f9': win32con.VK_F9,
    'f10': win32con.VK_F10, 'f11': win32con.VK_F11, 'f12': win32con.VK_F12,
    'enter': win32con.VK_RETURN, 'return': win32con.VK_RETURN,
    'tab': win32con.VK_TAB, 'space': win32con.VK_SPACE,
    'backspace': win32con.VK_BACK, 'delete': win32con.VK_DELETE,
    'insert': win32con.VK_INSERT, 'escape': win32con.VK_ESCAPE,
    'esc': win32con.VK_ESCAPE, 'home': win32con.VK_HOME,
    'end': win32con.VK_END, 'pageup': win32con.VK_PRIOR,
    'pagedown': win32con.VK_NEXT, 'up': win32con.VK_UP,
    'down': win32con.VK_DOWN, 'left': win32con.VK_LEFT,
    'right': win32con.VK_RIGHT, 'shift': win32con.VK_SHIFT,
    'ctrl': win32con.VK_CONTROL, 'control': win32con.VK_CONTROL,
    'alt': win32con.VK_MENU, 'win': win32con.VK_LWIN,
    'capslock': win32con.VK_CAPITAL, 'numlock': win32con.VK_NUMLOCK,
    'printscreen': win32con.VK_SNAPSHOT, 'pause': win32con.VK_PAUSE,
}

# Add letter keys A-Z
for i, letter in enumerate('abcdefghijklmnopqrstuvwxyz'):
    VK_CODES[letter] = 0x41 + i


# Input structures for SendInput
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
    
    inp_down = INPUT()
    inp_down.type = INPUT_KEYBOARD
    inp_down._input.ki.wVk = 0
    inp_down._input.ki.wScan = ord(char)
    inp_down._input.ki.dwFlags = KEYEVENTF_UNICODE
    inp_down._input.ki.time = 0
    inp_down._input.ki.dwExtraInfo = ctypes.pointer(extra)
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp_down), ctypes.sizeof(INPUT))
    
    time.sleep(0.01)
    
    inp_up = INPUT()
    inp_up.type = INPUT_KEYBOARD
    inp_up._input.ki.wVk = 0
    inp_up._input.ki.wScan = ord(char)
    inp_up._input.ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
    inp_up._input.ki.time = 0
    inp_up._input.ki.dwExtraInfo = ctypes.pointer(extra)
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp_up), ctypes.sizeof(INPUT))


def press_key_combo(combo: str):
    """Press a key combination like 'ctrl+c' or 'ctrl+shift+s'."""
    parts = [p.strip().lower() for p in combo.split('+')]
    
    if not parts:
        return
    
    modifiers = []
    main_key = None
    modifier_names = {'ctrl', 'control', 'alt', 'shift', 'win'}
    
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
        elif len(main_key) == 1:
            send_unicode_char(main_key)
    
    time.sleep(0.01)
    
    # Release modifiers
    for mod in reversed(modifiers):
        if mod in VK_CODES:
            send_key(VK_CODES[mod], key_up=True)
            time.sleep(0.01)


def type_text(text: str, delay: float = 0.02):
    """Type a string of text using Unicode input."""
    for char in text:
        if char == '\n':
            send_key(VK_CODES['enter'], key_up=False)
            time.sleep(0.01)
            send_key(VK_CODES['enter'], key_up=True)
        elif char == '\t':
            send_key(VK_CODES['tab'], key_up=False)
            time.sleep(0.01)
            send_key(VK_CODES['tab'], key_up=True)
        else:
            send_unicode_char(char)
        time.sleep(delay)


def perform_click(x: int, y: int, button: str = 'left', double: bool = False):
    """Perform a mouse click at absolute screen position."""
    win32api.SetCursorPos((x, y))
    time.sleep(0.05)
    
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
        down_event = win32con.MOUSEEVENTF_LEFTDOWN
        up_event = win32con.MOUSEEVENTF_LEFTUP
    
    clicks = 2 if double else 1
    for _ in range(clicks):
        win32api.mouse_event(down_event, 0, 0, 0, 0)
        time.sleep(0.01)
        win32api.mouse_event(up_event, 0, 0, 0, 0)
        if double:
            time.sleep(0.05)


# ============================================================================
# MCP Tools
# ============================================================================

@mcp.tool()
def list_windows() -> dict:
    """
    List all visible windows on the desktop.
    
    Returns a list of all visible windows with their titles, dimensions, and positions.
    Use this to discover what windows are available before interacting with them.
    
    Returns:
        Dictionary with 'windows' list containing window info (title, width, height, x, y)
    """
    windows = get_all_windows()
    return {
        "success": True,
        "count": len(windows),
        "windows": windows
    }


@mcp.tool()
def get_window_info(window_title: str) -> dict:
    """
    Get detailed information about a specific window.
    
    Args:
        window_title: Partial or full window title to search for (case-insensitive)
    
    Returns:
        Dictionary with window details including title, position, and dimensions
    """
    result = find_window_by_phrase(window_title)
    
    if not result:
        return {
            "success": False,
            "error": f"No window found matching '{window_title}'"
        }
    
    hwnd, title = result
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    
    return {
        "success": True,
        "window": {
            "title": title,
            "x": left,
            "y": top,
            "width": right - left,
            "height": bottom - top,
            "is_minimized": win32gui.IsIconic(hwnd),
            "is_visible": win32gui.IsWindowVisible(hwnd)
        }
    }


@mcp.tool()
def snap_window(
    window_title: str,
    extract_text: bool = True,
    output_path: Optional[str] = None
) -> dict:
    """
    Capture a screenshot of a window and optionally extract text via OCR.
    
    Args:
        window_title: Partial or full window title to search for (case-insensitive)
        extract_text: Whether to perform OCR text extraction (default: True)
        output_path: Optional path to save the screenshot PNG file
    
    Returns:
        Dictionary with screenshot data (base64), extracted text, and file path if saved
    """
    result = find_window_by_phrase(window_title)
    
    if not result:
        return {
            "success": False,
            "error": f"No window found matching '{window_title}'"
        }
    
    hwnd, title = result
    image = capture_window(hwnd)
    
    if not image:
        return {
            "success": False,
            "error": "Failed to capture window screenshot"
        }
    
    # Extract text if requested
    extracted_text = ""
    if extract_text and OCR_AVAILABLE:
        extracted_text = extract_text_from_image(image)
    
    # Convert image to base64
    buffer = BytesIO()
    image.save(buffer, format='PNG')
    image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
    
    response = {
        "success": True,
        "window_title": title,
        "width": image.width,
        "height": image.height,
        "image_base64": image_base64,
        "ocr_available": OCR_AVAILABLE
    }
    
    if extract_text:
        response["extracted_text"] = extracted_text
        response["text_length"] = len(extracted_text)
    
    # Save to file if path provided
    if output_path:
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
            image.save(output_path, 'PNG')
            response["saved_to"] = output_path
            
            # Save text file alongside if text was extracted
            if extract_text and extracted_text:
                text_path = output_path.rsplit('.', 1)[0] + '.txt'
                with open(text_path, 'w', encoding='utf-8') as f:
                    f.write(extracted_text)
                response["text_saved_to"] = text_path
        except Exception as e:
            response["save_error"] = str(e)
    
    return response


@mcp.tool()
def click_window(
    window_title: str,
    x: int,
    y: int,
    button: str = "left",
    double_click: bool = False,
    move_only: bool = False
) -> dict:
    """
    Click at a position within a window. Coordinates are relative to the window's top-left corner.
    
    Args:
        window_title: Partial or full window title to search for (case-insensitive)
        x: X coordinate relative to window's top-left corner (0 = left edge)
        y: Y coordinate relative to window's top-left corner (0 = top edge)
        button: Mouse button to click - 'left', 'right', or 'middle' (default: 'left')
        double_click: Whether to perform a double-click (default: False)
        move_only: Only move cursor without clicking (default: False)
    
    Returns:
        Dictionary with click result including absolute screen coordinates
    """
    result = find_window_by_phrase(window_title)
    
    if not result:
        return {
            "success": False,
            "error": f"No window found matching '{window_title}'"
        }
    
    hwnd, title = result
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    width = right - left
    height = bottom - top
    
    # Calculate absolute position
    abs_x = left + x
    abs_y = top + y
    
    # Validate coordinates
    warnings = []
    if x < 0 or x > width:
        warnings.append(f"X coordinate {x} is outside window width {width}")
    if y < 0 or y > height:
        warnings.append(f"Y coordinate {y} is outside window height {height}")
    
    # Bring window to front
    bring_window_to_front(hwnd)
    time.sleep(0.1)
    
    # Perform action
    if move_only:
        win32api.SetCursorPos((abs_x, abs_y))
        action = "moved"
    else:
        perform_click(abs_x, abs_y, button, double_click)
        action = f"{'double ' if double_click else ''}{button} clicked"
    
    response = {
        "success": True,
        "window_title": title,
        "action": action,
        "relative_position": {"x": x, "y": y},
        "absolute_position": {"x": abs_x, "y": abs_y},
        "window_size": {"width": width, "height": height}
    }
    
    if warnings:
        response["warnings"] = warnings
    
    return response


@mcp.tool()
def type_in_window(
    window_title: str,
    text: Optional[str] = None,
    keys: Optional[list[str]] = None,
    delay: float = 0.02
) -> dict:
    """
    Type text or send keystrokes to a window.
    
    Args:
        window_title: Partial or full window title to search for (case-insensitive)
        text: Text string to type (supports Unicode)
        keys: List of keys or key combinations to press (e.g., ['enter', 'ctrl+s', 'alt+f4'])
        delay: Delay between keystrokes in seconds (default: 0.02)
    
    Available keys: enter, tab, space, backspace, delete, escape, home, end, 
                   pageup, pagedown, up, down, left, right, f1-f12,
                   ctrl, alt, shift, win, a-z, 0-9
    
    Key combinations use '+': ctrl+c, ctrl+shift+s, alt+f4
    
    Returns:
        Dictionary with typing result
    """
    if not text and not keys:
        return {
            "success": False,
            "error": "Either 'text' or 'keys' must be provided"
        }
    
    result = find_window_by_phrase(window_title)
    
    if not result:
        return {
            "success": False,
            "error": f"No window found matching '{window_title}'"
        }
    
    hwnd, title = result
    
    # Bring window to front and wait for focus
    bring_window_to_front(hwnd)
    time.sleep(0.3)
    
    actions = []
    
    # Type text if provided
    if text:
        type_text(text, delay=delay)
        actions.append(f"Typed {len(text)} characters")
    
    # Press keys if provided
    if keys:
        for key in keys:
            if '+' in key:
                press_key_combo(key)
                actions.append(f"Pressed combo: {key}")
            else:
                key_lower = key.lower()
                if key_lower in VK_CODES:
                    send_key(VK_CODES[key_lower], key_up=False)
                    time.sleep(0.01)
                    send_key(VK_CODES[key_lower], key_up=True)
                    actions.append(f"Pressed key: {key}")
                else:
                    actions.append(f"Unknown key: {key}")
            time.sleep(0.05)
    
    return {
        "success": True,
        "window_title": title,
        "actions": actions
    }


@mcp.tool()
def get_available_keys() -> dict:
    """
    Get a list of all available key names for the type_in_window tool.
    
    Returns:
        Dictionary with categorized key names
    """
    return {
        "success": True,
        "keys": {
            "modifiers": ["ctrl", "alt", "shift", "win"],
            "navigation": ["up", "down", "left", "right", "home", "end", "pageup", "pagedown"],
            "editing": ["enter", "tab", "space", "backspace", "delete", "insert", "escape"],
            "function": ["f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12"],
            "other": ["capslock", "numlock", "printscreen", "pause"],
            "letters": "a-z",
            "numbers": "0-9"
        },
        "usage": "Key combinations use '+': ctrl+c, ctrl+shift+s, alt+f4"
    }


# ============================================================================
# Entry Point
# ============================================================================

def main():
    """Run the MCP server.
    
    Supports two transport modes:
    - stdio (default): Standard input/output for MCP clients like Claude Desktop
    - sse: HTTP Server-Sent Events for network access
    
    Usage:
        # Default stdio mode
        python server.py
        
        # SSE mode on localhost:8000
        python server.py --transport sse
        
        # SSE mode on custom host/port
        python server.py --transport sse --host 0.0.0.0 --port 8080
    """
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Windows Seek-n-Control MCP Server",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python server.py                              # stdio mode (default)
  python server.py --transport sse              # HTTP on localhost:8000
  python server.py --transport sse --port 8080  # HTTP on localhost:8080
  python server.py --transport sse --host 0.0.0.0  # Accessible on LAN
        """
    )
    parser.add_argument(
        "--transport", 
        choices=["stdio", "sse"], 
        default="stdio",
        help="Transport mode: 'stdio' for MCP clients, 'sse' for HTTP access (default: stdio)"
    )
    parser.add_argument(
        "--host", 
        default="127.0.0.1",
        help="Host to bind to for SSE transport (default: 127.0.0.1, use 0.0.0.0 for LAN access)"
    )
    parser.add_argument(
        "--port", 
        type=int, 
        default=8000,
        help="Port for SSE transport (default: 8000)"
    )
    
    args = parser.parse_args()
    
    if args.transport == "sse":
        import uvicorn
        print(f"Starting MCP server with SSE transport on http://{args.host}:{args.port}")
        print(f"SSE endpoint: http://{args.host}:{args.port}/sse")
        print("Press Ctrl+C to stop the server")
        # Get the SSE ASGI app from FastMCP and run it with uvicorn
        uvicorn.run(mcp.sse_app(), host=args.host, port=args.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
