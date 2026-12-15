# Class-based views for FastAPI and FastMCP

Group related HTTP routes or MCP tools in a Python class with `@cbv`.
Declare a dependency once on the class and use it through `self` in each
method. The framework creates a fresh instance for each request or tool call.

Both packages support Python 3.12+ and work independently.

| Package | Use it for | Install |
| --- | --- | --- |
| [fastapi-cbv-router](packages/fastapi-cbv-router/) | HTTP and WebSocket routes on an `APIRouter` | `pip install fastapi-cbv-router` |
| [fastmcp-cbv-router](packages/fastmcp-cbv-router/) | Tools on a `FastMCP` server or `LocalProvider` | `pip install fastmcp-cbv-router` |

## FastAPI

The router keeps its prefix and route settings. In this example,
`GET /items?prefix=ap` returns `["apple", "apricot"]`.

```python
from fastapi import APIRouter, Depends, FastAPI
from fastapi_cbv_router import cbv

router = APIRouter()


def get_items() -> list[str]:
    return ["apple", "apricot", "pear"]


@cbv(router)
class Inventory:
    items: list[str] = Depends(get_items)

    @router.get("/items")
    def search(self, prefix: str) -> list[str]:
        return [item for item in self.items if item.startswith(prefix)]


app = FastAPI()
app.include_router(router)
```

## FastMCP

Mark each tool with `@tool`. The client sees a `search` tool with a single
argument, `prefix`. FastMCP supplies the inventory through the constructor.

```python
from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from fastmcp.tools import tool
from fastmcp_cbv_router import cbv

server = FastMCP("Inventory")


def get_items() -> list[str]:
    return ["apple", "apricot", "pear"]


@cbv(server)
class Inventory:
    def __init__(self, items: list[str] = Depends(get_items)) -> None:
        self.items = items

    @tool
    async def search(self, prefix: str) -> list[str]:
        """Find items by prefix."""
        return [item for item in self.items if item.startswith(prefix)]
```

See the [FastAPI guide](packages/fastapi-cbv-router/) for WebSockets and
constructor injection, or the [FastMCP guide](packages/fastmcp-cbv-router/)
for local providers and `dependency-injector`.
