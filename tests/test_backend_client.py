import httpx
import pytest

from app.client.backend_client import BackendClient, BackendResponseError, BackendTimeout, BackendUnavailable


def test_backend_client_handles_normal_metadata_analyze_and_download():
    def handler(request):
        if request.url.path.endswith("metadata"):
            return httpx.Response(200, json={"database_ready": True})
        if request.url.path.endswith("analyze"):
            return httpx.Response(200, json={"status": "success"})
        return httpx.Response(200, content=b"file")
    client = BackendClient(transport=httpx.MockTransport(handler))
    assert client.get_metadata()["database_ready"] is True
    assert client.analyze("question")["status"] == "success"
    assert client.download("/api/v1/charts/chart.png") == b"file"


def test_backend_client_handles_connection_failure():
    def handler(request):
        raise httpx.ConnectError("down", request=request)
    with pytest.raises(BackendUnavailable, match="后端服务未启动"):
        BackendClient(transport=httpx.MockTransport(handler)).get_metadata()


def test_backend_client_handles_timeout():
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)
    with pytest.raises(BackendTimeout, match="超时"):
        BackendClient(transport=httpx.MockTransport(handler)).analyze("question")


def test_backend_client_handles_non_200_and_invalid_download_url():
    client = BackendClient(transport=httpx.MockTransport(lambda _request: httpx.Response(503, json={"errors": ["数据库不可用"]})))
    with pytest.raises(BackendResponseError, match="数据库不可用"):
        client.get_metadata()
    with pytest.raises(BackendResponseError, match="非法下载地址"):
        client.download("file:///etc/passwd")
