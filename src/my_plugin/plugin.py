"""最小合规 BasePlugin 骨架：演示配置声明、HTTP 路由与框架 WebSocket 转接。"""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType
from typing import Any

from auto_mas_core import (
    BasePlugin,
    ConfigGroup,
    PluginConfig,
    PluginWsImage,
    plugin_route,
)
from pydantic import Field


class MyPluginGeneralGroup(ConfigGroup):
    """插件基础配置分组。"""

    enabled: bool = Field(default=True, description="plugins.my_plugin.fields.enabled")
    project_label: str = Field(
        default="My Plugin",
        description="plugins.my_plugin.fields.projectLabel",
    )


class MyPluginConfig(PluginConfig):
    """插件根配置入口。"""

    general: MyPluginGeneralGroup = Field(
        default_factory=MyPluginGeneralGroup,
        description="plugins.my_plugin.title",
    )


class MyPlugin(BasePlugin):
    """合规插件示例：仅通过 auto_mas_core 公开 SDK 与宿主交互。"""

    config_class = MyPluginConfig
    provides_services = MappingProxyType({"my_plugin.status": "get_status"})

    async def on_enable(self) -> None:
        """启用时准备插件业务状态，不在模块顶层产生宿主副作用。"""

    async def on_disable(self) -> None:
        """停用时释放插件自身资源。"""

    def get_status(self) -> dict[str, Any]:
        """对外提供的公开服务方法（禁止以 `_` 开头）。"""
        enabled = bool(
            getattr(self.config, "general", None) and self.config.general.enabled
        )
        return {"plugin": self.plugin_name, "enabled": enabled}

    async def notify_task_completed(
        self,
        summary: str,
        *,
        image_path: Path | None = None,
    ) -> bool:
        """经框架 WebSocket 转接入口推送任务完成通知（自动标注项目名与日期）。"""
        image = PluginWsImage.from_path(image_path) if image_path is not None else None
        return await self.ws_relay.send_completed(
            summary,
            project_name=self._project_label(),
            image=image,
        )

    async def notify_task_failed(
        self,
        summary: str,
        *,
        image_path: Path | None = None,
    ) -> bool:
        """经框架 WebSocket 转接入口推送任务失败通知。"""
        image = PluginWsImage.from_path(image_path) if image_path is not None else None
        return await self.ws_relay.send_failed(
            summary,
            project_name=self._project_label(),
            image=image,
        )

    async def notify_brief_error(self, message: str) -> bool:
        """经框架 WebSocket 转接入口推送简短报错，严禁私建 WebSocket 直连 MAS。"""
        return await self.ws_relay.send_error(
            message,
            project_name=self._project_label(),
        )

    def _project_label(self) -> str | None:
        general = getattr(self.config, "general", None)
        label = getattr(general, "project_label", "") if general is not None else ""
        return label.strip() or None

    @plugin_route("/status", methods=["GET"])
    async def api_status(self) -> dict[str, Any]:
        """挂载在 /api/plugins/my_plugin/status 的只读接口示例。"""
        return self.get_status()
