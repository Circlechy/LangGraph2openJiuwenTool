"""
工作流构建
"""

from openjiuwen.core.workflow import Workflow, Start, End

from .components.assess_comp import AssessComp
from .components.immediate_comp import ImmediateComp
from .components.guide_comp import GuideComp
from .components.aftercare_comp import AftercareComp
from .components.format_comp import FormatComp


def build_firstaid_workflow() -> Workflow:
    """构建 FirstAid 工作流"""

    workflow = Workflow()

    # 设置起点
    workflow.set_start_comp("start", Start(), inputs_schema={
        "aftercare_advice": "${aftercare_advice}",
        "assessment": "${assessment}",
        "detailed_guide": "${detailed_guide}",
        "final_output": "${final_output}",
        "immediate_actions": "${immediate_actions}",
        "user_input": "${user_input}",
    })

    # 添加组件
    workflow.add_workflow_comp(
        "assess",
        AssessComp(),
        inputs_schema={"user_input": "${start.user_input}", "messages": "${start.messages}"}
    )

    workflow.add_workflow_comp(
        "immediate",
        ImmediateComp(),
        inputs_schema={"messages": "${start.messages}", "user_input": "${start.user_input}", "assessment": "${assess.assessment}"}
    )

    workflow.add_workflow_comp(
        "guide",
        GuideComp(),
        inputs_schema={"immediate_actions": "${immediate.immediate_actions}", "assessment": "${assess.assessment}", "messages": "${start.messages}"}
    )

    workflow.add_workflow_comp(
        "aftercare",
        AftercareComp(),
        inputs_schema={"immediate_actions": "${immediate.immediate_actions}", "detailed_guide": "${guide.detailed_guide}", "assessment": "${assess.assessment}", "messages": "${start.messages}"}
    )

    workflow.add_workflow_comp(
        "format",
        FormatComp(),
        inputs_schema={"messages": "${start.messages}", "user_input": "${start.user_input}", "immediate_actions": "${immediate.immediate_actions}", "detailed_guide": "${guide.detailed_guide}", "assessment": "${assess.assessment}", "aftercare_advice": "${aftercare.aftercare_advice}"}
    )

    # 设置终点
    workflow.set_end_comp("end", End(), inputs_schema={"assessment": "${assess.assessment}", "response": "${assess.response}", "immediate_actions": "${immediate.immediate_actions}", "detailed_guide": "${guide.detailed_guide}", "aftercare_advice": "${aftercare.aftercare_advice}", "final_output": "${format.final_output}"})

    # 添加连接
    workflow.add_connection("start", "assess")
    workflow.add_connection("assess", "immediate")
    workflow.add_connection("immediate", "guide")
    workflow.add_connection("guide", "aftercare")
    workflow.add_connection("aftercare", "format")
    workflow.add_connection("format", "end")

    return workflow