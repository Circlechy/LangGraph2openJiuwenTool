"""
工作流构建
"""

from openjiuwen.core.workflow import Workflow, Start, End

from .components.generate_comp import GenerateComp
from .components.evaluate_comp import EvaluateComp
from .components.refine_comp import RefineComp
from .components.format_comp import FormatComp


def build_idea_workflow() -> Workflow:
    """构建 Idea 工作流"""

    workflow = Workflow()

    # 设置起点
    workflow.set_start_comp("start", Start(), inputs_schema={
        "evaluation": "${evaluation}",
        "final_output": "${final_output}",
        "raw_ideas": "${raw_ideas}",
        "refined_idea": "${refined_idea}",
        "topic": "${topic}",
    })

    # 添加组件
    workflow.add_workflow_comp(
        "generate",
        GenerateComp(),
        inputs_schema={"messages": "${start.messages}", "topic": "${start.topic}"}
    )

    workflow.add_workflow_comp(
        "evaluate",
        EvaluateComp(),
        inputs_schema={"messages": "${start.messages}", "raw_ideas": "${generate.raw_ideas}"}
    )

    workflow.add_workflow_comp(
        "refine",
        RefineComp(),
        inputs_schema={"evaluation": "${evaluate.evaluation}", "messages": "${start.messages}", "raw_ideas": "${generate.raw_ideas}"}
    )

    workflow.add_workflow_comp(
        "format",
        FormatComp(),
        inputs_schema={"messages": "${start.messages}", "topic": "${start.topic}", "refined_idea": "${refine.refined_idea}"}
    )

    # 设置终点
    workflow.set_end_comp("end", End(), inputs_schema={"response": "${generate.response}", "raw_ideas": "${generate.raw_ideas}", "evaluation": "${evaluate.evaluation}", "refined_idea": "${refine.refined_idea}", "final_output": "${format.final_output}"})

    # 添加连接
    workflow.add_connection("start", "generate")
    workflow.add_connection("generate", "evaluate")
    workflow.add_connection("evaluate", "refine")
    workflow.add_connection("refine", "format")
    workflow.add_connection("format", "end")

    return workflow