"""
工作流构建
"""

from openjiuwen.core.workflow import Workflow, Start, End

from .components.parse_comp import ParseComp
from .components.recommend_comp import RecommendComp
from .components.detail_comp import DetailComp
from .components.rank_comp import RankComp
from .components.format_comp import FormatComp


def build_restaurant_workflow() -> Workflow:
    """构建 Restaurant 工作流"""

    workflow = Workflow()

    # 设置起点
    workflow.set_start_comp("start", Start(), inputs_schema={
        "candidates": "${candidates}",
        "details": "${details}",
        "dining_needs": "${dining_needs}",
        "final_output": "${final_output}",
        "ranked": "${ranked}",
        "user_input": "${user_input}",
    })

    # 添加组件
    workflow.add_workflow_comp(
        "parse",
        ParseComp(),
        inputs_schema={"messages": "${start.messages}", "user_input": "${start.user_input}"}
    )

    workflow.add_workflow_comp(
        "recommend",
        RecommendComp(),
        inputs_schema={"dining_needs": "${parse.dining_needs}", "messages": "${start.messages}", "user_input": "${start.user_input}"}
    )

    workflow.add_workflow_comp(
        "detail",
        DetailComp(),
        inputs_schema={"candidates": "${recommend.candidates}", "messages": "${start.messages}"}
    )

    workflow.add_workflow_comp(
        "rank",
        RankComp(),
        inputs_schema={"dining_needs": "${parse.dining_needs}", "messages": "${start.messages}", "details": "${detail.details}"}
    )

    workflow.add_workflow_comp(
        "format",
        FormatComp(),
        inputs_schema={"messages": "${start.messages}", "details": "${detail.details}", "dining_needs": "${parse.dining_needs}", "ranked": "${rank.ranked}", "user_input": "${start.user_input}"}
    )

    # 设置终点
    workflow.set_end_comp("end", End(), inputs_schema={"dining_needs": "${parse.dining_needs}", "response": "${parse.response}", "candidates": "${recommend.candidates}", "details": "${detail.details}", "ranked": "${rank.ranked}", "final_output": "${format.final_output}"})

    # 添加连接
    workflow.add_connection("start", "parse")
    workflow.add_connection("parse", "recommend")
    workflow.add_connection("recommend", "detail")
    workflow.add_connection("detail", "rank")
    workflow.add_connection("rank", "format")
    workflow.add_connection("format", "end")

    return workflow