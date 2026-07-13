from pathlib import Path


def test_docker_configuration_has_safe_boundaries():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    ignore = Path(".dockerignore").read_text(encoding="utf-8")
    api = Path("Dockerfile.api").read_text(encoding="utf-8")
    frontend = Path("Dockerfile.streamlit").read_text(encoding="utf-8")
    assert "8000:8000" in compose and "8501:8501" in compose
    assert "./database:/app/database" in compose and "./data:/app/data" in compose and "./outputs:/app/outputs" in compose
    assert "BACKEND_URL: http://api:8000" in compose and "healthcheck:" in compose
    assert ".env" in ignore and "database/*.db" in ignore and "outputs/*" in ignore
    assert "COPY .env" not in api + frontend
    assert not any(token in compose.lower() for token in ("redis", "celery", "kafka", "kubernetes"))
