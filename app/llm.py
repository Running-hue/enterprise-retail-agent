from langchain_openai import ChatOpenAI

from app.config import load_settings


def get_llm(model_name: str | None = None, temperature: float = 0) -> ChatOpenAI:
    """Create the project's Qwen client without exposing credentials."""
    settings = load_settings()
    if not settings["api_key"]:
        raise RuntimeError("DASHSCOPE_API_KEY is not configured")
    return ChatOpenAI(
        model=model_name or settings["model"],
        api_key=settings["api_key"],
        base_url=settings["base_url"],
        temperature=temperature,
        max_retries=2,
    )
