from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class WorkflowExecutionResult:
    final_text: str
    final_message_id: str | None
    final_message_text: str
    artifact: dict[str, Any]
    markdown: str
    task_candidates: list[dict[str, Any]]
    persisted_run: dict[str, Any] | None = None
    post_process_pipeline: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class StreamWorkflowRuntime:
    req: Any
    skill_id: str
    skill_title: str
    args_text: str
    num_rounds: int
    ai_contacts: list[dict[str, Any]]
    manager_id: str | None
    manager_contact: dict[str, Any] | None
    material_context: str
    skill_config: dict[str, Any]
    access_error: str | None
    emit_status: Callable[..., None]
    emit_message: Callable[..., dict[str, Any]]
    emit_manager_message: Callable[..., dict[str, Any]]
    mock_contribution: Callable[[dict[str, Any], str], str]
    run_member_contributions: Callable[..., list[str]]
    run_manager_summary: Callable[[str, str], str]
    render_help: Callable[[], str]
    build_artifact: Callable[[str], dict[str, Any]]
    build_markdown: Callable[[dict[str, Any]], str]
    build_task_candidates: Callable[[dict[str, Any]], list[dict[str, Any]]]
    persist_skill_run: Callable[..., dict[str, Any]]
    resolve_latest_message: Callable[[str], dict[str, Any] | None]
    materialize_run: Callable[[str], dict[str, Any]]
    create_tasks_from_run: Callable[[str], dict[str, Any]]


@dataclass(frozen=True)
class RoundWorkflowDefinition:
    skill_id: str
    start_message_template: str
    completed_message: str
    round_start_template: str
    first_round_context: str
    followup_round_context: str
    member_prompt_template: str
    member_done_template: str
    interim_status_template: str
    interim_prompt_template: str
    round_completed_template: str
    final_status_message: str
    final_prompt_template: str
    fake_round_member_template: str
    fake_interim_summary_template: str
    fake_final_report_template: str

    def start_message(self, num_rounds: int) -> str:
        return self.start_message_template.format(num_rounds=num_rounds)




@dataclass(frozen=True)
class WorkflowDescriptor:
    id: str
    title: str
    description: str
    execution_mode: str
    supports_rounds: bool = False
    supports_streaming: bool = True
    lifecycle_steps: tuple[str, ...] = ()
    supported_skill_kinds: tuple[str, ...] = ()
    config_binding_mode: str = "runtime_skill_config"
    accepts_group_context: bool = False
    supports_manager_delegation: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "executionMode": self.execution_mode,
            "supportsRounds": self.supports_rounds,
            "supportsStreaming": self.supports_streaming,
            "lifecycleSteps": list(self.lifecycle_steps),
            "supportedSkillKinds": list(self.supported_skill_kinds),
            "configBindingMode": self.config_binding_mode,
            "acceptsGroupContext": self.accepts_group_context,
            "supportsManagerDelegation": self.supports_manager_delegation,
        }

@dataclass(frozen=True)
class WorkflowHandler:
    workflow_id: str
    start_message: Callable[[StreamWorkflowRuntime], str | None]
    completed_message: Callable[[StreamWorkflowRuntime], str | None]
    prepare_input: Callable[[StreamWorkflowRuntime], dict[str, Any]] | None
    run: Callable[[StreamWorkflowRuntime], WorkflowExecutionResult]
    post_process_pipeline: tuple[str, ...] = ()


