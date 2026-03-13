"""Minimal skill registry for manager routing (future: skill marketplace)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Skill:
    id: str
    title: str
    description: str
    usage: str
    category: str = "通用"
    icon: str = "sparkles"
    kind: str = "agent"
    scope: str = "group"
    tags: tuple[str, ...] = ()


SKILLS: list[Skill] = [
    Skill(
        id="help",
        title="帮助",
        description="列出当前可用技能与用法。",
        usage="@manager /help",
        category="系统",
        icon="circle-help",
        kind="utility",
        scope="global",
        tags=("帮助", "导航"),
    ),
    Skill(
        id="agents",
        title="群成员协作",
        description="Manager 基于群成员分工拆解问题并收集观点，最后汇总输出。",
        usage="@manager /agents <你的需求...> （也可直接 @manager 不写 /agents）",
        category="协作",
        icon="users",
        kind="agent",
        scope="group",
        tags=("协作", "编排", "manager"),
    ),
    Skill(
        id="grooming",
        title="Grooming",
        description="虚拟 Grooming 会议：PO/Tech/QA/用户视角，输出结构化报告。",
        usage="@manager /grooming <Epic/User Stories...>",
        category="产品研发",
        icon="clipboard-list",
        kind="workflow",
        scope="group",
        tags=("需求梳理", "Grooming", "会议"),
    ),
    Skill(
        id="kpi_breakdown",
        title="个人 KPI 拆解",
        description="围绕个人目标、衡量标准、执行节奏与风险，拆解成可落地的 KPI 方案。",
        usage="@manager /kpi_breakdown <岗位/目标/周期/背景...>",
        category="组织管理",
        icon="target",
        kind="workflow",
        scope="group",
        tags=("KPI", "目标拆解", "绩效", "个人成长"),
    ),
    Skill(
        id="echo",
        title="Echo",
        description="回显输入（用于联调）。",
        usage="@manager /echo <text>",
        category="系统",
        icon="terminal",
        kind="utility",
        scope="global",
        tags=("联调", "测试"),
    ),
]


def list_skills() -> list[dict]:
    return [s.__dict__.copy() for s in SKILLS]


def render_help() -> str:
    lines: list[str] = []
    lines.append("# Skills\n")
    for s in SKILLS:
        lines.append(f"- **{s.id}**: {s.title}。{s.description}\n")
        lines.append(f"  用法：{s.usage}\n")
    return "".join(lines).strip()


def parse_command(text: str) -> tuple[str | None, str]:
    """Parse the first '/skill args' token anywhere in the text.

    This is robust to @mentions where the displayed name may contain spaces.
    """
    t = (text or "").strip()
    if not t:
        return None, ""

    tokens = t.split()
    for i, tok in enumerate(tokens):
        if tok.startswith("/") and len(tok) > 1:
            cmd = tok[1:].strip().lower()
            rest = " ".join(tokens[i + 1 :]).strip()
            return (cmd or None), rest

    return None, t
