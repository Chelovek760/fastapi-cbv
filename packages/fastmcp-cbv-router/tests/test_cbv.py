from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, ClassVar

import pytest
from dependency_injector import containers, providers
from dependency_injector.wiring import Provide, inject
from fastmcp import Client, Context, FastMCP
from fastmcp.dependencies import Depends
from fastmcp.server.providers import LocalProvider
from fastmcp.tools import tool
from pydantic import Field

from fastmcp_cbv_router import cbv


async def test_local_provider_injects_constructor_per_call_and_preserves_schema() -> None:
    tools = LocalProvider()
    events: list[str] = []

    @asynccontextmanager
    async def get_service() -> AsyncIterator[str]:
        events.append("open")
        try:
            yield "service"
        finally:
            events.append("close")

    @cbv(tools)
    class Search:
        def __init__(self, service: str = Depends(get_service)) -> None:
            self.service = service
            self.calls = 0

        @tool(name="search_address", annotations={"readOnlyHint": True})
        async def search(self, q: Annotated[str, Field(min_length=1)], limit: int = 5) -> str:
            """Find an address."""
            self.calls += 1
            return f"{self.service}:{q}:{limit}:{self.calls}"

        def helper(self) -> None:
            pass

    async with Client(FastMCP("test", providers=[tools])) as client:
        (search,) = await client.list_tools()
        assert search.name == "search_address"
        assert search.description == "Find an address."
        # MCP SDK v1 and v2 share the wire names but use different Python attributes.
        metadata = search.model_dump(by_alias=True)
        assert metadata["annotations"]["readOnlyHint"]
        schema = metadata["inputSchema"]
        assert set(schema["properties"]) == {"q", "limit"}
        assert schema["properties"]["q"]["minLength"] == 1
        assert schema["required"] == ["q"]
        assert events == []
        for _ in range(2):
            result = await client.call_tool("search_address", {"q": "Arbat"})
            assert result.data == "service:Arbat:5:1"
    assert events == ["open", "close", "open", "close"]


async def test_server_injects_class_attributes_and_method_dependencies() -> None:
    server = FastMCP("test")

    def prefix() -> str:
        return "prefix"

    @cbv(server)
    class Items:
        value: str = Depends(prefix)
        suffix: ClassVar[str] = "!"

        @tool
        def read(self, number: int, *, extra: str = Depends(prefix)) -> str:
            return f"{self.value}-{number}-{extra}{self.suffix}"

        @tool()
        def other(self) -> str:
            return self.value

    async with Client(server) as client:
        schemas = {
            t.name: set(t.model_dump(by_alias=True)["inputSchema"]["properties"]) for t in await client.list_tools()
        }
        assert schemas == {"read": {"number"}, "other": set()}
        assert (await client.call_tool("read", {"number": 42})).data == "prefix-42-prefix!"
        assert (await client.call_tool("other", {})).data == "prefix"


async def test_dependency_injector_wires_constructor() -> None:
    server = FastMCP("test")

    class Container(containers.DeclarativeContainer):
        service = providers.Object("wired")

    @cbv(server)
    class Search:
        @inject
        def __init__(self, service: str = Provide["service"]) -> None:
            self.service = service

        @tool
        async def search(self, q: str) -> str:
            return f"{self.service}:{q}"

    container = Container()
    container.wire(modules=[__name__])
    try:
        async with Client(server) as client:
            assert (await client.call_tool("search", {"q": "Arbat"})).data == "wired:Arbat"
    finally:
        container.unwire()


async def test_mixin_can_be_registered_on_independent_servers() -> None:
    class Mixin:
        label: ClassVar[str]

        @tool()
        def identify(self) -> str:
            return self.label

    first, second = FastMCP("first"), FastMCP("second")

    @cbv(first)
    class First(Mixin):
        label = "first"

    @cbv(second)
    class Second(Mixin):
        label = "second"

    async with Client(first) as a, Client(second) as b:
        assert (await a.call_tool("identify", {})).data == "first"
        assert (await b.call_tool("identify", {})).data == "second"


async def test_two_views_share_a_provider_and_receive_context() -> None:
    tools = LocalProvider()

    @cbv(tools)
    class First:
        @tool
        async def identify(self, ctx: Context) -> str:
            return f"{type(self).__name__}:{ctx.fastmcp.name}"

    @cbv(tools)
    class Second:
        @tool
        def other(self) -> str:
            return type(self).__name__

    async with Client(FastMCP("test", providers=[tools])) as client:
        schemas = {
            t.name: set(t.model_dump(by_alias=True)["inputSchema"]["properties"]) for t in await client.list_tools()
        }
        assert schemas == {"identify": set(), "other": set()}
        assert (await client.call_tool("identify", {})).data == "First:test"
        assert (await client.call_tool("other", {})).data == "Second"


def test_no_tools_fails_at_registration() -> None:
    with pytest.raises(ValueError, match="no tools"):

        @cbv(LocalProvider())
        class Empty:
            def helper(self) -> None:
                pass


def test_tool_missing_self_fails_at_registration() -> None:
    with pytest.raises(TypeError, match="self"):

        @cbv(LocalProvider())
        class Broken:
            @tool
            def broken() -> str:  # type: ignore[misc]
                return "missing self"
