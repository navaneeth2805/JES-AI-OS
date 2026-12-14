"""Optional bundled MCP server; a single pure text-analysis tool, no filesystem or network tools."""
from mcp.server.fastmcp import FastMCP
mcp = FastMCP('JES local text tools')

@mcp.tool()
def text_stats(text: str) -> dict:
    """Count characters, whitespace-delimited words and lines of supplied text."""
    if len(text)>4000: raise ValueError('Text exceeds 4000 characters')
    return {'characters':len(text),'words':len(text.split()),'lines':len(text.splitlines())}

if __name__=='__main__': mcp.run(transport='stdio')
