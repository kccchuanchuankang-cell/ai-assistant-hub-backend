"""Tool: read local PRD file and return summary or excerpt (token-safe)."""
from pathlib import Path
from typing import Type

from pydantic import BaseModel, Field

from crewai.tools import BaseTool


class ReadPRDToolInput(BaseModel):
    """读 PRD 工具的入参。"""

    file_path: str = Field(description="PRD 文件路径（Markdown、TXT 等）。")
    max_chars: int = Field(default=4000, description="最多返回字符数，用于控制 token。")


class ReadPRDTool(BaseTool):
    """读取本地 PRD 文件并返回内容或摘要。"""

    name: str = "read_prd"
    description: str = (
        "从本地路径读取产品需求文档（PRD）。需要产品背景、目标或范围时使用。"
        "入参：file_path（必填），可选 max_chars 限制长度。"
    )
    args_schema: Type[BaseModel] = ReadPRDToolInput

    def _run(self, file_path: str, max_chars: int = 4000) -> str:
        path = Path(file_path)
        if not path.exists():
            return f"[未找到 PRD 文件: {file_path}]"
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
            if len(text) <= max_chars:
                return text
            return text[:max_chars] + "\n\n... [已截断]"
        except Exception as e:
            return f"[读取 PRD 出错: {e}]"
