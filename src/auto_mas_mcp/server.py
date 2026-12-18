"""每次 POST 在插件路由内完成一次无状态 Streamable HTTP 交换。"""

import json
from collections.abc import Callable

import httpx
from fastapi import Request, Response
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import CallToolResult, TextContent, Tool

from .catalog import Operation, catalog


def result(message: str, *, error: bool = True) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=message)], isError=error
    )


async def invoke(app, operation: Operation, arguments: dict) -> CallToolResult:
    """只复用宿主的 ASGI 服务，客户端不能指定目标地址或透传请求头。"""
    try:
        path, query, body = operation.inputs(arguments)
    except (KeyError, ValueError):
        return result("Invalid tool arguments")
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1"
    ) as client:
        response = await client.request(operation.method, path, params=query, json=body)
    if not response.is_success:
        # FastAPI 的验证错误可能携带原始参数。
        return result(f"AUTO-MAS HTTP {response.status_code}")
    try:
        data = response.json()
    except ValueError:
        return result("Invalid AUTO-MAS response")
    error = isinstance(data, dict) and (
        data.get("code", 200) != 200 or data.get("status") == "error"
    )
    return result(json.dumps(data, ensure_ascii=False), error=error)


async def serve(request: Request, permissions: Callable[[], bool | None]) -> Response:
    server = Server(
        "AUTO-MAS",
        instructions=(
            "先查询真实 ID 和可选值，只提交要修改的字段并在保存后回读。"
            "写入配置和启停任务须得到用户授权。任务受理不代表执行成功，"
            "用 taskId 查询终态，过期记录查询历史。"
        ),
    )
    tools = {}

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        writable = permissions()
        if writable is None:
            return []
        tools.clear()
        tools.update(catalog(request.app.openapi(), writable))
        return [op.tool for op in tools.values()]

    # 宿主经由原 FastAPI 路由验证请求，避免 JSON Schema 再次展开动态模型。
    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict) -> CallToolResult:
        if not tools:
            await list_tools()
        op = tools.get(name)
        writable = permissions()
        if (
            op is None
            or writable is None
            or (not writable and not op.tool.annotations.readOnlyHint)
        ):
            return result("Tool unavailable or permission denied")
        return await invoke(request.app, op, arguments)

    port = request.scope["server"][1]
    hosts = ["127.0.0.1", "localhost", "[::1]"]
    manager = StreamableHTTPSessionManager(
        app=server,
        stateless=True,
        json_response=True,
        security_settings=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[f"{host}:{port}" for host in hosts]
            + (hosts if port == 80 else []),
            allowed_origins=[],
        ),
    )
    # 网关要求返回 Response。仅缓冲单次 JSON 响应，退出前释放 SDK 任务组。
    response = Response()
    chunks = []

    async def send(message):
        if message["type"] == "http.response.start":
            response.status_code = message["status"]
            response.raw_headers = list(message["headers"])
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    async with manager.run():
        await manager.handle_request(request.scope, request.receive, send)
    response.body = b"".join(chunks)
    return response
