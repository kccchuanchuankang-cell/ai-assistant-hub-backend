"""Configuration: LLM, paths, round limits."""
import os
from pathlib import Path

# Default output path
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"
DEFAULT_OUTPUT_FILE = DEFAULT_OUTPUT_DIR / "grooming_report.md"

# Max rounds / token control (approximate; CrewAI uses task count)
MAX_TASKS = 6  # PO -> Tech -> QA -> UserAdvocate -> Summary (+ optional)

# Optional: PRD / competitor / pain-points paths (can be set via env)
PRD_PATH = os.getenv("GROOMING_PRD_PATH", "")
COMPETITOR_DIR = os.getenv("GROOMING_COMPETITOR_DIR", "")
PAIN_POINTS_DIR = os.getenv("GROOMING_PAIN_POINTS_DIR", "")

# LLM: "openai" (default) or "glm" (智谱 GLM，OpenAI 兼容 API)
LLM_PROVIDER = os.getenv("GROOMING_LLM", "openai").lower()
# GLM 模型名，如 glm-4.5-air
GLM_MODEL = os.getenv("GROOMING_GLM_MODEL", "glm-4.5-air")
# GLM OpenAI 兼容 base_url（不含 /chat/completions，由客户端自动拼接）
GLM_BASE_URL = os.getenv("GROOMING_GLM_BASE_URL", "https://open.bigmodel.cn/api/paas/v4")
OPENAI_MODEL = os.getenv("GROOMING_OPENAI_MODEL", "gpt-4o-mini")