ROUND_WORKFLOWS: dict[str, RoundWorkflowDefinition] = {
    "grooming": RoundWorkflowDefinition(
        skill_id="grooming",
        start_message_template="Grooming 流程已启动，计划进行 {num_rounds} 轮协作讨论…",
        completed_message="Grooming 已结束，已生成最终汇总。",
        round_start_template="Grooming 第 {round_index} 轮开始，正在收集成员观点…",
        first_round_context="请先给出你的第一轮判断，尽量暴露风险、分歧和待确认项。",
        followup_round_context="请重点补充上一轮仍未达成一致或仍不清晰的部分。",
        member_prompt_template=(
            "你将参加一次需求 Grooming 的第 {round_index} 轮讨论，请从你的角色视角输出要点。\n\n"
            "请包含：用户故事建议、验收标准、边界/非目标、风险与依赖、预估/拆分建议。\n"
            "如果这不是第一轮，请重点回应上一轮遗留的分歧、风险和待确认项。\n\n"
            "需求输入：\n{topic}\n\n{material_context}{round_context}\n"
        ),
        member_done_template="Grooming 第 {round_index} 轮成员发言完成。",
        interim_status_template="Manager 正在总结第 {round_index} 轮并生成下一轮焦点…",
        interim_prompt_template=(
            "你是本次 Grooming 的 Manager。当前已完成第 {round_index} 轮讨论，请做一份轮次小结。\n\n"
            "输出要求：\n"
            "- 使用结构化 Markdown\n"
            "- 包含：当前共识、主要分歧、待确认项、下一轮需要重点追问的问题\n"
            "- 不要输出最终正式报告，只做中间收敛\n\n"
            "需求输入：\n{topic}\n\n{material_context}{contribution_context}\n"
        ),
        round_completed_template="Grooming 第 {round_index} 轮结束，已进入下一轮准备。",
        final_status_message="Manager 正在汇总 Grooming 最终结果…",
        final_prompt_template=(
            "你是本次 Grooming 的 Manager。群成员已完成多轮讨论，请综合输出最终正式报告。\n\n"
            "要求：\n"
            "- 必须结构化 Markdown\n"
            "- 必须包含：标题与摘要、精炼总览表、逐条故事详情（价值/优先级/估点/AC/边界/风险/用户反馈）、待澄清项与风险汇总、建议下一步\n"
            "- 不要机械重复各轮原话，要收敛成正式结论\n\n"
            "需求输入：\n{topic}\n\n{material_context}{rounds_context}{contribution_context}\n"
        ),
        fake_round_member_template="第 {round_index} 轮：{topic}",
        fake_interim_summary_template="## 第 {round_index} 轮经理小结（FAKE）\n\n- 当前已收集到成员观点\n- 下一轮将重点追问范围、风险与验收标准",
        fake_final_report_template=(
            "# Grooming Report (FAKE)\n\n"
            "## Backlog\n{topic}\n\n"
            "## Output\n"
            "- Stories: (mock)\n"
            "- Acceptance Criteria: (mock)\n"
            "- Risks: (mock)\n"
            "- Estimates: (mock)\n"
        ),
    ),
    "kpi_breakdown": RoundWorkflowDefinition(
        skill_id="kpi_breakdown",
        start_message_template="KPI 拆解流程已启动，计划进行 {num_rounds} 轮协作讨论…",
        completed_message="个人 KPI 拆解已结束，经理总结已生成。",
        round_start_template="KPI 拆解第 {round_index} 轮开始，正在收集成员观点…",
        first_round_context="请先给出你的第一轮判断，尽量暴露口径争议、资源风险和执行盲区。",
        followup_round_context="请重点补充上一轮仍不清晰、难衡量或存在争议的 KPI 设计点。",
        member_prompt_template=(
            "你将参加一次个人 KPI 拆解会议的第 {round_index} 轮讨论，请从你的角色视角给出建议。\n\n"
            "请覆盖：目标定义、衡量指标、里程碑节奏、风险与依赖、支持动作。\n"
            "如果这不是第一轮，请重点回应上一轮遗留的分歧、指标口径问题和执行风险。\n\n"
            "待拆解输入：\n{topic}\n\n{material_context}{round_context}\n"
        ),
        member_done_template="KPI 拆解第 {round_index} 轮成员发言完成。",
        interim_status_template="Manager 正在总结第 {round_index} 轮 KPI 讨论并生成下一轮焦点…",
        interim_prompt_template=(
            "你是本次个人 KPI 拆解会议的 Manager。当前已完成第 {round_index} 轮讨论，请做一份轮次小结。\n\n"
            "输出要求：\n"
            "- 使用结构化 Markdown\n"
            "- 包含：当前共识、口径争议、资源与执行风险、下一轮需要重点追问的问题\n"
            "- 不要输出最终正式方案，只做中间收敛\n\n"
            "待拆解输入：\n{topic}\n\n{material_context}{contribution_context}\n"
        ),
        round_completed_template="KPI 拆解第 {round_index} 轮结束，已进入下一轮准备。",
        final_status_message="Manager 正在汇总 KPI 拆解最终结果…",
        final_prompt_template=(
            "你是本次个人 KPI 拆解会议的 Manager。群成员已完成多轮讨论，请输出最终正式方案。\n\n"
            "要求：\n"
            "- 必须使用结构化 Markdown\n"
            "- 必须包含：目标背景、3-5 个 KPI、每个 KPI 的衡量口径/目标值/周期、阶段里程碑、风险、支持需求、复盘节奏\n"
            "- 不要机械重复各轮原话，要收敛成可直接用于对齐的正式方案\n\n"
            "待拆解输入：\n{topic}\n\n{material_context}{rounds_context}{contribution_context}\n"
        ),
        fake_round_member_template="第 {round_index} 轮：{topic}",
        fake_interim_summary_template="## 第 {round_index} 轮 KPI 经理小结（FAKE）\n\n- 当前已收集到成员观点\n- 下一轮将重点追问指标口径、目标值合理性和支持动作",
        fake_final_report_template=(
            "# 个人 KPI 拆解（FAKE）\n\n"
            "## 输入\n{topic}\n\n"
            "## 输出\n"
            "- 核心目标: (mock)\n"
            "- KPI 指标: (mock)\n"
            "- 里程碑: (mock)\n"
            "- 风险与保障: (mock)\n"
        ),
    ),
}

