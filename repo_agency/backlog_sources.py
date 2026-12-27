"""Parse issue exports as data. Never resolve URLs, execute commands or send credentials."""

from . import project

SOURCES = ("github", "jira", "feishu", "json")


def _identifier(value):
    if type(value) is int and value > 0:
        value = str(value)
    if not isinstance(value, str) or not value.strip() or len(value) > 200 or not value.isprintable():
        raise ValueError("外部需求缺少有效 ID。")
    return value.strip()


def _feishu(value):
    if isinstance(value, list):
        return "".join(
            v.get("text", "") for v in value if isinstance(v, dict) and isinstance(v.get("text"), str)
        )
    return value


def exported(source, payload):
    """Yield normalized, untrusted proposals from a single bounded export batch."""
    if source not in SOURCES:
        raise ValueError("需求来源应为 github、jira、feishu 或 json。")
    if len(project.encode(payload)) > 2_000_000:
        raise ValueError("需求导入数据过大，请拆分到每批 2 MB 以内。")
    if source == "feishu" and isinstance(payload, dict):
        payload = payload.get("data", payload)
    if isinstance(payload, dict):
        payload = payload.get("issues" if source == "jira" else "items")
    if not isinstance(payload, list) or len(payload) > 100:
        raise ValueError("每批应为不超过 100 个需求的数组。")
    for row in payload:
        if not isinstance(row, dict):
            raise ValueError("每条需求应为 JSON 对象。")
        fields = row.get("fields", {})
        if source in ("jira", "feishu") and not isinstance(fields, dict):
            raise ValueError("导出记录缺少 fields 对象。")
        if source == "github":
            # GitHub's REST issue list includes pull requests.
            if "pull_request" in row:
                continue
            external = row.get("id") or row.get("number")
            request = row.get("title")
        elif source == "jira":
            external, request = row.get("key"), fields.get("summary")
        elif source == "feishu":
            external = row.get("record_id") or row.get("id")
            request = _feishu(fields.get("需求") or fields.get("标题") or fields.get("title"))
        else:
            external = row.get("id") or row.get("external_id")
            request = row.get("request") or row.get("title")
        data = {"request": request, "source": source}
        if source == "json":
            for key in (
                "paths",
                "criteria",
                "priority",
                "workflow",
                "decisions",
                "acceptance",
                "require_customer",
            ):
                if key in row:
                    data[key] = row[key]
            if "id" not in row and "external_id" not in row:
                external = "content-" + project.digest(project.encode(data))
        data["external_id"] = _identifier(external)
        yield data


def fetch(data):
    """Explicit CLI-only GET of a single page. Never accept a URL, headers or a credential in data."""
    import base64
    import json
    import os
    import re
    from http.client import HTTPException
    from urllib.parse import urlencode
    from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    def field(value, pattern):
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise ValueError("外部来源标识不合法，请核对仓库、项目或数据表。")
        return value

    def setting(name):
        value = os.environ.get("REPO_AGENCY_" + name, "")
        if not value or not value.isascii() or not value.isprintable() or len(value) > 4096:
            raise ValueError(f"请设置有效的 REPO_AGENCY_{name}。")
        return value

    source = data.get("source")
    allowed = {"github": {"repository"}, "jira": {"project"}, "feishu": {"app", "table"}}
    if (
        not isinstance(source, str)
        or source not in allowed
        or set(data) - allowed[source] - {"source", "revision"}
    ):
        raise ValueError("fetch 只接受来源和项目标识，不能传 URL、凭据或其他字段。")
    headers = {"Accept": "application/json", "User-Agent": "Repo-Agency"}
    if source == "github":
        slug = field(data.get("repository"), r"[A-Za-z0-9-]{1,100}/(?!\.{1,2}$)[A-Za-z0-9_.-]{1,100}")
        url = f"https://api.github.com/repos/{slug}/issues?state=open&per_page=50"
        if os.environ.get("REPO_AGENCY_GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + setting("GITHUB_TOKEN")
    elif source == "jira":
        site = field(setting("JIRA_SITE"), r"[a-z0-9][a-z0-9-]{0,62}")
        key = field(data.get("project"), r"[A-Z][A-Z0-9_]{0,49}")
        params = urlencode(
            {
                "jql": f"project = {key} AND statusCategory != Done",
                "fields": "summary",
                "maxResults": 50,
            }
        )
        url = f"https://{site}.atlassian.net/rest/api/3/search/jql?{params}"
        basic = setting("JIRA_EMAIL") + ":" + setting("JIRA_TOKEN")
        headers["Authorization"] = "Basic " + base64.b64encode(basic.encode()).decode()
    else:
        app = field(data.get("app"), r"[a-zA-Z0-9]{1,128}")
        table = field(data.get("table"), r"[a-zA-Z0-9]{1,128}")
        url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{app}/tables/{table}/records?page_size=50"
        headers["Authorization"] = "Bearer " + setting("FEISHU_TOKEN")

    client = build_opener(ProxyHandler({}), NoRedirect())
    try:
        with client.open(Request(url, headers=headers, method="GET"), timeout=15) as response:
            raw = response.read(2_000_001)
            if response.status != 200 or len(raw) > 2_000_000:
                raise ValueError
        result = json.loads(raw)
        if source == "feishu" and (not isinstance(result, dict) or result.get("code") != 0):
            raise ValueError
    except (OSError, ValueError, HTTPException, RecursionError):
        raise ValueError("读取需求失败，请检查网络、只读权限、配额及响应大小。") from None
    return result
