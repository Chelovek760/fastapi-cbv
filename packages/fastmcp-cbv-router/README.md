# fastmcp-cbv-router

[![CI](https://github.com/Chelovek760/fastapi-cbv/actions/workflows/fastmcp.yml/badge.svg)](https://github.com/Chelovek760/fastapi-cbv/actions/workflows/fastmcp.yml)

Register instance methods as FastMCP tools. Each tool call gets a fresh view
with its own dependencies. Works with Python 3.12+ and FastMCP 3.4.15 through
4.x. FastAPI and `fastapi-cbv-router` are independent of this package.

## Install

```bash
pip install fastmcp-cbv-router
```

To serve tools at `/mcp` in a FastAPI application, install
`pip install fastmcp-cbv-router "fastapi[mcp]>=0.170.1"` and pass the server
returned by `app.mcp()` to `@cbv`. Use FastMCP dependencies for these tools.

```python
from fastapi import FastAPI
from fastmcp.tools import tool
from fastmcp_cbv_router import cbv

app = FastAPI()


@cbv(app.mcp())
class Greetings:
    @tool
    def greet(self, name: str) -> str:
        return f"Hello, {name}!"
```

## FastMCP tools

Pass a `LocalProvider` or a `FastMCP` server to `@cbv`. Mark instance methods
with the [standalone `@tool` decorator](https://gofastmcp.com/docs/servers/tools#using-with-methods).
The class decorator registers the tools after the class body has run.

```python
from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from fastmcp.server.providers import LocalProvider
from fastmcp.tools import tool
from fastmcp_cbv_router import cbv

tools = LocalProvider()


def get_items() -> list[str]:
    return ["apple", "apricot", "pear"]


@cbv(tools)
class Inventory:
    def __init__(self, items: list[str] = Depends(get_items)) -> None:
        self.items = items

    @tool(annotations={"readOnlyHint": True})
    async def search(self, q: str) -> list[str]:
        """Find items by prefix."""
        return [item for item in self.items if item.startswith(q)]


server = FastMCP("inventory")
server.add_provider(tools)
```

FastMCP resolves the view and its dependencies for each call. Only `q` appears
in the input schema. You can also declare `items: list[str] = Depends(get_items)`
on the class. Plain helper methods stay private.

## Constructor injection with dependency-injector

If your application uses `dependency-injector`, place `Provide` directly on the
constructor parameter and wire the module that defines the class.

```python
from dependency_injector import containers, providers
from dependency_injector.wiring import Provide, inject
from fastmcp import FastMCP
from fastmcp.tools import tool
from fastmcp_cbv_router import cbv


class Catalog:
    def search(self, q: str) -> list[str]:
        return [item for item in ["apple", "apricot", "pear"] if item.startswith(q)]


class Container(containers.DeclarativeContainer):
    catalog = providers.Factory(Catalog)


server = FastMCP("inventory")


@cbv(server)
class InventorySearch:
    @inject
    def __init__(self, service: Catalog = Provide["catalog"]) -> None:
        self.service = service

    @tool
    def search_items(self, q: str) -> list[str]:
        return self.service.search(q)


container = Container()
container.wire(modules=[__name__])
```

Wiring applies to the whole module. For multiple servers with different
containers in one interpreter, bind each view to its own factory with
`fastmcp.dependencies.Depends`.

## Development

```bash
uv sync --locked
uv run pytest
uv run ruff check .
uv run mypy src tests
uv build
```
