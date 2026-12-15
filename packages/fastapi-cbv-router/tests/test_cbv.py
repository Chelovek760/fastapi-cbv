import abc
from http import HTTPStatus
from typing import ClassVar

import pytest
from fastapi import APIRouter, Depends, FastAPI, WebSocket
from fastapi.testclient import TestClient

import fastapi_cbv_router
from fastapi_cbv_router import CBV_CLASS_KEY, cbv


def _client(router: APIRouter) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _dependency() -> str:
    return "injected"


def test_dependency_injected_as_self_attribute() -> None:
    router = APIRouter()

    @cbv(router)
    class View:
        value: str = Depends(_dependency)

        @router.get("/value")
        def read(self) -> str:
            return self.value

    assert _client(router).get("/value").json() == "injected"


def test_classvar_is_not_injected() -> None:
    router = APIRouter()

    @cbv(router)
    class View:
        shared: ClassVar[str] = "constant"

        @router.get("/shared")
        def read(self) -> str:
            return self.shared

    response = _client(router).get("/shared")
    assert response.status_code == 200
    assert response.json() == "constant"


def test_class_attribute_default_becomes_optional_query_param() -> None:
    router = APIRouter()

    @cbv(router)
    class View:
        limit: int = 10

        @router.get("/items")
        def read(self) -> int:
            return self.limit

    client = _client(router)
    assert client.get("/items").json() == 10
    assert client.get("/items", params={"limit": 5}).json() == 5


def test_post_endpoint_and_router_prefix() -> None:
    router = APIRouter(prefix="/api")

    @cbv(router)
    class View:
        @router.post("/echo")
        def echo(self, payload: dict) -> dict:
            return payload

    response = _client(router).post("/api/echo", json={"a": 1})
    assert response.status_code == 200
    assert response.json() == {"a": 1}


def test_two_cbv_classes_share_one_router() -> None:
    # Regression: FastAPI 0.137 made include_router lazy, which broke
    # fastapi_utils whenever two @cbv decorators shared a single router.
    router = APIRouter()

    @cbv(router)
    class First:
        @router.get("/first")
        def read(self) -> str:
            return "first"

    @cbv(router)
    class Second:
        @router.get("/second")
        def read(self) -> str:
            return "second"

    client = _client(router)
    assert client.get("/first").json() == "first"
    assert client.get("/second").json() == "second"


def test_websocket_route() -> None:
    router = APIRouter()

    @cbv(router)
    class View:
        @router.websocket("/ws")
        async def socket(self, websocket: WebSocket) -> None:
            await websocket.accept()
            await websocket.send_text("hello")
            await websocket.close()

    with _client(router).websocket_connect("/ws") as ws:
        assert ws.receive_text() == "hello"


def test_custom_init_parameters_are_preserved() -> None:
    router = APIRouter()

    @cbv(router)
    class View:
        dep: str = Depends(_dependency)

        def __init__(self, multiplier: int = 2) -> None:
            self.multiplier = multiplier

        @router.get("/calc")
        def calc(self) -> str:
            return self.dep * self.multiplier

    assert _client(router).get("/calc").json() == "injectedinjected"


def test_hardcore_pattern_abc_base_with_injected_init() -> None:
    # Mirrors the real hardcore usage: the view inherits an abc.ABC port and
    # injects its dependencies through a custom __init__ with Depends-defaulted
    # parameters (no class-body dependencies), with status_code on the route.
    router = APIRouter(prefix="/p", tags=["p"])

    class Port(abc.ABC):
        @abc.abstractmethod
        async def read(self) -> str: ...

    @cbv(router)
    class Impl(Port):
        def __init__(self, service: str = Depends(_dependency)) -> None:
            self.service = service

        @router.get("/thing", status_code=HTTPStatus.OK)
        async def read(self) -> str:
            return self.service

    response = _client(router).get("/p/thing")
    assert response.status_code == HTTPStatus.OK
    assert response.json() == "injected"


