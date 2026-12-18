"""真实 wheel、宿主 SDK 和官方 MCP 客户端，业务路由使用隔离替身。"""

import json
import tomllib
from importlib.metadata import distribution
from importlib.resources import files
from pathlib import Path

import httpx
import pytest
from auto_mas_core import ToolPlugin
from fastapi import FastAPI
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from packaging.requirements import Requirement

from auto_mas_mcp import PLUGIN
from auto_mas_mcp.catalog import catalog
from auto_mas_mcp.plugin import McpTool

URL = "http://127.0.0.1:36164/api/plugin/mcp/http"


def test_recursive_specialist_schema_and_query_arguments():
    ref = {"$ref": "#/components/schemas/Node"}
    node = {
        "type": "object",
        "properties": {"next": {"anyOf": [ref, {"type": "null"}]}},
    }
    operation = {
        "operationId": "options",
        "tags": ["Get"],
        "x-auto-mas-mcp": True,
        "parameters": [{"in": "query", "name": "lang", "schema": {"type": "string"}}],
        "requestBody": {"content": {"application/json": {"schema": ref}}},
    }
    path = "/api/plugin/demo/options"
    doc = {
        "components": {"schemas": {"Node": node}},
        "paths": {path: {"post": operation}},
    }
    tool = catalog(doc, writable=False)["options"]
    schema = tool.tool.inputSchema
    assert schema["properties"]["next"]["anyOf"] == [
        {"$ref": "#/$defs/Node"},
        {"type": "null"},
    ]
    assert schema["$defs"]["Node"]["properties"]["next"] == schema["properties"]["next"]
    assert tool.inputs({"lang": "ja", "next": None}) == (
        path,
        {"lang": "ja"},
        {"next": None},
    )
    assert "lang" not in node["properties"]
    del operation["x-auto-mas-mcp"]
    assert not catalog(doc, writable=True)


def test_wheel_metadata_and_assets():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]
    dist = distribution(project["name"])
    assert dist.version == project["version"]
    assert set(dist.metadata["Keywords"].split(",")) == set(project["keywords"])
    assert set(map(Requirement, dist.requires)) == set(
        map(Requirement, project["dependencies"])
    )
    assert issubclass(PLUGIN, ToolPlugin)
    assert PLUGIN.decl.tool_class is McpTool
    ui = files("auto_mas_mcp").joinpath("ui")
    manifest = json.loads(ui.joinpath("manifest.json").read_text("utf-8"))
    assert manifest["bindings"] == [{"surface": "tools", "page": "tool"}]
    web = manifest["pages"]["tool"]["web"]
    for name in [web["entry"], *web["styles"]]:
        assert ui.joinpath(name).read_bytes()


@pytest.fixture
def service(monkeypatch):
    plugin = PLUGIN()
    entry = McpTool()
    monkeypatch.setattr(plugin, "instances", lambda: [entry])
    app = FastAPI()
    app.add_api_route("/api/plugin/mcp/http", plugin.http, methods=["POST", "GET"])
    calls = []

    @app.post("/api/scripts/get", operation_id="read")
    async def read(body: dict):
        return {"code": 200, "data": body}

    @app.post("/api/dispatch/start", operation_id="start")
    async def start():
        calls.append("start")
        return {"code": 409, "message": "busy"}

    @app.get("/api/dispatch/task/{task_id}", operation_id="task")
    async def task(task_id: str):
        return {"id": task_id}

    @app.get(
        "/api/plugin/extra/query",
        operation_id="extra",
        openapi_extra={"x-auto-mas-mcp": True},
    )
    async def extra():
        return {}

    @app.post(
        "/api/plugin/extra/change",
        operation_id="change",
        openapi_extra={"x-auto-mas-mcp": True},
    )
    async def change():
        calls.append("change")
        return {}

    @app.get("/api/private", operation_id="private")
    async def private():
        calls.append("private")
        return {}

    return app, entry.service, calls


@pytest.mark.asyncio
async def test_current_permissions_apply_to_cached_clients(service):
    app, config, calls = service
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
        assert (await client.post(URL, json={})).status_code == 404
        assert not config.allow_writes
        config.enabled = True
        assert (await client.get(URL)).status_code == 405
        async with streamable_http_client(URL, http_client=client) as (rx, tx, _):
            async with ClientSession(rx, tx) as session:
                await session.initialize()
                listing = await session.list_tools()
                assert {t.name for t in listing.tools} == {"read", "task", "extra"}
                assert all(t.annotations.readOnlyHint for t in listing.tools)
                assert not (await session.call_tool("read", {})).isError
                task = await session.call_tool("task", {"task_id": "demo-1"})
                assert json.loads(task.content[0].text)["id"] == "demo-1"
                invalid = await session.call_tool("task", {"task_id": "../../private"})
                assert invalid.isError
                assert (await session.call_tool("start")).isError
                assert not calls
                config.allow_writes = True
                assert {t.name for t in (await session.list_tools()).tools} == {
                    "read",
                    "task",
                    "extra",
                    "start",
                    "change",
                }
                assert (await session.call_tool("private")).isError
                assert (await session.call_tool("start")).isError
                assert not (await session.call_tool("change")).isError
                config.allow_writes = False
                assert (await session.call_tool("start")).isError
                assert (await session.call_tool("change")).isError
                assert calls == ["start", "change"]
        config.enabled = False
        assert (await client.post(URL, json={})).status_code == 404


@pytest.mark.asyncio
async def test_only_local_clients(service, monkeypatch):
    app, config, calls = service
    config.enabled = True
    config.allow_writes = True
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
        for headers, status in [
            ({"Origin": "https://example.org"}, 403),
            ({"Host": "example.org:36164"}, 421),
        ]:
            assert (
                await client.post(URL, headers=headers, json={})
            ).status_code == status
        for flag in ("is_worker", "is_remote_request"):
            with monkeypatch.context() as ctx:
                ctx.setattr("auto_mas_mcp.plugin." + flag, lambda: True)
                assert (await client.post(URL, json={})).status_code == 404
    transport = httpx.ASGITransport(app=app, client=("192.0.2.1", 1234))
    async with httpx.AsyncClient(transport=transport) as client:
        assert (await client.post(URL, json={})).status_code == 403
    assert not calls
