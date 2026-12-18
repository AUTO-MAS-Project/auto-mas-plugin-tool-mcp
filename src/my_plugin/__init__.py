"""AUTO-MAS 合规插件标准模板入口。"""

from .plugin import MyPlugin

PLUGIN = MyPlugin

__all__ = ["PLUGIN", "MyPlugin"]
