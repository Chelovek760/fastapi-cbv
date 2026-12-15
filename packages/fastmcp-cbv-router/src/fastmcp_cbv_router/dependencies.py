"""Prepare view dependencies for FastMCP and discover the methods owned by a view."""

import inspect
from collections.abc import Callable
from typing import Any, ClassVar, get_origin, get_type_hints

from fastmcp.dependencies import Dependency

CBV_CLASS_KEY = "__fastmcp_cbv__"

_MISSING = object()


def _is_classvar(annotation: Any) -> bool:
    return annotation is ClassVar or get_origin(annotation) is ClassVar


def init_cbv(cls: type[Any]) -> None:
    """Make class-annotated dependencies injectable.

    Rewrites ``__init__`` so that class-level annotated attributes are accepted as
    keyword-only dependencies and stored on the instance, and updates
    ``__signature__`` so the framework knows what to pass when resolving ``Depends(cls)``.
    """
    if cls.__dict__.get(CBV_CLASS_KEY, False):
        return  # Already initialized (checked on the class itself, not inherited from a CBV base)
    cls.__fastmcp_cbv__ = True
    dependencies = {
        name: hint
        for name, hint in get_type_hints(cls).items()
        if not _is_classvar(hint) and isinstance(getattr(cls, name, None), Dependency)
    }
    if not dependencies:
        return  # Leave constructor-only injection (including @inject) to FastMCP.

    old_init: Callable[..., Any] = cls.__init__
    old_signature = inspect.signature(old_init)
    old_parameters = list(old_signature.parameters.values())[1:]  # drop `self`
    new_parameters = [
        p for p in old_parameters if p.kind not in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
    ]

    for name, hint in dependencies.items():
        new_parameters.append(
            inspect.Parameter(
                name=name,
                kind=inspect.Parameter.KEYWORD_ONLY,
                annotation=hint,
                default=getattr(cls, name),
            )
        )
    new_signature = old_signature.replace(parameters=new_parameters)

    def new_init(self: Any, *args: Any, **kwargs: Any) -> None:
        for dep_name in dependencies:
            # A CBV subclass pops every inherited dependency itself, so a CBV base's
            # own ``new_init`` further down the chain finds nothing left to pop.
            value = kwargs.pop(dep_name, _MISSING)
            if value is not _MISSING:
                setattr(self, dep_name, value)
        old_init(self, *args, **kwargs)

    cls.__signature__ = new_signature
    cls.__init__ = new_init


def owned_functions(cls: type[Any]) -> set[Any]:
    """Collect functions this class is responsible for binding.

    Walks the MRO but skips bases that were themselves decorated with ``@cbv``:
    those already bound their own methods to the base class.
    """
    functions: set[Any] = set()
    for klass in cls.__mro__:
        if klass is not cls and klass.__dict__.get(CBV_CLASS_KEY, False):
            continue
        functions.update(value for value in klass.__dict__.values() if inspect.isfunction(value))
    return functions
