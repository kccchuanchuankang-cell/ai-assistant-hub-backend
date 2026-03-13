"""Assemble Crew: agents + sequential tasks, kickoff with backlog input."""
from crewai import Crew, Process

from src.agents import create_agents
from src.tasks import create_tasks


def create_grooming_crew(
    output_file: str | None = None,
    llm=None,
    stream: bool = True,
    parallel: bool = False,
    num_rounds: int = 1,
):
    """Build the Grooming crew. num_rounds>1 时为多轮讨论；parallel 仅影响第一轮四任务是否并行。"""
    agents = create_agents(llm=llm)
    agent_list = [
        agents["product_owner"],
        agents["tech_lead"],
        agents["qa"],
        agents["user_advocate"],
    ]
    tasks = create_tasks(
        agents,
        output_file=output_file,
        parallel=parallel,
        num_rounds=num_rounds,
    )
    crew = Crew(
        agents=agent_list,
        tasks=tasks,
        process=Process.sequential,
        verbose=True,
        stream=stream,
        tracing=False,  # 关闭 trace 上传，避免 "view execution traces?" 提示和 404 报错
    )
    return crew
