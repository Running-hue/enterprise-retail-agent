import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.llm import get_llm


if __name__ == "__main__":
    response = get_llm(temperature=0).invoke("只回复 OK")
    print(response.content)
    if "OK" not in str(response.content).upper():
        raise RuntimeError("Unexpected Qwen response")
