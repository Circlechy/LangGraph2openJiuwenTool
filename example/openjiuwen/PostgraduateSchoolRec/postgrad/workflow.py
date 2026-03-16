"""
工作流构建
"""

from openjiuwen.core.workflow import Workflow, Start, End

from .components.profile_comp import ProfileComp
from .components.match_comp import MatchComp
from .components.compare_comp import CompareComp
from .components.plan_comp import PlanComp
from .components.format_comp import FormatComp


def build_postgrad_workflow() -> Workflow:
    """构建 Postgrad 工作流"""

    workflow = Workflow()

    # 设置起点
    workflow.set_start_comp("start", Start(), inputs_schema={
        "comparison": "${comparison}",
        "final_output": "${final_output}",
        "recommendations": "${recommendations}",
        "student_profile": "${student_profile}",
        "study_plan": "${study_plan}",
        "user_input": "${user_input}",
    })

    # 添加组件
    workflow.add_workflow_comp(
        "profile",
        ProfileComp(),
        inputs_schema={"user_input": "${start.user_input}", "messages": "${start.messages}"}
    )

    workflow.add_workflow_comp(
        "match",
        MatchComp(),
        inputs_schema={"user_input": "${start.user_input}", "student_profile": "${profile.student_profile}", "messages": "${start.messages}"}
    )

    workflow.add_workflow_comp(
        "compare",
        CompareComp(),
        inputs_schema={"student_profile": "${profile.student_profile}", "recommendations": "${match.recommendations}", "messages": "${start.messages}"}
    )

    workflow.add_workflow_comp(
        "plan",
        PlanComp(),
        inputs_schema={"student_profile": "${profile.student_profile}", "comparison": "${compare.comparison}", "messages": "${start.messages}"}
    )

    workflow.add_workflow_comp(
        "format",
        FormatComp(),
        inputs_schema={"user_input": "${start.user_input}", "comparison": "${compare.comparison}", "messages": "${start.messages}", "student_profile": "${profile.student_profile}", "study_plan": "${plan.study_plan}", "recommendations": "${match.recommendations}"}
    )

    # 设置终点
    workflow.set_end_comp("end", End(), inputs_schema={"student_profile": "${profile.student_profile}", "response": "${profile.response}", "recommendations": "${match.recommendations}", "comparison": "${compare.comparison}", "study_plan": "${plan.study_plan}", "final_output": "${format.final_output}"})

    # 添加连接
    workflow.add_connection("start", "profile")
    workflow.add_connection("profile", "match")
    workflow.add_connection("match", "compare")
    workflow.add_connection("compare", "plan")
    workflow.add_connection("plan", "format")
    workflow.add_connection("format", "end")

    return workflow