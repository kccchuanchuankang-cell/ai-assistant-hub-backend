"""Output structure for Grooming report (for parsing / Markdown generation)."""
from typing import Optional

from pydantic import BaseModel, Field


class GroomingReport(BaseModel):
    """Structured grooming report; can be built from Crew raw output."""

    title: str = Field(default="Backlog Grooming Report", description="Report title.")
    summary: Optional[str] = Field(default=None, description="Executive summary.")
    stories: list[dict] = Field(
        default_factory=list,
        description="List of refined stories with AC, priority, estimate, risks, user_feedback.",
    )
    raw_markdown: Optional[str] = Field(
        default=None,
        description="Full markdown from Crew output (when not parsed into stories).",
    )
