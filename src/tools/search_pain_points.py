"""Tool: search customer pain points / feedback (local directory or placeholder)."""
from pathlib import Path
from typing import Type

from pydantic import BaseModel, Field

from crewai.tools import BaseTool


class SearchPainPointsToolInput(BaseModel):
    """搜客户痛点工具的入参。"""

    query: str = Field(description="客户痛点或反馈的主题/关键词（如登录、性能）。")
    directory: str = Field(default="", description="可选：存放反馈/痛点文档的目录路径。")


class SearchPainPointsTool(BaseTool):
    """按主题搜索客户痛点或反馈（本地目录），返回匹配片段。"""

    name: str = "search_pain_points"
    description: str = (
        "按主题搜索客户痛点、反馈或支持摘要。需要用户视角、投诉或需求建议时使用。"
        "入参：query（主题/关键词），可选 directory（目录路径）。"
    )
    args_schema: Type[BaseModel] = SearchPainPointsToolInput

    def _run(self, query: str, directory: str = "") -> str:
        root = Path(directory) if directory else Path(".")
        if not root.exists() or not root.is_dir():
            return f"[痛点/反馈目录未找到或未配置。查询: {query}。请设置 GROOMING_PAIN_POINTS_DIR 或传入 directory。]"
        query_lower = query.lower()
        results: list[str] = []
        for f in root.rglob("*"):
            if f.is_file() and f.suffix in (".md", ".txt", ".csv"):
                try:
                    text = f.read_text(encoding="utf-8", errors="replace")
                    if query_lower in text.lower():
                        excerpt = text[:800] + "..." if len(text) > 800 else text
                        results.append(f"--- {f.name}\n{excerpt}")
                except Exception:
                    continue
        if not results:
            return f"[未找到匹配的痛点/反馈文档: {query}。可在 {root} 下添加反馈文档。]"
        return "\n\n".join(results[:3])