def test_explicit_route_name_is_preserved() -> None:
    router = APIRouter()

    @cbv(router)
    class View:
        @router.get("/named", name="my_route")
        def read(self) -> str:
            return "named"

    app = FastAPI()
    app.include_router(router)
    assert app.url_path_for("my_route") == "/named"


def test_generated_name_is_prefixed_when_not_explicit() -> None:
    router = APIRouter()

    @cbv(router)
    class View:
        @router.get("/auto")
        def read(self) -> str:
            return "auto"

    assert [route.name for route in router.routes] == ["View.read"]


def test_subclass_does_not_rebind_base_class_route() -> None:
    router = APIRouter()

    @cbv(router)
    class Base:
        @router.get("/base")
        def read(self) -> str:
            return type(self).__name__

    @cbv(router)
    class Child(Base):
        @router.get("/child")
        def child(self) -> str:
            return type(self).__name__

    client = _client(router)
    assert client.get("/base").json() == "Base"
    assert client.get("/child").json() == "Child"
    assert sorted(route.name for route in router.routes) == ["Base.read", "Child.child"]


def test_cbv_subclass_injects_its_own_dependencies() -> None:
    router = APIRouter()

    @cbv(router)
    class Base:
        base_dep: str = Depends(_dependency)

        @router.get("/base")
        def read(self) -> str:
            return self.base_dep

    @cbv(router)
    class Child(Base):
        child_dep: str = Depends(lambda: "child")

        @router.get("/child")
        def child(self) -> str:
            return f"{self.base_dep}+{self.child_dep}"

    assert _client(router).get("/child").json() == "injected+child"


def test_endpoints_on_a_different_router_raise() -> None:
    registered = APIRouter()
    passed_to_cbv = APIRouter()

    with pytest.raises(ValueError, match="found no routes"):

        @cbv(passed_to_cbv)
        class View:
            @registered.get("/oops")
            def read(self) -> str:
                return "oops"


def test_endpoint_without_self_raises() -> None:
    router = APIRouter()

    with pytest.raises(TypeError, match="self"):

        @cbv(router)
        class View:
            @router.get("/z")
            def read() -> str:
                return "z"


def test_unknown_add_api_route_param_is_skipped_not_fatal() -> None:
    # Simulates a future FastAPI growing an add_api_route parameter that is not
    # stored under a matching attribute on APIRoute. The kwarg must be skipped
    # rather than raising AttributeError.
    class FutureRouter(APIRouter):
        def add_api_route(self, path: str, endpoint: object, *, future_option: str = "x", **kwargs: object) -> None:  # type: ignore[override]
            super().add_api_route(path, endpoint, **kwargs)  # type: ignore[arg-type]

    router = FutureRouter()

    @cbv(router)
    class View:
        @router.get("/f")
        def read(self) -> str:
            return "f"

    assert _client(router).get("/f").json() == "f"


def test_websocket_kwargs_are_introspected_not_hardcoded() -> None:
    # A future FastAPI parameter on add_api_websocket_route must be forwarded
    # when the route carries a matching attribute, not silently dropped.
    seen: dict[str, object] = {}

    class FutureRouter(APIRouter):
        def add_api_websocket_route(  # type: ignore[override]
            self,
            path: str,
            endpoint: object,
            name: str | None = None,
            *,
            dependencies: object = None,
            path_format: str | None = None,
        ) -> None:
            seen["path_format"] = path_format
            super().add_api_websocket_route(path, endpoint, name, dependencies=dependencies)  # type: ignore[arg-type]

    router = FutureRouter()

    @cbv(router)
    class View:
        @router.websocket("/ws2")
        async def socket(self, websocket: WebSocket) -> None:
            await websocket.accept()
            await websocket.close()

    assert seen["path_format"] == "/ws2"


def test_package_exposes_version() -> None:
    assert isinstance(fastapi_cbv_router.__version__, str)
    assert fastapi_cbv_router.__version__


def test_decorated_class_is_marked() -> None:
    router = APIRouter()

    @cbv(router)
    class View:
        @router.get("/x")
        def read(self) -> str:
            return "x"

    assert getattr(View, CBV_CLASS_KEY) is True
