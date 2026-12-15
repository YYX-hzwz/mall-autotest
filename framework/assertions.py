from __future__ import annotations

from typing import Any

import requests


def json_body(resp: requests.Response) -> dict[str, Any]:
    try:
        body = resp.json()
    except ValueError as exc:
        raise AssertionError(
            f"响应不是 JSON: HTTP {resp.status_code}, body={resp.text[:300]!r}"
        ) from exc
    if not isinstance(body, dict):
        raise AssertionError(f"响应 JSON 不是对象: {type(body).__name__}")
    return body


def assert_ok(resp: requests.Response) -> Any:
    body = json_body(resp)
    assert body.get("code") == 200, f"期望成功，实际 HTTP {resp.status_code}: {body}"
    return body.get("data")


def assert_error(resp: requests.Response) -> dict[str, Any]:
    body = json_body(resp)
    assert body.get("code") != 200, f"期望失败，实际成功: {body}"
    return body


def assert_rejected(resp: requests.Response) -> None:
    """未登录 / 无权限：允许 HTTP 401/403，或 HTTP 200 + 业务错误码 401/403。"""
    if resp.status_code in (401, 403):
        return
    body = json_body(resp)
    assert body.get("code") in (401, 403), f"期望 401/403，实际: {body}"

