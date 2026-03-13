"""Input model for Grooming: Epic or rough User Stories + optional context."""
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class GroomingInput(BaseModel):
    """Input to the Grooming crew."""

    epic_or_stories: str = Field(
        ...,
        description="One Epic description or multiple rough User Stories (plain text or As a... I want... So that...).",
    )
    platform: Optional[str] = Field(
        default=None,
        description="平台：如 Web、iOS、Android、小程序、API、后台管理等，用于约束验收与实现范围。",
    )
    target_audience: Optional[str] = Field(
        default=None,
        description="需求面向的对象：如 普通用户、企业管理员、商家、内部运营、开发者 等。",
    )
    prd_path: Optional[str] = Field(
        default=None,
        description="Optional path to local PRD file (Markdown/TXT).",
    )
    competitor_source: Optional[str] = Field(
        default=None,
        description="Optional: path to competitor docs dir or placeholder for API.",
    )
    pain_points_source: Optional[str] = Field(
        default=None,
        description="Optional: path to pain-points / feedback docs or placeholder.",
    )

    def to_kickoff_inputs(self) -> dict:
        """Map to CrewAI kickoff inputs (variable names used in task descriptions)."""
        return {
            "backlog_input": self.epic_or_stories,
            "platform": self.platform or "",
            "target_audience": self.target_audience or "",
            "prd_path": self.prd_path or "",
            "competitor_source": self.competitor_source or "",
            "pain_points_source": self.pain_points_source or "",
        }