POST_PROCESS_TITLES = {
    "materialize": "沉淀为群文档",
    "create_tasks": "生成任务",
}


def _skill_config_context(runtime: StreamWorkflowRuntime) -> str:
    config = runtime.skill_config or {}
    if not config:
        return ""
    lines: list[str] = []
    for key, value in config.items():
        if key == "defaultRounds" or value in (None, "", False):
            continue
        pretty = "是" if isinstance(value, bool) and value else str(value)
        lines.append(f"- {key}: {pretty}")
    if not lines:
        return ""
    return "\n\n【群聊默认技能参数】\n" + "\n".join(lines) + "\n"


def _build_round_context(round_summaries: list[str], num_rounds: int, definition: RoundWorkflowDefinition) -> str:
    if round_summaries:
        return "\n\n【上一轮经理总结】\n" + round_summaries[-1] + "\n\n【本轮任务】\n" + definition.followup_round_context
    if num_rounds > 1:
        return "\n\n【本轮任务】\n" + definition.first_round_context
    return ""


def _finalize_workflow_result(runtime: StreamWorkflowRuntime, *, final_text: str, final_message_id: str | None = None, final_message_text: str | None = None, num_rounds: int | None = None, persist_run: bool = True) -> WorkflowExecutionResult:
    resolved_message_id = final_message_id
    resolved_message_text = final_message_text or final_text
    if runtime.manager_id:
        latest_message = runtime.resolve_latest_message(runtime.manager_id)
        if latest_message:
            resolved_message_id = latest_message.get("id") or resolved_message_id
            resolved_message_text = latest_message.get("text") or resolved_message_text
    artifact = runtime.build_artifact(resolved_message_text)
    task_candidates = runtime.build_task_candidates(artifact)
    if task_candidates:
        artifact = {**artifact, "taskCandidates": task_candidates}
    draft_record = {
        "skillId": runtime.skill_id,
        "skillTitle": runtime.skill_title,
        "status": "completed",
        "completedAt": "",
        "numRounds": num_rounds,
        "finalMessageId": resolved_message_id,
        "finalMessageText": resolved_message_text,
        "artifact": artifact,
    }
    markdown = runtime.build_markdown(draft_record)
    artifact = {**artifact, "markdown": markdown}
    persisted_run = None
    if persist_run:
        persisted_run = runtime.persist_skill_run(status="completed", num_rounds=num_rounds, final_message_id=resolved_message_id, final_message_text=resolved_message_text, artifact=artifact)
    return WorkflowExecutionResult(final_text=final_text, final_message_id=resolved_message_id, final_message_text=resolved_message_text, artifact=artifact, markdown=markdown, task_candidates=task_candidates, persisted_run=persisted_run)


def _build_post_process_preview(step: str, result: WorkflowExecutionResult) -> dict[str, Any]:
    run_id = (result.persisted_run or {}).get("id")
    if step == "materialize":
        return {"id": step, "title": POST_PROCESS_TITLES[step], "available": bool(run_id), "runId": run_id}
    if step == "create_tasks":
        return {"id": step, "title": POST_PROCESS_TITLES[step], "available": bool(run_id and result.task_candidates), "candidateCount": len(result.task_candidates), "runId": run_id}
    return {"id": step, "title": step, "available": False, "runId": run_id}


