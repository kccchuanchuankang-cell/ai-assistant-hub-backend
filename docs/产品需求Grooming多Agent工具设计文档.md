# 产品需求 Grooming 多 Agent 工具 — 设计文档

> 按逻辑顺序展开，可直接复制给 AI Agent 用于生成代码、模拟运行或进一步优化。  
> 结构：**总体目标与原则 → 架构设计 → 详细组件分解 → 代码实现骨架 → 输出处理 → 与 Agent 交流机制 → 扩展与优化 → 潜在风险 & 调试 Tips**。

---

## 目录

1. [总体目标与原则](#1-总体目标与原则)
2. [架构设计](#2-架构设计)
3. [详细组件分解](#3-详细组件分解)
4. [代码实现骨架](#4-代码实现骨架)
5. [输出处理（文件/页面）](#5-输出处理文件页面)
6. [与 Agent 交流机制](#6-与-agent-交流机制)
7. [扩展与优化](#7-扩展与优化)
8. [潜在风险 & 调试 Tips](#8-潜在风险--调试-tips)

---

## 1. 总体目标与原则

### 目标

- **构建一个 AI 驱动的「虚拟 Grooming 会议」工具**，能自动化处理产品需求：从模糊输入到可开发输出。
- **核心场景**：输入一个 Epic 或几个 User Stories（如 “As a user, I want to login...”），系统模拟团队讨论，输出结构化报告（**Markdown/HTML 文件或页面**）。
- **适用人群**：产品经理、Scrum 团队，想快速 brainstorm 需求而无需真人会议。
- **输出形式**：**优先 Markdown/HTML 文件**（易分享、可当页面查看），避免纯 JSON。

### 设计原则（为什么这么设计？）

| 原则 | 说明 |
|------|------|
| **务实 & 低成本起步** | 用 CrewAI 作为主框架（上手快、社区活跃），从 MVP（4–5 Agent）开始，避免复杂涌现（如 MiroFish 的几千 Agent 烧 token）。单次运行控制在 **20–30 交互轮**，token 成本约 **10–50 元**。 |
| **贴合敏捷流程** | 参考 Scrum 标准：INVEST Story 细化、Planning Poker 估点、MoSCoW 优先级、edge cases 风险。 |
| **可扩展性** | 模块化设计，便于加角色/工具/UI。 |
| **与 AI Agent 交流考虑** | 每个 Agent `verbose=True`，打印思考日志（观察「对话」）；支持**人类介入**（中途输入反馈）。 |
| **输出导向** | 默认生成 **Markdown/HTML 文件**，直接作为「页面」查看/分享；使用 `markdown=True` 和 `output_file` 参数。 |
| **多模型异构** | 每个 Agent 用最适合的 LLM（如 Claude for PO 的推理，GPT-mini for QA 的挑刺），优化性能/成本。 |
| **局限** | 随机性存在（多跑取共识）；不适合超复杂需求（需人工 review）。 |

---

## 2. 架构设计

采用 **CrewAI** 核心范式：**Agents（角色） + Tasks（任务） + Crew（团队） + Process（流程）**。

| 维度 | 说明 |
|------|------|
| **整体流程** | 输入 Backlog → Agent 协作（细化 / 评估 / 反馈 / 排序）→ 输出报告文件。 |
| **输入** | 文本或 JSON 格式的 Backlog（如 Epic 描述 + User Stories 列表）；可选：本地 PRD 路径、竞品/痛点数据源。 |
| **输出** | **Markdown/HTML 文件**（如 `grooming_report.md` 或 `.html`），包含标题、表格、列表等「页面式」布局。 |
| **交流机制** | 通过日志观察 Agent 思考/delegation；可选 UI 实时交互。 |
| **规模** | 起步 4–6 Agent，避免 token 爆炸。 |

```
[Epic/Story + 可选 PRD/竞品/痛点]
        ↓
  Crew（Agents + Tasks + Process.sequential）
        ↓
  grooming_report.md / .html
```

---

## 3. 详细组件分解

### 3.1 Agent 角色（4–5 个，可扩展）

每个角色用 CrewAI 的 `role` / `goal` / `backstory` 定义；可为不同 Agent 绑定不同 LLM（多模型异构）。

| 角色 | 职责（在协作中的贡献） | 产出物 |
|------|------------------------|--------|
| **Product Owner** | 澄清业务价值、优先级、验收期望、边界条件 | 价值说明、优先级建议（MoSCoW）、AC 初稿 |
| **Tech Lead / Dev** | 技术可行性、拆分建议（INVEST）、依赖与估点（Planning Poker）、实现风险 | 拆分方案、故事点、技术备注 |
| **QA** | 可测性、验收标准、边界与异常场景（edge cases） | 验收条件补充、测试点 |
| **User Advocate** | 用户视角：场景、体验、痛点与反馈 | 用户视角反馈、场景补充 |
| **Facilitator**（可选） | 控场、推进议程、汇总共识、产出最终 Backlog 摘要 | 会议纪要、结构化结论 |

### 3.2 Agent 可用的 Tools

通过 **CrewAI Tools** 挂到相应角色；Tool 返回摘要或片段，控制 token。

| 能力 | 说明 | 典型用途 |
|------|------|----------|
| **读本地 PRD 文件** | 从指定路径读取 PRD（Markdown/Word/TXT），解析为文本 | PO/Tech 对齐产品目标与范围；QA/User Advocate 理解验收边界 |
| **搜竞品文档** | 按关键词搜索竞品文档（本地竞品库 / URL 列表 / 搜索 API） | PO/User Advocate 差异化与优先级；Tech 参考技术方案 |
| **搜潜在客户痛点** | 按主题搜索客户痛点（本地反馈 / 工单 / 论坛 / 知识库） | User Advocate 强化用户视角；PO 校准价值与优先级 |

### 3.3 Task 链（顺序）

1. **PO**：澄清价值与优先级（可选用 PRD/竞品/痛点）
2. **Tech**：拆分与估点（INVEST + 故事点）
3. **QA**：验收标准与风险（AC + edge cases）
4. **User Advocate**：用户视角反馈
5. **汇总**：精炼 Backlog（Facilitator 或 PO），产出最终报告结构

### 3.4 技术栈摘要

- **语言**：Python 3.10+
- **框架**：CrewAI（Agents + Tasks + Crew + Process.sequential）
- **LLM**：OpenAI / Azure OpenAI / Claude 等，支持按 Agent 配置不同模型
- **Tools**：读 PRD、搜竞品、搜痛点（CrewAI Tool 接口）
- **当前不做**：写回 Jira/评论；输出仅本地文件（Markdown/HTML）

---

## 4. 代码实现骨架

便于 AI Agent 生成或补全代码的模块划分与职责说明。

```
auto-grooming/
├── src/
│   ├── __init__.py
│   ├── config.py              # LLM/路径/轮次上限等配置
│   ├── models/
│   │   ├── __init__.py
│   │   ├── input.py           # 输入：Epic/Stories/PRD路径等（Pydantic 或 dataclass）
│   │   └── output.py          # 输出：报告结构（标题/表格/列表），便于写 Markdown/HTML
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── read_prd.py        # Tool: 读本地 PRD，返回摘要或片段
│   │   ├── search_competitor.py
│   │   └── search_pain_points.py
│   ├── agents/
│   │   ├── __init__.py
│   │   └── definitions.py     # 定义 PO/Tech/QA/UserAdvocate/Facilitator（role, goal, backstory, tools, llm）
│   ├── tasks/
│   │   ├── __init__.py
│   │   └── definitions.py     # 定义 Task 链（description, expected_output, context 依赖）
│   ├── crew/
│   │   ├── __init__.py
│   │   └── grooming_crew.py    # 组装 Crew(agents, tasks, process=sequential)，kickoff(input)
│   └── output/
│       ├── __init__.py
│       ├── markdown.py        # 将 Crew 结果格式化为 Markdown
│       └── html.py            # 可选：Markdown → HTML，或直接写 HTML
├── main.py                    # CLI：解析输入 → 调 crew.kickoff → 写 output_file（.md/.html）
├── requirements.txt
└── docs/
    └── 产品需求Grooming多Agent工具设计文档.md
```

**关键接口约定**：

- `config`：`max_rounds`、`output_file`、`prd_path`、竞品/痛点数据源路径或 API。
- `input`：至少包含 `epic_or_stories: str | list[dict]`；可选 `prd_path`、`competitor_source`、`pain_points_source`。
- `output`：Crew 原始输出 → 解析为「标题 + 表格 + 列表」结构 → `markdown.py` 写 `.md`；可选 `html.py` 写 `.html`。
- `main`：读输入（文件/ stdin/ 参数）→ 构建 Crew → `crew.kickoff(input)` → 调用 output 模块写文件。

---

## 5. 输出处理（文件/页面）

- **默认格式**：**Markdown**（如 `grooming_report.md`），便于版本管理与分享；可用 `markdown=True` 和 `output_file` 参数指定路径。
- **可选格式**：**HTML**（如 `grooming_report.html`），直接作为页面在浏览器打开；可由 Markdown 转换或直接生成。
- **内容结构**：标题、表格（Story 列表 + AC/优先级/估点/风险）、列表（用户反馈/待办/风险项），避免纯 JSON 堆砌，便于人类阅读。
- **实现要点**：Crew 的 `crew.kickoff()` 返回结果后，用 `output/markdown.py` 或 `output/html.py` 将结构化内容写入 `output_file`；CLI 支持 `--output grooming_report.md` 或 `--format html`。

---

## 6. 与 Agent 交流机制

- **观察「对话」**：每个 Agent 设置 **`verbose=True`**，在控制台/日志中打印思考与 delegation，便于观察虚拟会议过程。
- **人类介入**：支持**中途输入反馈**（如「优先考虑移动端」或「这条 Story 暂不拆分」），可在实现上通过「检查点 + 人工输入注入下一轮 context」或简单 CLI 提示实现；MVP 可先不做，预留接口。
- **与 AI Agent 协作**：本设计文档自包含、步骤清晰，可直接复制给另一个 AI Agent，用于生成代码、模拟运行或优化（如补全 `definitions.py`、实现 Tools、调整 prompt）。

---

## 7. 扩展与优化

- **少量并行**：对「多条 Story 的 AC 起草」等可独立子任务，可设计为多 Agent 各处理一条再汇总，或同一 Agent 批量输出后由汇总 Task 合并，以控 token 与延迟。
- **可配置角色与轮次**：通过 `config` 或 YAML 配置 Agent 数量、Task 链、最大轮次、估点尺度（Fibonacci/T-shirt）、优先级模型（MoSCoW）。
- **从 Jira 只读拉取**：输入来源扩展为 Jira/DevOps/Linear 的只读 API，拉取 Epic 或 Story 列表作为 Backlog 输入；仍不写回。
- **写回 Jira/评论**（后续可选）：在人工确认后，将报告中的建议写回 Jira 评论或字段；需审计「谁在何时改了什么」。
- **SSO / 审计 / 多项目**：企业版扩展；讨论记录落库（SQLite/PostgreSQL）、运维监控与 token 预算告警。

---

## 8. 潜在风险 & 调试 Tips

### 潜在风险与缓解

| 风险 | 缓解 |
|------|------|
| 估点/优先级与团队不一致 | 用历史数据微调或 few-shot；结果仅作「建议」并收集反馈迭代。 |
| 企业数据出境/合规 | LLM 走 Azure OpenAI 或本地部署；策略上禁止敏感字段写回。 |
| 成本与延迟 | 单次 20–30 轮、token 预算 10–50 元；只对「待 Grooming」条目调用 LLM；结果缓存、批量异步。 |
| 过度自动化引发抵触 | 明确「辅助决策」定位，关键步骤保留人工审批与回滚。 |
| 讨论发散 / token 失控 | 固定轮次与 token 上限；角色 prompt 约束「简短、结构化」；不追求涌现。 |
| 随机性导致结果不稳定 | 多跑几次取共识；或固定 seed、temperature；复杂需求需人工 review。 |

### 调试 Tips

- **观察中间结果**：依赖 `verbose=True` 和日志，确认每个 Task 的输入/输出是否符合预期（如 PO 是否真的引用了 PRD）。
- **单 Agent 调试**：先单独跑某一个 Agent + 一个 Task，验证 role/goal/backstory 和 Tool 调用是否正常。
- **缩短链路复现**：用 1 条极简 Story（如 “As a user I want to login”）做端到端，确认从输入到 Markdown/HTML 的完整路径。
- **Token 与轮次**：在 `config` 中设 `max_rounds` 或 `max_tokens_per_task`，超限则截断并标记「需人工深入讨论」。
- **多模型异构**：若某角色效果差，可单独为其更换 LLM（如 PO 用 Claude、QA 用 GPT-mini），在 `agents/definitions.py` 中为 Agent 指定不同 `llm` 实例。

---

## 下一步（给 AI Agent 的指令示例）

可直接将以下指令与本文档一起交给 AI Agent：

1. 按 **§4 代码实现骨架** 创建目录与占位文件；在 `agents/definitions.py` 与 `tasks/definitions.py` 中实现 4–5 个 Agent 与顺序 Task 链。
2. 实现 **§3.2** 中的三个 Tools：`read_prd`、`search_competitor`、`search_pain_points`（MVP 可先实现 read_prd + 本地目录搜索）。
3. 在 `output/markdown.py` 中实现将 Crew 输出格式化为 **§5** 所述的 Markdown 报告，并支持 `output_file`。
4. 在 `main.py` 中实现 CLI：接受输入（Epic/Stories 文本或文件路径）、调用 Crew、写入 Markdown/HTML；Agent 均设置 `verbose=True`。
5. 可选：支持多模型异构（在 `config` 与 `definitions.py` 中为不同 Agent 指定不同 LLM）。
