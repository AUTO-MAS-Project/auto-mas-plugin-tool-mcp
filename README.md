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

# MCP 服务

在 AUTO-MAS 的工具箱中为本机 MCP 客户端提供 Streamable HTTP 服务。插件沿用宿主端口，首次安装默认关闭，不导入旧版设置。

## 连接

1. 在插件中心启用插件，打开「工具箱 → MCP 服务」。
2. 打开「服务配置」右侧的总开关，点击「检查服务」。
3. 点击「复制地址」，在本机 MCP 客户端选择 Streamable HTTP，粘贴地址并连接。以页面显示的实际端口为准，生产环境通常为 `http://127.0.0.1:36163/api/plugin/mcp/http`。
4. 更改权限后，重新获取客户端工具列表。关闭服务或停用插件后，已有客户端也无法继续调用。

## 访问权限

- 默认只读。可查询托管、账号、游戏绑定、计划、队列、执行状态和历史记录。
- 「允许写入配置和启停任务」同时开放创建、更新、排序和任务启停。专项插件可通过 `x-auto-mas-mcp` 显式提供工具，未明确标记为查询的 POST 工具只在开放写入后可用。
- 只接受主桌面的本机连接，拒绝远程网关及携带 Origin 的浏览器请求。服务没有单独的客户端口令，同机进程均可能访问，查询结果可能含账号和路径等隐私。只在可信设备及客户端上使用，核对客户端的数据发送范围，用完请关闭服务。
- 检查服务会读取当前权限和可用工具，不会实际修改配置或启动任务。

## 开发

在 `frontend` 下运行 `npm ci`、`npm run typecheck`、`npm run build` 和 `npm test`。在仓库根目录运行 `uv build --wheel`。使用与项目依赖匹配的 AUTO-MAS 宿主及 SDK，在隔离环境安装 wheel 和 MCP 依赖，运行 `python -m pytest tests`。

## 维护更新日志

用户可见改动请新增一个 [`changelog.d/` 碎片](changelog.d/README.md)，日常 PR 不改版本号和根日志。
发版 PR 由维护者标记 `release` 后按现有版本约定运行 `python scripts/changelog.py collect`；标签本身不发布版本。