def run_post_process_pipeline(runtime: StreamWorkflowRuntime, handler: WorkflowHandler, result: WorkflowExecutionResult) -> WorkflowExecutionResult:
    pipeline = [_build_post_process_preview(step, result) for step in handler.post_process_pipeline]
    result.post_process_pipeline = pipeline
    result.artifact = {**result.artifact, "postProcessPipeline": pipeline}
    if result.persisted_run is not None:
        result.persisted_run["postProcessPipeline"] = pipeline
    return result


def execute_workflow(runtime: StreamWorkflowRuntime, handler: WorkflowHandler) -> WorkflowExecutionResult:
    return run_post_process_pipeline(runtime, handler, handler.run(runtime))


def run_utility_workflow(runtime: StreamWorkflowRuntime, text: str, *, persist_run: bool = False) -> WorkflowExecutionResult:
    final_message = runtime.emit_manager_message(text, status="sent")
    return _finalize_workflow_result(runtime, final_text=text, final_message_id=final_message.get("id"), final_message_text=final_message.get("text") or text, persist_run=persist_run)


def run_round_workflow(runtime: StreamWorkflowRuntime, definition: RoundWorkflowDefinition, topic: str) -> WorkflowExecutionResult:
    round_summaries: list[str] = []
    all_contribution_blocks: list[str] = []
    for round_index in range(1, runtime.num_rounds + 1):
        runtime.emit_status("workflow_round_start", definition.round_start_template.format(round_index=round_index), contact_id=runtime.manager_id)
        round_context = _build_round_context(round_summaries, runtime.num_rounds, definition)
        round_blocks = runtime.run_member_contributions(build_prompt=lambda _contact, ri=round_index, ctx=round_context: definition.member_prompt_template.format(round_index=ri, topic=topic, material_context=runtime.material_context + _skill_config_context(runtime), round_context=ctx), start_phase=f"member_round_{round_index}_start", skill_id=definition.skill_id)
        all_contribution_blocks.extend(round_blocks)
        runtime.emit_status("workflow_round_member_done", definition.member_done_template.format(round_index=round_index), contact_id=runtime.manager_id)
        if runtime.manager_contact and round_index < runtime.num_rounds:
            runtime.emit_status(f"manager_round_{round_index}_summary_start", definition.interim_status_template.format(round_index=round_index), contact_id=runtime.manager_id)
            contribution_context = ""
            if round_blocks:
                contribution_context = "\n\n【本轮成员观点摘要】\n" + "\n\n".join(round_blocks[:4])
            interim_summary = runtime.run_manager_summary(definition.interim_prompt_template.format(round_index=round_index, topic=topic, material_context=runtime.material_context + _skill_config_context(runtime), contribution_context=contribution_context), definition.skill_id)
            round_summaries.append(interim_summary)
            runtime.emit_status(f"workflow_round_{round_index}_completed", definition.round_completed_template.format(round_index=round_index), contact_id=runtime.manager_id)
    if runtime.manager_contact:
        runtime.emit_status("manager_summary_start", definition.final_status_message, contact_id=runtime.manager_id)
        rounds_context = ""
        if round_summaries:
            rounds_context = "\n\n【各轮经理小结】\n" + "\n\n".join(f"### 第 {idx} 轮小结\n{text}" for idx, text in enumerate(round_summaries, start=1))
        contribution_context = ""
        if all_contribution_blocks:
            contribution_context = "\n\n【成员观点摘要】\n" + "\n\n".join(all_contribution_blocks[: min(len(all_contribution_blocks), 8)])
        final_text = runtime.run_manager_summary(definition.final_prompt_template.format(topic=topic, material_context=runtime.material_context + _skill_config_context(runtime), rounds_context=rounds_context, contribution_context=contribution_context), definition.skill_id)
        return _finalize_workflow_result(runtime, final_text=final_text, num_rounds=runtime.num_rounds)
    return _finalize_workflow_result(runtime, final_text="Manager 缺失，无法汇总。", num_rounds=runtime.num_rounds)


