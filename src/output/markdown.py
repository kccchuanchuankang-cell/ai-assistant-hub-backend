"""Write Crew output to Markdown file. CrewAI can also write via Task(output_file=...); this is a fallback/formatter."""
from pathlib import Path


def write_report_markdown(content: str, output_path: str | Path) -> Path:
    """Write report content to a Markdown file. Creates parent dir if needed."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path
