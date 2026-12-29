import json

import pytest
from fastmcp.dependencies import Depends
from fastmcp.tools import tool

from fastmcp_cbv_router import cbv

fastapi = pytest.importorskip("fastapi", minversion="0.170.1")
testclient = pytest.importorskip("fastapi.testclient")


def test_fastapi_serves_cbv_tool_over_http() -> None:
    app = fastapi.FastAPI()

    @cbv(app.mcp())
    class Greetings:
        prefix: str = Depends(lambda: "Hello")

        @tool
        def greet(self, name: str) -> str:
            return f"{self.prefix}, {name}!"

    with testclient.TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.post(
            "/mcp",
            headers={"Accept": "application/json, text/event-stream"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "greet", "arguments": {"name": "Ada"}},
            },
        )
        response.raise_for_status()
        data = next(line.removeprefix("data: ") for line in response.text.splitlines() if line.startswith("data: "))
        result = json.loads(data)["result"]
        assert not result.get("isError")
        assert result["content"][0]["text"] == "Hello, Ada!"
