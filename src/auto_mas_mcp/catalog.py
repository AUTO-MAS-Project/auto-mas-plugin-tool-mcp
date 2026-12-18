"""将当前 OpenAPI 契约投影为 MCP 工具，按方法和路径限定权限。"""

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from mcp.types import Tool, ToolAnnotations

READ = {
    ("POST", "/api/scripts/get"),
    ("POST", "/api/scripts/user/get"),
    ("POST", "/api/info/combox/plan"),
    ("POST", "/api/games/types"),
    ("POST", "/api/games/get"),
    ("POST", "/api/games/binding/options"),
    ("POST", "/api/plan/get"),
    ("POST", "/api/queue/get"),
    ("POST", "/api/queue/item/get"),
    ("POST", "/api/queue/time/get"),
    ("GET", "/api/dispatch/runtime-snapshot"),
    ("GET", "/api/dispatch/task/{task_id}"),
    ("POST", "/api/history/search"),
    ("POST", "/api/history/detail"),
}
WRITE = {
    ("POST", "/api/scripts/add"),
    ("POST", "/api/scripts/update"),
    ("POST", "/api/scripts/user/add"),
    ("POST", "/api/scripts/user/update"),
    ("POST", "/api/plan/add"),
    ("POST", "/api/plan/update"),
    ("POST", "/api/queue/add"),
    ("POST", "/api/queue/update"),
    ("POST", "/api/queue/item/add"),
    ("POST", "/api/queue/item/update"),
    ("POST", "/api/queue/item/order"),
    ("POST", "/api/queue/time/add"),
    ("POST", "/api/queue/time/update"),
    ("POST", "/api/queue/time/order"),
    ("POST", "/api/dispatch/start"),
    ("POST", "/api/dispatch/stop"),
}

TASK_HELP = {
    "/api/dispatch/task/{task_id}": (
        "按 taskId 查询运行状态和最近的终态。返回 404 表示结果未知。"
        "任务从运行快照中消失不代表成功。"
    ),
    "/api/history/search": (
        "可用 DAILY 模式按运行日期查询历史，核对账号、托管、时间和状态，"
        "再用 recordId 获取详情。此接口不能按 taskId 精确查询。"
        "记录缺失或无法唯一对应时，结果未知。"
    ),
}


def local_schema(schema: dict, models: dict) -> dict:
    """把引用限制在单个工具内。先登记后展开，支持递归和多处复用。"""
    definitions = {}

    def rewrite(value: Any) -> Any:
        if isinstance(value, list):
            return [rewrite(item) for item in value]
        if not isinstance(value, dict):
            return value
        result = {key: rewrite(item) for key, item in value.items()}
        ref = result.get("$ref", "")
        if ref.startswith("#/components/schemas/"):
            name = ref.split("/")[-1]
            result["$ref"] = f"#/$defs/{name}"
            if name not in definitions:
                definitions[name] = {}
                definitions[name] = rewrite(models[name])
        return result

    result = rewrite(schema)
    if definitions:
        result["$defs"] = definitions
    return result


@dataclass(frozen=True)
class Operation:
    tool: Tool
    method: str
    path: str
    parameters: dict[str, str]
    body: bool

    def inputs(self, arguments: dict) -> tuple[str, dict, dict | None]:
        path, query, data = self.path, {}, arguments.copy()
        for name, location in self.parameters.items():
            if location == "path":
                value = str(data.pop(name))
                if value in {".", ".."} or not re.fullmatch(r"[\w.:-]+", value):
                    raise ValueError("Invalid path parameter")
                path = path.replace("{" + name + "}", quote(value, safe=""))
            elif name in data:
                query[name] = data.pop(name)
        if "{" in path or (data and not self.body):
            raise ValueError("Invalid arguments")
        return path, query, data if self.body else None


def catalog(document: dict, writable: bool) -> dict[str, Operation]:
    models = document.get("components", {}).get("schemas", {})
    tools = {}
    for path, item in document["paths"].items():
        for verb in ("get", "post", "put", "patch", "delete"):
            if verb not in item:
                continue
            op = item[verb]
            method = verb.upper()
            route = method, path
            if route in READ or route in WRITE:
                readonly = route in READ
            elif op.get("x-auto-mas-mcp") is True and path.startswith("/api/"):
                # 专项必须显式声明。无法判定为查询时，只在允许写入后开放。
                tags = set(op.get("tags", []))
                readonly = (verb == "get" or (verb == "post" and "Get" in tags)) and (
                    not tags.intersection({"Add", "Update", "Delete", "Action"})
                )
            else:
                continue
            if not writable and not readonly:
                continue
            name = op.get("operationId", "")
            if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", name):
                continue
            content = op.get("requestBody", {}).get("content", {})
            body = content.get("application/json", {}).get("schema", {})
            if content and not body:
                continue
            if "$ref" in body:
                body = models[body["$ref"].split("/")[-1]]
            schema = {"type": "object", **body}
            fields = schema["properties"] = dict(body.get("properties", {}))
            required = list(body.get("required", []))
            params = {}
            for param in op.get("parameters", []):
                if param["in"] not in {"query", "path"}:
                    continue
                key = param["name"]
                fields[key] = param["schema"]
                params[key] = param["in"]
                if param.get("required"):
                    required.append(key)
            if required:
                schema["required"] = required
            description = op.get("description") or op.get("summary") or path
            if path in TASK_HELP:
                description += "\n\n" + TASK_HELP[path]
            tool = Tool(
                name=name,
                description=description,
                inputSchema=local_schema(schema, models),
                annotations=ToolAnnotations(readOnlyHint=readonly),
            )
            tools[name] = Operation(tool, method, path, params, bool(content))
    return tools
