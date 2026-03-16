"""
工作流构建
"""

from openjiuwen.core.workflow import Workflow, Start, End

from .components.extract_comp import ExtractComp
from .components.interpret_comp import InterpretComp
from .components.impact_comp import ImpactComp
from .components.opportunity_comp import OpportunityComp
from .components.format_comp import FormatComp


def build_policy_workflow() -> Workflow:
    """构建 Policy 工作流"""

    workflow = Workflow()

    # 设置起点
    workflow.set_start_comp("start", Start(), inputs_schema={
        "final_output": "${final_output}",
        "impact_analysis": "${impact_analysis}",
        "interpretation": "${interpretation}",
        "key_points": "${key_points}",
        "opportunities": "${opportunities}",
        "user_input": "${user_input}",
    })

    # 添加组件
    workflow.add_workflow_comp(
        "extract",
        ExtractComp(),
        inputs_schema={"messages": "${start.messages}", "user_input": "${start.user_input}"}
    )

    workflow.add_workflow_comp(
        "interpret",
        InterpretComp(),
        inputs_schema={"messages": "${start.messages}", "key_points": "${extract.key_points}", "user_input": "${start.user_input}"}
    )

    workflow.add_workflow_comp(
        "impact",
        ImpactComp(),
        inputs_schema={"messages": "${start.messages}", "key_points": "${extract.key_points}", "interpretation": "${interpret.interpretation}"}
    )

    workflow.add_workflow_comp(
        "opportunity",
        OpportunityComp(),
        inputs_schema={"impact_analysis": "${impact.impact_analysis}", "messages": "${start.messages}", "key_points": "${extract.key_points}"}
    )

    workflow.add_workflow_comp(
        "format",
        FormatComp(),
        inputs_schema={"impact_analysis": "${impact.impact_analysis}", "messages": "${start.messages}", "key_points": "${extract.key_points}", "user_input": "${start.user_input}", "opportunities": "${opportunity.opportunities}", "interpretation": "${interpret.interpretation}"}
    )

    # 设置终点
    workflow.set_end_comp("end", End(), inputs_schema={"key_points": "${extract.key_points}", "response": "${extract.response}", "interpretation": "${interpret.interpretation}", "impact_analysis": "${impact.impact_analysis}", "opportunities": "${opportunity.opportunities}", "final_output": "${format.final_output}"})

    # 添加连接
    workflow.add_connection("start", "extract")
    workflow.add_connection("extract", "interpret")
    workflow.add_connection("interpret", "impact")
    workflow.add_connection("impact", "opportunity")
    workflow.add_connection("opportunity", "format")
    workflow.add_connection("format", "end")

    return workflow