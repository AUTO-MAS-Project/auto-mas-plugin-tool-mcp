"""通过宿主插件网关提供本机 MCP，不创建额外的监听端口。"""

from typing import Annotated, cast

import httpx
from auto_mas_core import (
    ConfigGroup,
    TagItem,
    ToolDecl,
    ToolEntry,
    ToolPlugin,
    UiVisibility,
    plugin_route,
    ui,
    ui_visibility,
    virtual_field,
)
from auto_mas_core.execution_session import is_worker
from auto_mas_core.host import core
from auto_mas_core.host.config_errors import ReportableError
from auto_mas_core.host.utils import is_remote_request
from fastapi import Request, Response
from pydantic import Field


def text(key: str) -> str:
    return core.I18n.plugin_text("mcp", f"panel.{key}")


class McpTool(ToolEntry):
    class Service(ConfigGroup):
        enabled: bool = Field(False, description="启用 MCP 服务")
        allow_writes: Annotated[bool, ui(span=12)] = Field(
            False, description="允许写入配置和启停任务"
        )

    service: Service = Field(default_factory=Service, description="服务配置")

    @ui_visibility("service.enabled")
    def local_only(self) -> UiVisibility:
        if is_worker() or is_remote_request():
            return UiVisibility.DISABLE
        return UiVisibility.SHOW

    @ui_visibility("service.allow_writes")
    def write_visibility(self) -> UiVisibility:
        return self.local_only() if self.service.enabled else UiVisibility.DISABLE

    @virtual_field("ui.tag")
    def compute_tag(self) -> TagItem:
        if not self.service.enabled or is_worker():
            return TagItem(text=text("tag.off"), color="default")
        if self.service.allow_writes:
            return TagItem(text=text("tag.write"), color="orange")
        return TagItem(text=text("tag.read"), color="green")


def local_settings(sender, event):
    if event.value != event.old_value and (is_remote_request() or is_worker()):
        raise ReportableError(text("local"))


class McpPlugin(ToolPlugin):
    tool_type_key = "mcp"
    decl = ToolDecl(tool_class=McpTool)

    async def on_enable(self) -> None:
        McpTool.connect(local_settings, phase="runtime", group="service")

    async def on_disable(self) -> None:
        McpTool.disconnect(local_settings, phase="runtime", group="service")

    async def on_teardown(self) -> None:
        await self.on_disable()

    async def on_fail_cleanup(self, during, lifecycle_context, exc) -> None:
        await self.on_disable()

    def permissions(self) -> bool | None:
        """None 表示关闭，False 表示只读。每次调用都以当前已保存的配置为准。"""
        if is_worker() or is_remote_request():
            return None
        entry = cast(McpTool | None, next(iter(self.instances()), None))
        if not entry or not entry.service.enabled:
            return None
        return entry.service.allow_writes

    @plugin_route("/status", local_tool=True)
    async def status(self, request: Request) -> dict:
        if is_worker() or is_remote_request():
            return {"state": "local"}
        port = request.scope["server"][1]
        url = f"http://127.0.0.1:{port}/api/plugin/mcp/http"
        writable = self.permissions()
        if writable is None:
            return {"state": "off", "url": url}
        # 通过实际网关检查协议与工具发现，不执行任何业务工具。
        transport = httpx.ASGITransport(app=request.app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport) as client:
            response = await client.post(
                url,
                headers={"Accept": "application/json, text/event-stream"},
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            )
        if response.status_code != 200:
            return {"state": "failed", "url": url}
        tools = response.json().get("result", {}).get("tools")
        if not tools:
            return {"state": "failed", "url": url}
        return {
            "state": "write" if writable else "read",
            "count": len(tools),
            "url": url,
        }

    @plugin_route("/http", methods=["GET", "POST", "DELETE"])
    async def http(self, request: Request) -> Response:
        if not request.client or request.client.host not in {"127.0.0.1", "::1"}:
            return Response(status_code=403)
        if "origin" in request.headers or len(request.headers.getlist("host")) != 1:
            return Response(status_code=403)
        if self.permissions() is None:
            return Response(status_code=404)
        if request.method != "POST":
            return Response(status_code=405, headers={"Allow": "POST"})
        from .server import serve

        return await serve(request, self.permissions)


PLUGIN = McpPlugin
