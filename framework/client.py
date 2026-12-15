from __future__ import annotations

from typing import Any

import requests

from .settings import SETTINGS


class ApiClient:
    """Thin API client for mall-admin and mall-portal."""

    def __init__(self, base_url: str | None = None, token: str | None = None):
        self.base_url = (base_url or SETTINGS.admin_url).rstrip("/")
        self.token = token
        self.session = requests.Session()

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if extra:
            headers.update(extra)
        return headers

    def request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        url = path if path.startswith("http") else self.base_url + path
        headers = self._headers(kwargs.pop("headers", None))
        kwargs.setdefault("timeout", SETTINGS.timeout)
        return self.session.request(method, url, headers=headers, **kwargs)

    def get(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("DELETE", path, **kwargs)

    def _set_token_from_response(self, resp: requests.Response) -> None:
        try:
            body = resp.json()
        except ValueError:
            return
        if body.get("code") == 200 and isinstance(body.get("data"), dict):
            token = body["data"].get("token")
            if token:
                self.token = token

    def login_admin(self, username: str, password: str) -> requests.Response:
        resp = self.post(
            "/admin/login",
            json={"username": username, "password": password},
        )
        self._set_token_from_response(resp)
        return resp

    def login_member(self, username: str, password: str) -> requests.Response:
        resp = self.post(
            "/sso/login",
            data={"username": username, "password": password},
        )
        self._set_token_from_response(resp)
        return resp