def run_fake_round_workflow(runtime: StreamWorkflowRuntime, definition: RoundWorkflowDefinition, topic: str) -> WorkflowExecutionResult:
    others = [c for c in runtime.ai_contacts if c.get("id") != runtime.manager_id]
    for round_index in range(1, runtime.num_rounds + 1):
        runtime.emit_status("workflow_round_start", f"{definition.round_start_template.format(round_index=round_index).replace('，正在收集成员观点…', '')}（FAKE）…", contact_id=runtime.manager_id)
        for contact in others:
            runtime.emit_status("member_message", f"{contact.get('name') or contact.get('id')} 正在进行第 {round_index} 轮发言…", contact_id=contact.get("id"))
            runtime.emit_message(contact["id"], runtime.mock_contribution(contact, definition.fake_round_member_template.format(round_index=round_index, topic=topic)))
        if runtime.manager_contact and round_index < runtime.num_rounds:
            runtime.emit_message(runtime.manager_id or "manager", definition.fake_interim_summary_template.format(round_index=round_index))
    return _finalize_workflow_result(runtime, final_text=definition.fake_final_report_template.format(topic=topic), num_rounds=runtime.num_rounds)


def run_agents_workflow(runtime: StreamWorkflowRuntime, topic: str) -> WorkflowExecutionResult:
    if os.getenv("AUTO_GROOMING_FAKE") == "1":
        others = [c for c in runtime.ai_contacts if c.get("id") != runtime.manager_id]
        for contact in others:
            runtime.emit_status("member_message", f"{contact.get('name') or contact.get('id')} 正在发言…", contact_id=contact.get("id"))
            runtime.emit_message(contact["id"], runtime.mock_contribution(contact, topic))
        plan_lines = ["1. Manager 拆解需求并分派给成员"]
        for index, contact in enumerate(others, start=2):
            plan_lines.append(f"{index}. @{contact.get('name') or contact.get('id')} 给出自己的分析/方案")
        if others:
            plan_lines.append(f"{len(others) + 2}. Manager 汇总并给出结论")
        final_text = "# 群成员协作（FAKE）\n\n" + "## 计划\n" + "\n".join(plan_lines) + "\n\n## 输入\n" + (topic or "(empty)") + "\n\n## 成员产出\n已在群聊中由各成员分别发言。\n\n## 汇总\n(mock) 这是 Manager 的汇总结论与下一步。\n"
        return _finalize_workflow_result(runtime, final_text=final_text)
    contribution_blocks = runtime.run_member_contributions(build_prompt=lambda _contact: f"请从你的角色视角给出建议：\n{topic}{runtime.material_context}{_skill_config_context(runtime)}", start_phase="member_start", skill_id="agents")
    if runtime.manager_contact:
        runtime.emit_status("manager_summary_start", "Manager 正在汇总成员观点…", contact_id=runtime.manager_id)
        contribution_context = ""
        if contribution_blocks:
            contribution_context = "\n\n【成员观点摘要】\n" + "\n\n".join(contribution_blocks[:4])
        summary_input = "请你作为 Manager 做最终汇总。\n\n用户需求：\n" + f"{topic}\n\n" + f"{runtime.material_context}" + f"{_skill_config_context(runtime)}" + f"{contribution_context}\n\n" + "请综合给出：计划、结论、下一步。要求简洁、结构化，不要重复原文。\n"
        final_text = runtime.run_manager_summary(summary_input, "agents")
        return _finalize_workflow_result(runtime, final_text=final_text)
    return _finalize_workflow_result(runtime, final_text="Manager 缺失，无法汇总。")




WORKFLOW_CATALOG: dict[str, WorkflowDescriptor] = {
    "utility_help": WorkflowDescriptor(
        id="utility_help",
        title="帮助型 Workflow",
        description="用于输出技能说明和导航信息的轻量流程。",
        execution_mode="utility",
        supports_rounds=False,
        lifecycle_steps=("prepare_input", "run"),
        supported_skill_kinds=("utility",),
        config_binding_mode="inline_input",
        accepts_group_context=False,
        supports_manager_delegation=False,
    ),
    "utility_echo": WorkflowDescriptor(
        id="utility_echo",
        title="回显型 Workflow",
        description="用于联调和测试的轻量回显流程。",
        execution_mode="utility",
        supports_rounds=False,
        lifecycle_steps=("prepare_input", "run"),
        supported_skill_kinds=("utility",),
        config_binding_mode="inline_input",
        accepts_group_context=False,
        supports_manager_delegation=False,
    ),
    "group_orchestration": WorkflowDescriptor(
        id="group_orchestration",
        title="群协作编排 Workflow",
        description="Manager 组织群成员分工协作并汇总结果。",
        execution_mode="manager_orchestrated",
        supports_rounds=False,
        lifecycle_steps=("prepare_input", "run", "artifact", "markdown", "task_candidates", "materialize", "create_tasks"),
        supported_skill_kinds=("agent", "workflow"),
        config_binding_mode="chat_skill_config_plus_prompt",
        accepts_group_context=True,
        supports_manager_delegation=True,
    ),
    "roundtable_manager": WorkflowDescriptor(
        id="roundtable_manager",
        title="多轮圆桌 Workflow",
        description="适用于 Grooming、KPI 拆解等多轮协作讨论的标准流程。",
        execution_mode="round_based_manager",
        supports_rounds=True,
        lifecycle_steps=("prepare_input", "workflow_start", "rounds", "manager_summary", "artifact", "markdown", "task_candidates", "materialize", "create_tasks"),
        supported_skill_kinds=("workflow",),
        config_binding_mode="chat_skill_config_plus_rounds",
        accepts_group_context=True,
        supports_manager_delegation=True,
    ),
}

