"""Convert drf-spectacular OpenAPI schema to markdown API reference with real examples."""
import json
import sys
import yaml
from pathlib import Path


SECTION_ORDER = [
    ("stocks", "股票行情"),
    ("rps", "RPS 指标"),
    ("rsi", "RSI 指标"),
    ("sectors", "板块"),
    ("pullback", "选股扫描"),
    ("sync", "数据同步"),
    ("stats", "统计"),
    ("financial", "财务数据"),
]


def resolve(schema, root):
    if isinstance(schema, dict) and "$ref" in schema:
        obj = root
        for part in schema["$ref"].split("/")[1:]:
            obj = obj[part]
        return obj
    return schema


def make_example(schema, root, depth=0):
    """Fallback: generate placeholder example from schema."""
    schema = resolve(schema, root)
    t = schema.get("type")
    if t == "object":
        props = schema.get("properties", {})
        if not props:
            return "{}"
        items = []
        for k, v in props.items():
            val = make_example(v, root, depth + 1)
            items.append(f'{"  " * (depth + 1)}"{k}": {val}')
        return "{\n" + ",\n".join(items) + "\n" + "  " * depth + "}"
    if t == "array":
        val = make_example(schema.get("items", {}), root, depth + 1)
        return f"[{val}]"
    if t == "string":
        return '"string"'
    if t == "integer":
        return "0"
    if t == "number":
        return "0.0"
    if t == "boolean":
        return "true"
    return '"..."'


def field_table(schema, root):
    schema = resolve(schema, root)
    if schema.get("type") != "object" or "properties" not in schema:
        return ""
    lines = ["| 字段 | 类型 | 可空 | 说明 |", "|------|------|------|------|"]
    required = set(schema.get("required", []))
    for name, prop in schema["properties"].items():
        prop = resolve(prop, root)
        ptype = prop.get("type", "")
        if prop.get("format"):
            ptype = prop["format"]
        if ptype == "array":
            items = resolve(prop.get("items", {}), root)
            ptype = f"{items.get('type', 'object')}[]"
        nullable = prop.get("nullable", False)
        req = "可空" if nullable or name not in required else ""
        desc = prop.get("description", "")
        lines.append(f"| {name} | {ptype} | {req} | {desc} |")
    return "\n".join(lines)


def get_example_from_spec(resp_spec):
    """Extract example value from OpenAPI response spec."""
    content = resp_spec.get("content", {})
    json_content = content.get("application/json", {})
    examples = json_content.get("examples", {})
    if examples:
        first = next(iter(examples.values()))
        return first.get("value")
    return None


def process_endpoint(path, method, spec, root):
    lines = [f"### {spec.get('summary', '')}\n"]
    lines.append(f"```\n{method.upper()} {path}\n```\n")

    desc = spec.get("description", "")
    if desc and desc != spec.get("summary"):
        lines.append(f"{desc}\n")

    # Parameters
    params = spec.get("parameters", [])
    if params:
        lines += ["**参数:**\n", "| 参数 | 位置 | 类型 | 必填 | 说明 |",
                   "|------|------|------|------|------|"]
        for p in params:
            ptype = p.get("schema", {}).get("type", "")
            req = "**是**" if p.get("required") else "否"
            lines.append(f"| {p['name']} | {p.get('in', '')} | {ptype} | {req} | {p.get('description', '')} |")
        lines.append("")

    # Request body
    rb = spec.get("requestBody")
    if rb:
        for ct, ct_spec in rb.get("content", {}).items():
            ct_schema = resolve(ct_spec.get("schema", {}), root)
            lines.append(f"**请求体** (`{ct}`):\n")
            if ct_schema.get("type") == "object" and ct_schema.get("properties"):
                lines += ["| 字段 | 类型 | 说明 |", "|------|------|------|"]
                for k, v in ct_schema["properties"].items():
                    v = resolve(v, root)
                    lines.append(f"| {k} | {v.get('type', '')} | {v.get('description', '')} |")
                lines.append("")

    # Responses
    for code, resp in spec.get("responses", {}).items():
        if not code.startswith("2") or "content" not in resp:
            continue
        resp_schema = resp["content"].get("application/json", {}).get("schema")
        if not resp_schema:
            continue
        resp_schema = resolve(resp_schema, root)
        lines.append(f"**响应** (`{code}`):\n")

        # Use embedded example from @extend_schema(examples=...)
        real_example = get_example_from_spec(resp)
        if real_example:
            lines.append(f"```json\n{json.dumps(real_example, indent=2, ensure_ascii=False)}\n```\n")
        else:
            lines.append(f"```json\n{make_example(resp_schema, root)}\n```\n")

        ft = field_table(resp_schema, root)
        if ft:
            lines += [ft, ""]

    return "\n".join(lines)


def main():
    schema_path = Path(__file__).parent.parent / "docs" / "openapi.yaml"
    if not schema_path.exists():
        print(f"Error: {schema_path} not found. Run: python manage.py spectacular --file docs/openapi.yaml")
        sys.exit(1)

    with open(schema_path, encoding="utf-8") as f:
        root = yaml.safe_load(f)

    paths = root.get("paths", {})
    info = root.get("info", {})

    sections = {}
    for path_key, path_spec in paths.items():
        for method, spec in path_spec.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue
            section = "other"
            path_part = path_key.strip("/").replace("api/", "").split("/")[0]
            for key, _ in SECTION_ORDER:
                if key == path_part:
                    section = key
                    break
            sections.setdefault(section, []).append((path_key, method, spec))

    md = [f"# {info.get('title', 'API')} 接口文档\n"]
    md.append(f"{info.get('description', '')}\n")
    md.append("基础路径: `/api/`\n\n---\n")

    md.append("## 目录\n")
    for key, label in SECTION_ORDER:
        if key in sections:
            md.append(f"- [{label}](#{label.replace(' ', '-')})")
    md.append("\n---\n")

    for key, label in SECTION_ORDER:
        if key not in sections:
            continue
        md.append(f"## {label}\n")
        for path_key, method, spec in sorted(sections[key], key=lambda x: (x[1] != "get", x[0])):
            md.append(process_endpoint(path_key, method, spec, root))
        md.append("---\n")

    md += ["## 通用说明\n", "### 股票代码格式\n",
           "统一使用 `sh.600519`（沪市）或 `sz.000858`（深市）格式。\n",
           "### 在线文档\n",
           "- Swagger UI: `/api/docs/`\n- ReDoc: `/api/redoc/`\n- OpenAPI Schema: `/api/schema/`\n"]

    output_path = schema_path.parent / "api_reference.md"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"Generated: {output_path}")


if __name__ == "__main__":
    main()
