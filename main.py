from fastmcp import FastMCP
import random
import json

mcp = FastMCP("Simple calculator server")

@mcp.tool
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b

@mcp.tool
def random_number(min_value: int = 1, max_value: int = 100) -> int:
    """Generate a random number between min_value and max_value."""
    return random.randint(min_value, max_value)

@mcp.resource("info://server")
def server_info() -> str:
    """Return server information in JSON format."""
    info = {
        "name": "Simple Calculator Server",
        "version": "1.0.0",
        "description": "A server that provides basic calculator functions and random number generation.",
        "tools": ["add", "random_number"]
    }
    return json.dumps(info, indent=2)

if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)

####### RUN COMMAND ########
# fastmcp run main.py --transport http --host 0.0.0.0 --port 8000
# or,
# uv run main.py