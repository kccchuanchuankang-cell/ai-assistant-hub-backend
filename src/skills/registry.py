"""Skill registry shared by manager routing, workflow metadata, and marketplace UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

JsonDict = dict[str, Any]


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
    supports_rounds: bool = False
    default_rounds: int | None = None
    max_rounds: int | None = None
    workflow_type: str | None = None
    supports_materialize: bool = False
    supports_create_tasks: bool = False
    post_processes: tuple[str, ...] = ()
    input_schema: JsonDict = field(default_factory=dict)
    output_schema: JsonDict = field(default_factory=dict)

    def to_dict(self) -> JsonDict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "usage": self.usage,
            "category": self.category,
            "icon": self.icon,
            "kind": self.kind,
            "scope": self.scope,
            "tags": list(self.tags),
            "supportsRounds": self.supports_rounds,
            "defaultRounds": self.default_rounds,
            "maxRounds": self.max_rounds,
            "workflowType": self.workflow_type,
            "supportsMaterialize": self.supports_materialize,
            "supportsCreateTasks": self.supports_create_tasks,
            "postProcesses": list(self.post_processes),
            "inputSchema": self.input_schema,
            "outputSchema": self.output_schema,
        }


def _workflow_output_schema(title: str) -> JsonDict:
    return {
        "type": "object",
        "title": title,
        "properties": {
            "summary": {"type": "string", "description": "本次协作的简要总结"},
            "decisions": {
                "type": "array",
                "items": {"type": "string"},
                "description": "关键结论或决策列表",
            },
            "todos": {
                "type": "array",
                "items": {"type": "string"},
                "description": "后续待办事项",
            },
            "finalMessageId": {"type": "string", "description": "最终总结消息 ID"},
            "finalMessageText": {"type": "string", "description": "最终总结完整内容"},
        },
        "required": ["summary", "decisions", "todos"],
    }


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
        workflow_type="utility",
        input_schema={
            "type": "object",
            "title": "帮助技能输入",
            "properties": {},
        },
        output_schema={
            "type": "object",
            "title": "帮助技能输出",
            "properties": {
                "text": {"type": "string", "description": "帮助文案"},
            },
            "required": ["text"],
        },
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
        supports_rounds=False,
        workflow_type="manager_orchestrated",
        supports_materialize=True,
        supports_create_tasks=True,
        post_processes=("artifact", "markdown", "task_candidates"),
        input_schema={
            "type": "object",
            "title": "群成员协作输入",
            "properties": {
                "topic": {"type": "string", "description": "用户发起的协作主题"},
                "chatId": {"type": "string", "description": "当前群聊 ID"},
            },
            "required": ["topic", "chatId"],
        },
        output_schema=_workflow_output_schema("群成员协作输出"),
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
        supports_rounds=True,
        default_rounds=2,
        max_rounds=5,
        workflow_type="round_based_manager",
        supports_materialize=True,
        supports_create_tasks=True,
        post_processes=("artifact", "markdown", "task_candidates"),
        input_schema={
            "type": "object",
            "title": "Grooming 输入",
            "properties": {
                "topic": {"type": "string", "description": "待梳理的需求或 backlog"},
                "chatId": {"type": "string", "description": "当前群聊 ID"},
                "numRounds": {"type": "integer", "minimum": 1, "maximum": 5, "description": "讨论轮数"},
                "outputStyle": {"type": "string", "title": "输出风格", "enum": ["balanced", "concise", "detailed"], "description": "控制经理总结的详略程度"},
                "focusArea": {"type": "string", "title": "讨论侧重点", "enum": ["balanced", "risk_first", "user_first"], "description": "控制成员更偏向风险、用户价值或平衡视角"},
                "includeChecklist": {"type": "boolean", "title": "包含检查清单", "description": "在最终结果里强调可执行的检查清单"},
            },
            "required": ["topic", "chatId"],
        },
        output_schema=_workflow_output_schema("Grooming 输出"),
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
        supports_rounds=True,
        default_rounds=2,
        max_rounds=5,
        workflow_type="round_based_manager",
        supports_materialize=True,
        supports_create_tasks=True,
        post_processes=("artifact", "markdown", "task_candidates"),
        input_schema={
            "type": "object",
            "title": "个人 KPI 拆解输入",
            "properties": {
                "topic": {"type": "string", "description": "岗位、周期、目标和背景信息"},
                "chatId": {"type": "string", "description": "当前群聊 ID"},
                "numRounds": {"type": "integer", "minimum": 1, "maximum": 5, "description": "讨论轮数"},
                "targetCount": {"type": "integer", "title": "KPI 数量", "minimum": 3, "maximum": 5, "description": "希望拆出多少个核心 KPI"},
                "emphasis": {"type": "string", "title": "侧重点", "enum": ["balanced", "execution_first", "growth_first"], "description": "更强调执行结果、成长目标，或两者平衡"},
                "includeReviewCadence": {"type": "boolean", "title": "包含复盘节奏", "description": "在最终方案中明确复盘和回顾频率"},
            },
            "required": ["topic", "chatId"],
        },
        output_schema=_workflow_output_schema("个人 KPI 拆解输出"),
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
        supports_rounds=False,
        workflow_type="utility",
        input_schema={
            "type": "object",
            "title": "Echo 输入",
            "properties": {
                "text": {"type": "string", "description": "需要原样返回的文本"},
            },
            "required": ["text"],
        },
        output_schema={
            "type": "object",
            "title": "Echo 输出",
            "properties": {
                "text": {"type": "string", "description": "原样回显文本"},
            },
            "required": ["text"],
        },
    ),
]

_SKILL_MAP: dict[str, Skill] = {skill.id: skill for skill in SKILLS}


def get_skill(skill_id: str) -> Skill | None:
    return _SKILL_MAP.get(skill_id)


def list_skills() -> list[dict[str, Any]]:
    return [skill.to_dict() for skill in SKILLS]


def render_help() -> str:
    lines: list[str] = []
    lines.append("# Skills\n")
    for skill in SKILLS:
        lines.append(f"- **{skill.id}**: {skill.title}。{skill.description}\n")
        lines.append(f"  用法：{skill.usage}\n")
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
