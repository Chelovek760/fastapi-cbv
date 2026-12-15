"""Bind FastMCP tools without changing the original methods or their metadata."""

import inspect
from collections.abc import Callable
from functools import partial, update_wrapper
from typing import Any, TypeVar

from fastmcp import FastMCP
from fastmcp.decorators import get_fastmcp_meta
from fastmcp.dependencies import Depends
from fastmcp.server.providers import LocalProvider
from fastmcp.tools.function_tool import ToolMeta

from fastmcp_cbv_router.dependencies import init_cbv, owned_functions

T = TypeVar("T")


def cbv(router: FastMCP | LocalProvider) -> Callable[[type[T]], type[T]]:
    """Bind standalone @tool methods to a view resolved once per tool call."""

    def decorator(cls: type[T]) -> type[T]:
        init_cbv(cls)
        _register_tools(router, cls)
        return cls

    return decorator


def _register_tools(router: FastMCP | LocalProvider, cls: type[Any]) -> None:
    """Register only visible instance methods marked with the standalone @tool."""
    functions = owned_functions(cls)
    tools = [
        method
        for _, method in inspect.getmembers_static(cls, inspect.isfunction)
        if method in functions and isinstance(get_fastmcp_meta(method), ToolMeta)
    ]
    if not tools:
        msg = f"@cbv found no tools for {cls.__name__!r}. Use @tool from fastmcp.tools on instance methods."
        raise ValueError(msg)

    for method in tools:
        first = next(iter(inspect.signature(method).parameters.values()), None)
        if first is None or first.name != "self" or first.kind != inspect.Parameter.POSITIONAL_OR_KEYWORD:
            msg = f"CBV tool {cls.__name__}.{method.__name__} must accept 'self' as its first parameter."
            raise TypeError(msg)

        # A keyword partial lets FastMCP inject self and leaves shared mixins untouched.
        # Preserve its signature before update_wrapper sets __wrapped__ to the method.
        endpoint = partial(method, self=Depends(cls))
        signature = inspect.signature(endpoint)
        update_wrapper(endpoint, method)
        endpoint.__signature__ = signature  # type: ignore[attr-defined]
        router.add_tool(endpoint)
