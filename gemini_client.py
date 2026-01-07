#!/usr/bin/env python
"""
Gemini MCP Client with API Key Rotation

A client that connects to the Windows Control MCP Server via SSE transport
and uses circular API key rotation to handle rate limits.

Usage:
    1. Create a .env file with your API keys:
       GEMINI_API_KEYS=key1,key2,key3
       MCP_SERVER_URL=http://127.0.0.1:8000/sse
    
    2. Start the MCP server:
       python server.py --transport sse
    
    3. Run this client:
       python gemini_client.py
"""

import os
import sys
import asyncio
from typing import Optional

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("Warning: python-dotenv not installed. Using environment variables only.")

try:
    from google import genai
    from google.genai import types
except ImportError:
    print("Error: google-genai not installed. Install with: pip install google-genai")
    sys.exit(1)

try:
    from mcp import ClientSession
    from mcp.client.sse import sse_client
except ImportError:
    print("Error: mcp not installed. Install with: pip install mcp")
    sys.exit(1)


class APIKeyRotator:
    """
    Manages circular rotation of multiple Gemini API keys.
    
    Keys rotate in order: key1 → key2 → ... → keyN → key1
    No cooldowns - just simple rotation on rate limit.
    """
    
    def __init__(self, api_keys: list[str]):
        """
        Initialize with a list of API keys.
        
        Args:
            api_keys: List of Gemini API keys (can be any number)
        """
        if not api_keys:
            raise ValueError("At least one API key is required")
        
        self.keys = api_keys
        self.current_index = 0
        self.total_keys = len(api_keys)
        print(f"APIKeyRotator initialized with {self.total_keys} API key(s)")
    
    def get_key(self) -> str:
        """Get the current API key."""
        return self.keys[self.current_index]
    
    def rotate(self) -> int:
        """
        Move to the next key in the circular rotation.
        
        Returns:
            The new current index (0-based)
        """
        old_index = self.current_index
        self.current_index = (self.current_index + 1) % self.total_keys
        print(f"🔄 Rotated API key: {old_index + 1} → {self.current_index + 1} (of {self.total_keys})")
        return self.current_index
    
    def get_key_display(self) -> str:
        """Get a display string for the current key (masked for security)."""
        key = self.get_key()
        if len(key) > 8:
            return f"{key[:4]}...{key[-4:]}"
        return "***"


