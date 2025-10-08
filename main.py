from fastmcp import FastMCP
import random
import json

#create the fastmcp server instance
mcp = FastMCP("Simple calculator server")

# Tool: add two number
@mcp.tool
def add(a: int, b: int)->int:
    """Add twi numbers together.
    args:
    a: first number
    b: second number

    Returns: The sum of a and b
    """
    return a+b

# generate random number
@mcp.tool
def random_num(min_val: int = 1, max_val: int = 100)->int:
    """Generate a random number within a range

    Args: 
        min_val:Minimum Value(default: 1)
        max_val:Maximum Value(default: 100)
    """
    return random.randint(min_val,max_val)

# Resource: server information
@mcp.resource("info://server")
def server()->str:
    info = {
        "name": "Simple calculator server",
        "version": "1.0.0",
        "description": "a basic mcp server with math tools",
        "tools": ["add", "random_num"],
        "author": "Santanu R"
    }
    return json.dumps(info, indent=2)

# start the server
if __name__ == "__main__":
    mcp.run(transport="http", host = "0.0.0.0", port = 8000)
    # mcp.run()->transport set to STDIO
