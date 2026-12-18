"""用真实宿主 SDK 验证刚构建并安装的 wheel，不跳过缺少 SDK 的测试。"""

from __future__ import annotations

import json
import tomllib
from importlib.metadata import distribution
from importlib.resources import files
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]


def test_wheel_metadata_and_assets() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    dist = distribution(project["name"])
    assert dist.version == project["version"]
    assert {item.strip() for item in dist.metadata["Keywords"].split(",")} == set(
        project["keywords"]
    )
    assert {Requirement(req) for req in dist.requires or ()} == {
        Requirement(req) for req in project["dependencies"]
    }

    root = files("my_plugin")
    ui = root.joinpath("ui")
    if (ROOT / "frontend" / "package.json").is_file():
        manifest = json.loads(ui.joinpath("manifest.json").read_text(encoding="utf-8"))
        assert manifest["manifestVersion"] == 1
        web = manifest["pages"]["settings"]["web"]
        assert web["panelApi"] == 2
        assert "__AUTO_MAS_PLUGIN_MODULE__" in ui.joinpath(web["entry"]).read_text(
            encoding="utf-8"
        )
        assert all(ui.joinpath(style).is_file() for style in web["styles"])

    locales = [
        set(
            json.loads(
                root.joinpath("i18n", f"{lang}.json").read_text(encoding="utf-8")
            )
        )
        for lang in ("zh_CN", "en", "ja")
    ]
    assert locales[0] == locales[1] == locales[2]


@pytest.mark.asyncio
async def test_plugin_ws_relay_forwarding() -> None:
    from auto_mas_core import BasePlugin

    from my_plugin import PLUGIN
    from my_plugin.plugin import MyPluginConfig

    assert issubclass(PLUGIN, BasePlugin)
    plugin = PLUGIN(MyPluginConfig())
    relay = AsyncMock()
    relay.send_completed.return_value = True
    relay.send_failed.return_value = True
    relay.send_error.return_value = True
    plugin.bind_ws_relay(relay)

    await plugin.on_enable()
    assert await plugin.notify_task_completed("全部任务完成") is True
    assert await plugin.notify_task_failed("第 2 个账号执行失败") is True
    assert await plugin.notify_brief_error("连接超时") is True
    await plugin.on_disable()
    relay.send_completed.assert_awaited_once_with(
        "全部任务完成", project_name="My Plugin", image=None
    )
    relay.send_failed.assert_awaited_once_with(
        "第 2 个账号执行失败", project_name="My Plugin", image=None
    )
    relay.send_error.assert_awaited_once_with("连接超时", project_name="My Plugin")