class GeminiMCPClient:
    """
    Gemini API client with MCP server integration and API key rotation.
    
    Features:
    - Connects to MCP server via SSE transport
    - Automatically rotates API keys on rate limit (429) errors
    - Retry limit prevents infinite loops
    - Chat history memory (last 10 message pairs)
    """
    
    def __init__(self, rotator: APIKeyRotator, mcp_url: str, max_history: int = 10):
        """
        Initialize the Gemini MCP client.
        
        Args:
            rotator: APIKeyRotator instance for key management
            mcp_url: URL of the MCP server SSE endpoint
            max_history: Maximum number of message pairs to remember (default: 10)
        """
        self.rotator = rotator
        self.mcp_url = mcp_url
        self.model = "gemini-2.5-flash"
        self.session: Optional[ClientSession] = None
        
        # Chat history for context
        self.chat_history: list[dict] = []
        self.max_history = max_history  # Number of message PAIRS to keep
    
    def _create_client(self) -> genai.Client:
        """Create a new Gemini client with the current API key."""
        api_key = self.rotator.get_key()
        return genai.Client(api_key=api_key)
    
    async def send_prompt(self, prompt: str) -> str:
        """
        Send a prompt to Gemini with automatic key rotation on rate limit.
        
        Args:
            prompt: The user's prompt/question
        
        Returns:
            The model's response text
        
        Raises:
            Exception: If all API keys are rate limited
        """
        retries = 0  # Reset to 0 for each new request
        max_retries = self.rotator.total_keys  # Try each key once
        last_error = None
        
        while retries < max_retries:
            try:
                client = self._create_client()
                print(f"📤 Using API key {self.rotator.current_index + 1}/{self.rotator.total_keys}")
                
                # Build contents with history
                contents = self._build_contents_with_history(prompt)
                
                # Make the API call with MCP tools
                response = await client.aio.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        temperature=0.7,
                        tools=[self.session] if self.session else None,
                    ),
                )
                
                # Add to history
                self._add_to_history(prompt, response.text)
                
                return response.text
                
            except Exception as e:
                error_str = str(e).lower()
                
                # Check if it's a rate limit error (429)
                if "429" in str(e) or "rate" in error_str or "quota" in error_str or "resource_exhausted" in error_str:
                    retries += 1
                    last_error = e
                    print(f"⚠️ Rate limited! Attempt {retries}/{max_retries}")
                    
                    if retries < max_retries:
                        self.rotator.rotate()
                    continue
                else:
                    # Not a rate limit error, re-raise immediately
                    raise
        
        # All keys exhausted
        raise Exception(
            f"❌ All {max_retries} API keys rate limited for this request. "
            f"Try again later. Last error: {last_error}"
        )
    
    def _build_contents_with_history(self, prompt: str) -> list[dict]:
        """
        Build the contents list including chat history.
        
        Args:
            prompt: The current user prompt
            
        Returns:
            List of content objects for the API call
        """
        contents = []
        
        # Add previous messages from history
        for msg in self.chat_history:
            contents.append(msg)
        
        # Add current user message
        contents.append({"role": "user", "parts": [{"text": prompt}]})
        
        return contents
    
    def _add_to_history(self, user_prompt: str, assistant_response: str):
        """
        Add a message exchange to history and trim if needed.
        
        Args:
            user_prompt: The user's message
            assistant_response: The model's response
        """
        self.chat_history.append({"role": "user", "parts": [{"text": user_prompt}]})
        self.chat_history.append({"role": "model", "parts": [{"text": assistant_response}]})
        
        # Trim to keep only last N message pairs (2 messages per pair)
        max_messages = self.max_history * 2
        if len(self.chat_history) > max_messages:
            self.chat_history = self.chat_history[-max_messages:]
    
    def clear_history(self):
        """Clear the chat history."""
        self.chat_history = []
        print("🗑️ Chat history cleared!")
    
    def get_history_count(self) -> int:
        """Get the number of message pairs in history."""
        return len(self.chat_history) // 2
    
    async def connect_and_chat(self):
        """
        Connect to MCP server and start interactive chat loop.
        """
        print(f"\n🔌 Connecting to MCP server at {self.mcp_url}...")
        
        try:
            async with sse_client(self.mcp_url) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    self.session = session
                    
                    # List available tools
                    tools = await session.list_tools()
                    print(f"✅ Connected! Available tools: {[t.name for t in tools.tools]}")
                    print("\n" + "="*60)
                    print("🤖 Gemini + Windows Control MCP Client")
                    print("Type your prompts to interact with Windows")
                    print(f"📝 Chat memory: last {self.max_history} messages remembered")
                    print("Commands: 'quit' to exit, 'clear' to reset history")
                    print("="*60 + "\n")
                    
                    # Interactive chat loop
                    while True:
                        try:
                            prompt = input("You: ").strip()
                            
                            if not prompt:
                                continue
                            
                            if prompt.lower() in ('quit', 'exit', 'q'):
                                print("👋 Goodbye!")
                                break
                            
                            if prompt.lower() == 'clear':
                                self.clear_history()
                                continue
                            
                            if prompt.lower() == 'history':
                                print(f"📝 {self.get_history_count()} message pairs in memory")
                                continue
                            
                            print("🤔 Thinking...")
                            response = await self.send_prompt(prompt)
                            print(f"\n🤖 Gemini: {response}")
                            print(f"   [Memory: {self.get_history_count()}/{self.max_history} messages]\n")
                            
                        except KeyboardInterrupt:
                            print("\n👋 Interrupted. Goodbye!")
                            break
                        except Exception as e:
                            print(f"❌ Error: {e}\n")
                            
        except Exception as e:
            print(f"❌ Failed to connect to MCP server: {e}")
            print("Make sure the server is running: python server.py --transport sse")
            raise


async def main():
    """Main entry point."""
    # Load API keys from environment
    api_keys_str = os.getenv("GEMINI_API_KEYS", "")
    
    if not api_keys_str:
        # Try single key fallback
        single_key = os.getenv("GEMINI_API_KEY", "")
        if single_key:
            api_keys_str = single_key
        else:
            print("❌ Error: No API keys found!")
            print("Set GEMINI_API_KEYS in .env file (comma-separated)")
            print("Example: GEMINI_API_KEYS=key1,key2,key3")
            sys.exit(1)
    
    # Parse comma-separated keys
    api_keys = [k.strip() for k in api_keys_str.split(",") if k.strip()]
    
    if not api_keys:
        print("❌ Error: No valid API keys found!")
        sys.exit(1)
    
    # Get MCP server URL
    mcp_url = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/sse")
    
    # Create rotator and client
    rotator = APIKeyRotator(api_keys)
    client = GeminiMCPClient(rotator, mcp_url)
    
    # Start interactive session
    await client.connect_and_chat()


if __name__ == "__main__":
    asyncio.run(main())
