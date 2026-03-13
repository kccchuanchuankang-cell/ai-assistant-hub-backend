"""Tool: search competitor docs (local directory or placeholder)."""
from pathlib import Path
from typing import Type

from pydantic import BaseModel, Field

from crewai.tools import BaseTool


class SearchCompetitorToolInput(BaseModel):
    """搜竞品文档工具的入参。"""

    query: str = Field(description="在竞品文档中搜索的关键词（如功能名、产品领域）。")
    directory: str = Field(default="", description="可选：竞品文档所在目录路径。")


class SearchCompetitorTool(BaseTool):
    """按关键词搜索竞品/市场文档（本地目录），返回匹配片段。"""

    name: str = "search_competitor"
    description: str = (
        "按关键词搜索竞品或市场文档。需要对比功能、定位或优先级时使用。"
        "入参：query（关键词），可选 directory（目录路径）。"
    )
    args_schema: Type[BaseModel] = SearchCompetitorToolInput

    def _run(self, query: str, directory: str = "") -> str:
        root = Path(directory) if directory else Path(".")
        if not root.exists() or not root.is_dir():
            return f"[竞品目录未找到或未配置。查询: {query}。请设置 GROOMING_COMPETITOR_DIR 或传入 directory。]"
        query_lower = query.lower()
        results: list[str] = []
        for f in root.rglob("*"):
            if f.is_file() and f.suffix in (".md", ".txt", ".rst"):
                try:
                    text = f.read_text(encoding="utf-8", errors="replace")
                    if query_lower in text.lower():
                        excerpt = text[:800] + "..." if len(text) > 800 else text
                        results.append(f"--- {f.name}\n{excerpt}")
                except Exception:
                    continue
        if not results:
            return f"[未找到匹配的竞品文档: {query}。可在 {root} 下添加文档。]"
        return "\n\n".join(results[:3])  # at most 3 excerpts
