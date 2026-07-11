import os
from typing import Any

import httpx


DEFAULT_BACKEND_URL = "http://127.0.0.1:8000"


class BackendClientError(RuntimeError):
    pass


class BackendUnavailable(BackendClientError):
    pass


class BackendTimeout(BackendClientError):
    pass


class BackendResponseError(BackendClientError):
    pass


class BackendClient:
    def __init__(self, base_url: str | None = None, transport: httpx.BaseTransport | None = None) -> None:
        self.base_url = (base_url or os.getenv("BACKEND_URL", DEFAULT_BACKEND_URL)).rstrip("/")
        self.transport = transport
        self.timeout = httpx.Timeout(180.0, connect=3.0)

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            with httpx.Client(base_url=self.base_url, timeout=self.timeout, transport=self.transport) as client:
                response = client.request(method, path, **kwargs)
                response.raise_for_status()
                return response
        except httpx.ConnectError as exc:
            raise BackendUnavailable("后端服务未启动，请先运行 FastAPI 服务。") from exc
        except httpx.TimeoutException as exc:
            raise BackendTimeout("后端分析请求超时，请稍后重试。") from exc
        except httpx.HTTPStatusError as exc:
            message = "后端返回错误响应。"
            try:
                errors = exc.response.json().get("errors", [])
                if errors:
                    message = str(errors[0])
            except (ValueError, AttributeError):
                pass
            raise BackendResponseError(message) from exc

    def get_metadata(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/metadata").json()

    def analyze(self, query: str, report_required: bool = False) -> dict[str, Any]:
        return self._request("POST", "/api/v1/analyze", json={"query": query, "report_required": report_required}).json()

    def download(self, url: str) -> bytes:
        if not url.startswith("/api/v1/"):
            raise BackendResponseError("后端返回了非法下载地址。")
        return self._request("GET", url).content
