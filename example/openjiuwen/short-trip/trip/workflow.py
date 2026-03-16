"""
工作流构建
"""

from openjiuwen.core.workflow import Workflow, Start, End

from .components.parse_comp import ParseComp
from .components.suggest_comp import SuggestComp
from .components.plan_comp import PlanComp
from .components.budget_comp import BudgetComp
from .components.format_comp import FormatComp


def build_trip_workflow() -> Workflow:
    """构建 Trip 工作流"""

    workflow = Workflow()

    # 设置起点
    workflow.set_start_comp("start", Start(), inputs_schema={
        "budget_plan": "${budget_plan}",
        "destinations": "${destinations}",
        "final_output": "${final_output}",
        "itinerary": "${itinerary}",
        "parsed_needs": "${parsed_needs}",
        "user_input": "${user_input}",
    })

    # 添加组件
    workflow.add_workflow_comp(
        "parse",
        ParseComp(),
        inputs_schema={"messages": "${start.messages}", "user_input": "${start.user_input}"}
    )

    workflow.add_workflow_comp(
        "suggest",
        SuggestComp(),
        inputs_schema={"parsed_needs": "${parse.parsed_needs}", "messages": "${start.messages}", "user_input": "${start.user_input}"}
    )

    workflow.add_workflow_comp(
        "plan",
        PlanComp(),
        inputs_schema={"destinations": "${suggest.destinations}", "messages": "${start.messages}", "parsed_needs": "${parse.parsed_needs}"}
    )

    workflow.add_workflow_comp(
        "budget",
        BudgetComp(),
        inputs_schema={"messages": "${start.messages}", "itinerary": "${plan.itinerary}", "parsed_needs": "${parse.parsed_needs}"}
    )

    workflow.add_workflow_comp(
        "format",
        FormatComp(),
        inputs_schema={"budget_plan": "${budget.budget_plan}", "itinerary": "${plan.itinerary}", "user_input": "${start.user_input}", "parsed_needs": "${parse.parsed_needs}", "destinations": "${suggest.destinations}", "messages": "${start.messages}"}
    )

    # 设置终点
    workflow.set_end_comp("end", End(), inputs_schema={"response": "${parse.response}", "parsed_needs": "${parse.parsed_needs}", "destinations": "${suggest.destinations}", "itinerary": "${plan.itinerary}", "budget_plan": "${budget.budget_plan}", "final_output": "${format.final_output}"})

    # 添加连接
    workflow.add_connection("start", "parse")
    workflow.add_connection("parse", "suggest")
    workflow.add_connection("suggest", "plan")
    workflow.add_connection("plan", "budget")
    workflow.add_connection("budget", "format")
    workflow.add_connection("format", "end")

    return workflow