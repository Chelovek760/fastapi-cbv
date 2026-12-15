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

## Dependency injection with `dependency-injector`

Install `dependency-injector` alongside the package you use. Start with
this catalog and container, then add either example below in the same file.

```python
from dependency_injector import containers, providers
from dependency_injector.wiring import Provide, inject


class Catalog:
    def search(self, prefix: str) -> list[str]:
        return [item for item in ["apple", "apricot", "pear"] if item.startswith(prefix)]


class Container(containers.DeclarativeContainer):
    catalog = providers.Factory(Catalog)
```

### FastAPI constructor

Use FastAPI's `Depends` around the `Provide` marker. The HTTP client only
supplies `prefix`. The container creates a `Catalog` for the request.

```python
from fastapi import APIRouter, Depends, FastAPI
from fastapi_cbv_router import cbv

router = APIRouter()


@cbv(router)
class Inventory:
    @inject
    def __init__(self, catalog: Catalog = Depends(Provide["catalog"])) -> None:
        self.catalog = catalog

    @router.get("/items")
    def search(self, prefix: str) -> list[str]:
        return self.catalog.search(prefix)


container = Container()
container.wire(modules=[__name__])
app = FastAPI()
app.include_router(router)
```

### FastMCP constructor

Place `Provide` directly on the constructor parameter. Each tool call
gets a fresh `Catalog`, and only `prefix` appears in the tool schema.

```python
from fastmcp import FastMCP
from fastmcp.tools import tool
from fastmcp_cbv_router import cbv

server = FastMCP("Inventory")


@cbv(server)
class Inventory:
    @inject
    def __init__(self, catalog: Catalog = Provide["catalog"]) -> None:
        self.catalog = catalog

    @tool
    def search(self, prefix: str) -> list[str]:
        """Find items by prefix."""
        return self.catalog.search(prefix)


container = Container()
container.wire(modules=[__name__])
```

Wire the module that defines the class before serving requests. Call
`container.unwire()` when shutting down the application.
