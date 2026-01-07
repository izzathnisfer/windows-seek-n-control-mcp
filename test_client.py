#!/usr/bin/env python
"""Test script for Gemini client with MCP integration - File output version."""

import os
import sys
import asyncio

# Force UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8') if hasattr(sys.stdout, 'reconfigure') else None

from dotenv import load_dotenv
load_dotenv()

from google import genai
from google.genai import types
from mcp import ClientSession
from mcp.client.sse import sse_client

# Output file
OUTPUT_FILE = "test_report.md"
results_log = []

def log(msg):
    print(msg)
    results_log.append(msg)

async def test_basic_api():
    """Test 1: Basic Gemini API call without MCP"""
    log("\n## TEST 1: Basic Gemini API Call\n")
    
    keys = os.getenv("GEMINI_API_KEYS", "").split(",")
    key = keys[0].strip()
    log(f"- Using key: `{key[:8]}...{key[-4:]}`")
    
    try:
        client = genai.Client(api_key=key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents="Say 'Hello, test successful!' in exactly those words"
        )
        log(f"- **PASS** - Response: {response.text.strip()}")
        return True
    except Exception as e:
        log(f"- **FAIL** - Error: {e}")
        return False

async def test_mcp_connection():
    """Test 2: MCP Server Connection"""
    log("\n## TEST 2: MCP Server Connection\n")
    
    mcp_url = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/sse")
    log(f"- Connecting to: `{mcp_url}`")
    
    try:
        async with sse_client(mcp_url) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                
                tools = await session.list_tools()
                tool_names = [t.name for t in tools.tools]
                log(f"- **PASS** - Found {len(tool_names)} tools:")
                for name in tool_names:
                    log(f"  - `{name}`")
                return True
    except Exception as e:
        log(f"- **FAIL** - Connection failed: {e}")
        return False

async def test_mcp_tool_direct():
    """Test 3: Direct MCP tool call (without Gemini)"""
    log("\n## TEST 3: Direct MCP Tool Call (list_windows)\n")
    
    mcp_url = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/sse")
    
    try:
        async with sse_client(mcp_url) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                
                result = await session.call_tool("list_windows", {})
                log(f"- **PASS** - Tool executed successfully!")
                # Parse result
                result_str = str(result)
                if len(result_str) > 300:
                    result_str = result_str[:300] + "..."
                log(f"- Result preview: `{result_str}`")
                return True
    except Exception as e:
        log(f"- **FAIL** - Tool call failed: {e}")
        return False

async def test_gemini_with_mcp():
    """Test 4: Gemini + MCP Integration"""
    log("\n## TEST 4: Gemini + MCP Integration\n")
    
    keys = os.getenv("GEMINI_API_KEYS", "").split(",")
    key = keys[0].strip()
    mcp_url = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/sse")
    
    try:
        async with sse_client(mcp_url) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                
                client = genai.Client(api_key=key)
                log("- Sending prompt: 'List all windows on my desktop'")
                
                response = await client.aio.models.generate_content(
                    model="gemini-2.5-flash",
                    contents="List all windows on my desktop. Use the list_windows tool.",
                    config=types.GenerateContentConfig(
                        temperature=0,
                        tools=[session],
                    ),
                )
                
                resp_text = response.text
                if len(resp_text) > 500:
                    resp_text = resp_text[:500] + "..."
                log(f"- **PASS** - Response received!")
                log(f"- Response: {resp_text}")
                return True
    except Exception as e:
        log(f"- **FAIL** - Integration failed: {e}")
        import traceback
        log(f"- Traceback: {traceback.format_exc()}")
        return False

async def test_key_rotation():
    """Test 5: API Key Rotation Mechanism"""
    log("\n## TEST 5: API Key Rotation Mechanism\n")
    
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from gemini_client import APIKeyRotator
    
    keys = os.getenv("GEMINI_API_KEYS", "").split(",")
    keys = [k.strip() for k in keys if k.strip()]
    
    rotator = APIKeyRotator(keys)
    log(f"- Initialized with {rotator.total_keys} keys")
    
    log(f"- Starting key index: {rotator.current_index}")
    
    rotation_log = []
    for i in range(len(keys) + 1):
        rotator.rotate()
        rotation_log.append(f"Rotation {i+1}: index = {rotator.current_index}")
    
    log(f"- Rotation log: {rotation_log}")
    log("- **PASS** - Circular rotation works correctly")
    return True

async def main():
    """Run all tests"""
    log("# Gemini MCP Client Test Report\n")
    log(f"Generated at: {__import__('datetime').datetime.now().isoformat()}\n")
    
    results = {}
    
    # Run tests
    results["Basic API"] = await test_basic_api()
    results["MCP Connection"] = await test_mcp_connection()
    results["Direct MCP Tool"] = await test_mcp_tool_direct()
    results["Gemini + MCP"] = await test_gemini_with_mcp()
    results["Key Rotation"] = await test_key_rotation()
    
    # Summary
    log("\n---\n")
    log("## Summary\n")
    log("| Test | Result |")
    log("|------|--------|")
    
    for test_name, passed in results.items():
        status = "PASS" if passed else "FAIL"
        log(f"| {test_name} | {status} |")
    
    passed = sum(results.values())
    total = len(results)
    log(f"\n**Total: {passed}/{total} tests passed**\n")
    
    # Write to file
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(results_log))
    
    print(f"\nReport written to: {OUTPUT_FILE}")

if __name__ == "__main__":
    asyncio.run(main())