WORKFLOW_HANDLERS: dict[str, WorkflowHandler] = {
    "help": WorkflowHandler(workflow_id="utility_help", start_message=lambda runtime: None, completed_message=lambda runtime: None, prepare_input=None, run=lambda runtime: run_utility_workflow(runtime, runtime.render_help(), persist_run=False)),
    "echo": WorkflowHandler(workflow_id="utility_echo", start_message=lambda runtime: None, completed_message=lambda runtime: None, prepare_input=lambda runtime: {"text": runtime.args_text or "(empty)"}, run=lambda runtime: run_utility_workflow(runtime, runtime.args_text or "(empty)", persist_run=False)),
    "agents": WorkflowHandler(workflow_id="group_orchestration", start_message=lambda runtime: "群协作流程已启动，Manager 正在组织成员分工…", completed_message=lambda runtime: "群协作已结束，已生成最终汇总。", prepare_input=lambda runtime: {"topic": runtime.args_text or runtime.req.text, "skillConfig": runtime.skill_config}, run=lambda runtime: run_agents_workflow(runtime, runtime.args_text or runtime.req.text), post_process_pipeline=("materialize", "create_tasks")),
    "grooming": WorkflowHandler(workflow_id="roundtable_manager", start_message=lambda runtime: ROUND_WORKFLOWS["grooming"].start_message(runtime.num_rounds), completed_message=lambda runtime: ROUND_WORKFLOWS["grooming"].completed_message, prepare_input=lambda runtime: {"topic": runtime.args_text or runtime.req.text, "numRounds": runtime.num_rounds, "skillConfig": runtime.skill_config}, run=lambda runtime: run_fake_round_workflow(runtime, ROUND_WORKFLOWS["grooming"], runtime.args_text or runtime.req.text) if os.getenv("AUTO_GROOMING_FAKE") == "1" else run_round_workflow(runtime, ROUND_WORKFLOWS["grooming"], runtime.args_text or runtime.req.text), post_process_pipeline=("materialize", "create_tasks")),
    "kpi_breakdown": WorkflowHandler(workflow_id="roundtable_manager", start_message=lambda runtime: ROUND_WORKFLOWS["kpi_breakdown"].start_message(runtime.num_rounds), completed_message=lambda runtime: ROUND_WORKFLOWS["kpi_breakdown"].completed_message, prepare_input=lambda runtime: {"topic": runtime.args_text or runtime.req.text, "numRounds": runtime.num_rounds, "skillConfig": runtime.skill_config}, run=lambda runtime: run_fake_round_workflow(runtime, ROUND_WORKFLOWS["kpi_breakdown"], runtime.args_text or runtime.req.text) if os.getenv("AUTO_GROOMING_FAKE") == "1" else run_round_workflow(runtime, ROUND_WORKFLOWS["kpi_breakdown"], runtime.args_text or runtime.req.text), post_process_pipeline=("materialize", "create_tasks")),
}


def get_workflow_handler(skill_id: str) -> WorkflowHandler | None:
    return WORKFLOW_HANDLERS.get(skill_id)

def get_workflow_descriptor(workflow_id: str) -> WorkflowDescriptor | None:
    return WORKFLOW_CATALOG.get(workflow_id)


def list_workflows() -> list[dict[str, Any]]:
    return [workflow.to_dict() for workflow in WORKFLOW_CATALOG.values()]

