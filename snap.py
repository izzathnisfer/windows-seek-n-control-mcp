#!/usr/bin/env python
"""
Window Snapshot Tool
Captures a screenshot of a window matching the given title phrase, saves it as a PNG file,
and extracts any visible text to a corresponding TXT file using OCR.

Usage:
    python snap.py --"window title phrase"
    python snap.py "window title phrase"
    
Example:
    python snap.py --"file ex"     # Captures window containing "file ex" in title & extracts text
    python snap.py "notepad"       # Captures window containing "notepad" in title & extracts text
"""

import argparse
import sys
import os
import time
import ctypes
from ctypes import wintypes
from datetime import datetime

# Default save location
LOCATION_TO_SAVE = r"C:\Users\izzat\.gemini\antigravity\brain\40228b9e-03ed-4918-897e-2b3100e6d6b9"

try:
    import win32gui
    import win32ui
    import win32con
    import win32api
except ImportError:
    print("Error: pywin32 is required. Install it with: pip install pywin32")
    sys.exit(1)

try:
    from PIL import Image
except ImportError:
    print("Error: Pillow is required. Install it with: pip install Pillow")
    sys.exit(1)

try:
    import pytesseract
    # Auto-detect Tesseract path on Windows if not in PATH
    import shutil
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
except ImportError:
    print("Warning: pytesseract not installed. Text extraction disabled.")
    print("Install with: pip install pytesseract")
    print("Also install Tesseract OCR: https://github.com/tesseract-ocr/tesseract")
    pytesseract = None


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
    
    # Return the first match
    return matching_windows[0]


def capture_window(hwnd: int) -> Image.Image | None:
    """
    Capture a screenshot of the specified window.
    Returns a PIL Image object or None on failure.
    """
    try:
        # Get window dimensions
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        width = right - left
        height = bottom - top
        
        if width <= 0 or height <= 0:
            print("Error: Window has invalid dimensions")
            return None
        
        # Bring window to foreground for clean capture
        try:
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.1)  # Brief pause for window to render
        except Exception:
            pass  # Continue even if we can't bring to foreground
        
        # Get window device context
        hwnd_dc = win32gui.GetWindowDC(hwnd)
        mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
        save_dc = mfc_dc.CreateCompatibleDC()
        
        # Create bitmap
        bitmap = win32ui.CreateBitmap()
        bitmap.CreateCompatibleBitmap(mfc_dc, width, height)
        save_dc.SelectObject(bitmap)
        
        # Use PrintWindow for better capture (works with layered windows)
        # PW_RENDERFULLCONTENT = 2 for better compatibility
        result = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 2)
        
        if result == 0:
            # Fallback to BitBlt if PrintWindow fails
            save_dc.BitBlt((0, 0), (width, height), mfc_dc, (0, 0), win32con.SRCCOPY)
        
        # Convert to PIL Image
        bmp_info = bitmap.GetInfo()
        bmp_str = bitmap.GetBitmapBits(True)
        
        image = Image.frombuffer(
            'RGB',
            (bmp_info['bmWidth'], bmp_info['bmHeight']),
            bmp_str, 'raw', 'BGRX', 0, 1
        )
        
        # Cleanup
        win32gui.DeleteObject(bitmap.GetHandle())
        save_dc.DeleteDC()
        mfc_dc.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwnd_dc)
        
        return image
        
    except Exception as e:
        print(f"Error capturing window: {e}")
        return None


def sanitize_filename(title: str) -> str:
    """Remove invalid characters from filename."""
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        title = title.replace(char, '_')
    return title[:50]  # Limit length


def extract_text_from_image(image: Image.Image) -> str:
    """
    Extract text from an image using OCR (Tesseract).
    Returns extracted text or empty string if OCR is unavailable.
    """
    if pytesseract is None:
        return ""
    
    try:
        # Use pytesseract to extract text
        text = pytesseract.image_to_string(image)
        return text.strip()
    except Exception as e:
        print(f"Warning: Text extraction failed: {e}")
        return ""


def main():
    parser = argparse.ArgumentParser(
        description='Capture a screenshot of a window by title phrase and extract text (OCR)',
        usage='python snap.py "window title phrase" or python snap.py --"window title phrase"'
    )
    
    # Handle both --"phrase" and "phrase" formats
    if len(sys.argv) < 2:
        parser.print_help()
        sys.exit(1)
    
    # Extract the phrase from arguments
    raw_args = sys.argv[1:]
    phrase = None
    output_file = None
    
    i = 0
    while i < len(raw_args):
        arg = raw_args[i]
        
        # Handle --"phrase" format (appears as --phrase in argv)
        if arg.startswith('--'):
            phrase = arg[2:]  # Remove the --
        # Handle -o or --output for custom filename
        elif arg in ['-o', '--output']:
            if i + 1 < len(raw_args):
                output_file = raw_args[i + 1]
                i += 1
        # Handle plain phrase
        elif not arg.startswith('-'):
            phrase = arg
        
        i += 1
    
    if not phrase:
        print("Error: No window title phrase provided")
        parser.print_help()
        sys.exit(1)
    
    print(f"Searching for window containing: '{phrase}'")
    
    # Find the window
    result = find_window_by_phrase(phrase)
    
    if not result:
        print(f"Error: No window found containing '{phrase}'")
        print("\nAvailable windows:")
        
        def list_windows(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title:
                    print(f"  - {title}")
            return True
        
        win32gui.EnumWindows(list_windows, None)
        sys.exit(1)
    
    hwnd, window_title = result
    print(f"Found window: '{window_title}'")
    
    # Capture the window
    image = capture_window(hwnd)
    
    if not image:
        print("Error: Failed to capture window")
        sys.exit(1)
    
    # Generate output filename
    if not output_file:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = sanitize_filename(window_title)
        output_file = f"snap_{safe_title}_{timestamp}.png"
    
    # Prepend save location if not absolute path
    if not os.path.isabs(output_file):
        if not os.path.exists(LOCATION_TO_SAVE):
            try:
                os.makedirs(LOCATION_TO_SAVE)
            except Exception as e:
                print(f"Warning: Could not create save directory: {e}")
                
        if os.path.exists(LOCATION_TO_SAVE):
            output_file = os.path.join(LOCATION_TO_SAVE, output_file)

    # Ensure .png extension
    if not output_file.lower().endswith('.png'):
        output_file += '.png'
    
    # Save the image
    image.save(output_file, 'PNG')
    print(f"Screenshot saved: {output_file}")
    print(f"Dimensions: {image.width}x{image.height}")
    
    # Extract and save text
    if pytesseract is not None:
        print("Extracting text from image...")
        extracted_text = extract_text_from_image(image)
        
        if extracted_text:
            # Save text file with same base name
            text_file = output_file.rsplit('.', 1)[0] + '.txt'
            with open(text_file, 'w', encoding='utf-8') as f:
                f.write(extracted_text)
            print(f"Text saved: {text_file}")
            print(f"Characters extracted: {len(extracted_text)}")
        else:
            print("No text found in image")
    else:
        print("Text extraction skipped (pytesseract not installed)")


if __name__ == '__main__':
    main()
