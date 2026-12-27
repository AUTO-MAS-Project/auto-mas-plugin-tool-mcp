<!-- auto-mas:i18n
{
  "display_name_i18n": {"zh_CN": "MCP 服务", "en": "MCP Service", "ja": "MCP サービス"},
  "description_i18n": {
    "zh_CN": "让本机 MCP 客户端查询 AUTO-MAS 配置和任务，按需允许写入配置和启停任务。",
    "en": "Query AUTO-MAS from a local MCP client with optional configuration changes and task control.",
    "ja": "ローカルの MCP クライアントから設定とタスクを照会し、必要に応じて変更や操作を許可します。"
  },
  "tags_i18n": {"zh_CN": ["MCP", "自动化"], "en": ["MCP", "automation"], "ja": ["MCP", "自動化"]}
}
-->

<h1 align="center">AUTO-MAS · MCP 服务</h1>

<p align="center">让本机 MCP 客户端查询和管理 AUTO-MAS 任务。</p>

<p align="center">
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/stargazers"><img alt="Stars" src="https://img.shields.io/github/stars/AUTO-MAS-Project/auto-mas-plugin-tool-mcp?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/forks"><img alt="Forks" src="https://img.shields.io/github/forks/AUTO-MAS-Project/auto-mas-plugin-tool-mcp?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/commits/main"><img alt="最近提交" src="https://img.shields.io/github/last-commit/AUTO-MAS-Project/auto-mas-plugin-tool-mcp?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/graphs/contributors"><img alt="贡献人数" src="https://img.shields.io/github/contributors/AUTO-MAS-Project/auto-mas-plugin-tool-mcp?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/ci.yml?style=flat-square"></a>
  <a href="https://pypi.org/project/auto-mas-mcp/"><img alt="PyPI" src="https://img.shields.io/pypi/v/auto-mas-mcp?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/blob/main/LICENSE"><img alt="许可证" src="https://img.shields.io/github/license/AUTO-MAS-Project/auto-mas-plugin-tool-mcp?style=flat-square"></a>
</p>

<!-- maintainers:start -->
**主要负责人**　[@DLmaster361](https://github.com/DLmaster361)
<!-- maintainers:end -->

## 功能介绍

本机 MCP 客户端可以通过 Streamable HTTP 查询托管、账号、设备绑定、计划、队列及历史记录。服务默认关闭，首次启用后只开放查询。需要编辑配置或启停任务时，可单独打开写入权限。

## 首次使用

1. 在插件中心启用插件，打开「工具箱 → MCP 服务」。
2. 打开「服务配置」右侧的总开关，点击「检查服务」。
3. 点击「复制地址」，在本机 MCP 客户端选择 Streamable HTTP，粘贴地址并连接。以页面显示的实际端口为准，生产环境通常为 `http://127.0.0.1:36163/api/plugin/mcp/http`。
4. 更改权限后，重新获取客户端工具列表。关闭服务或停用插件后，已有客户端也无法继续调用。

### 访问权限

- 默认只读。可查询托管、账号、游戏绑定、计划、队列、执行状态和历史记录。
- 「允许写入配置和启停任务」同时开放创建、更新、排序和任务启停。专项插件可通过 `x-auto-mas-mcp` 显式提供工具，未明确标记为查询的 POST 工具只在开放写入后可用。
- 只接受主桌面的本机连接，拒绝远程网关及携带 Origin 的浏览器请求。服务没有单独的客户端口令，同机进程均可能访问，查询结果可能含账号和路径等隐私。只在可信设备及客户端上使用，核对客户端的数据发送范围，用完请关闭服务。
- 检查服务会读取当前权限和可用工具，不会实际修改配置或启动任务。

## 问题反馈

遇到问题或有功能建议，请前往 [AUTO-MAS 主仓 Issues](https://github.com/AUTO-MAS-Project/AUTO-MAS/issues) 反馈。

## 参与贡献

先阅读[插件开发与调试](https://doc.auto-mas.top/developer/plugins/fundamentals/develop.html)。插件源码位于 [src](https://github.com/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/tree/main/src)，SDK 和第三方依赖见 [pyproject.toml](https://github.com/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/blob/main/pyproject.toml)。历次更新见[更新日志](https://github.com/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/blob/main/CHANGELOG.md)。

<details>
<summary>开发、测试与发布说明</summary>

在 `frontend` 下运行 `npm ci`、`npm run typecheck`、`npm run build` 和 `npm test`。在仓库根目录运行 `uv build --wheel`。使用与项目依赖匹配的 AUTO-MAS 宿主及 SDK，在隔离环境安装 wheel 和 MCP 依赖，运行 `python -m pytest tests`。

</details>

## 关于

### 特别鸣谢

- 感谢 [Model Context Protocol](https://modelcontextprotocol.io/) 社区维护协议规范和客户端开发工具。

### 贡献者

感谢以下贡献者对本项目做出的贡献

<a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-tool-mcp/graphs/contributors">

  <img src="https://contrib.rocks/image?repo=AUTO-MAS-Project/auto-mas-plugin-tool-mcp" />

</a>

### Star History

[![仓库 Star 趋势](https://api.star-history.com/chart?repos=AUTO-MAS-Project/auto-mas-plugin-tool-mcp&type=date)](https://www.star-history.com/?repos=AUTO-MAS-Project/auto-mas-plugin-tool-mcp&type=date)

### 官方社区

欢迎加入 AUTO-MAS 项目组官方社群！

- QQ 交流群：[957750551](https://qm.qq.com/q/bd9fISNoME)
- QQ 开发者交流群：[1094208135](https://qm.qq.com/q/MJYbfjwScM)
- Telegram：[@AUTO_MAS_top](https://t.me/AUTO_MAS_top)
