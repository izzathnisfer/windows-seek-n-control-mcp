# Gemini MCP Client Test Report

Generated at: 2026-01-07T16:37:39.912778


## TEST 1: Basic Gemini API Call

- Using key: `AIzaSyCj...lhOc`
- **PASS** - Response: Hello, test successful!

## TEST 2: MCP Server Connection

- Connecting to: `http://127.0.0.1:8000/sse`
- **PASS** - Found 6 tools:
  - `list_windows`
  - `get_window_info`
  - `snap_window`
  - `click_window`
  - `type_in_window`
  - `get_available_keys`

## TEST 3: Direct MCP Tool Call (list_windows)

- **PASS** - Tool executed successfully!
- Result preview: `meta=None content=[TextContent(type='text', text='{\n  "success": true,\n  "count": 7,\n  "windows": [\n    {\n      "title": "windows-seek-n-control - Antigravity - .gitignore",\n      "width": 1376,\n      "height": 736,\n      "x": -8,\n      "y": -8\n    },\n    {\n      "title": "Google Gemini ...`

## TEST 4: Gemini + MCP Integration

- Sending prompt: 'List all windows on my desktop'
- **PASS** - Response received!
- Response: Here are the windows currently open on your desktop:

*   **windows-seek-n-control - Antigravity - .gitignore**: Width: 1376, Height: 736, X: -8, Y: -8
*   **Google Gemini - Google Chrome**: Width: 2356, Height: 1048, X: -2348, Y: 341
*   **Google AI Studio - Google Chrome**: Width: 1376, Height: 736, X: -8, Y: -8
*   **Untitled - Notepad**: Width: 160, Height: 28, X: -32000, Y: -32000
*   **spacedesk Non-Commercial Viewer connected**: Width: 160, Height: 28, X: -32000, Y: -32000
*   **Windows I...

## TEST 5: API Key Rotation Mechanism

- Initialized with 2 keys
- Starting key index: 0
- Rotation log: ['Rotation 1: index = 1', 'Rotation 2: index = 0', 'Rotation 3: index = 1']
- **PASS** - Circular rotation works correctly

---

## Summary

| Test | Result |
|------|--------|
| Basic API | PASS |
| MCP Connection | PASS |
| Direct MCP Tool | PASS |
| Gemini + MCP | PASS |
| Key Rotation | PASS |

**Total: 5/5 tests passed**
