"""
工作流构建
"""

from openjiuwen.core.workflow import Workflow, Start, End

from .components.parse_comp import ParseComp
from .components.recommend_comp import RecommendComp
from .components.recipe_comp import RecipeComp
from .components.tips_comp import TipsComp
from .components.format_comp import FormatComp


def build_cooking_workflow() -> Workflow:
    """构建 Cooking 工作流"""

    workflow = Workflow()

    # 设置起点
    workflow.set_start_comp("start", Start(), inputs_schema={
        "cooking_needs": "${cooking_needs}",
        "cooking_tips": "${cooking_tips}",
        "dish_list": "${dish_list}",
        "final_output": "${final_output}",
        "recipes": "${recipes}",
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
        inputs_schema={"messages": "${start.messages}", "user_input": "${start.user_input}", "cooking_needs": "${parse.cooking_needs}"}
    )

    workflow.add_workflow_comp(
        "recipe",
        RecipeComp(),
        inputs_schema={"messages": "${start.messages}", "cooking_needs": "${parse.cooking_needs}", "dish_list": "${recommend.dish_list}"}
    )

    workflow.add_workflow_comp(
        "tips",
        TipsComp(),
        inputs_schema={"messages": "${start.messages}", "dish_list": "${recommend.dish_list}", "recipes": "${recipe.recipes}"}
    )

    workflow.add_workflow_comp(
        "format",
        FormatComp(),
        inputs_schema={"cooking_needs": "${parse.cooking_needs}", "recipes": "${recipe.recipes}", "messages": "${start.messages}", "user_input": "${start.user_input}", "dish_list": "${recommend.dish_list}", "cooking_tips": "${tips.cooking_tips}"}
    )

    # 设置终点
    workflow.set_end_comp("end", End(), inputs_schema={"response": "${parse.response}", "cooking_needs": "${parse.cooking_needs}", "dish_list": "${recommend.dish_list}", "recipes": "${recipe.recipes}", "cooking_tips": "${tips.cooking_tips}", "final_output": "${format.final_output}"})

    # 添加连接
    workflow.add_connection("start", "parse")
    workflow.add_connection("parse", "recommend")
    workflow.add_connection("recommend", "recipe")
    workflow.add_connection("recipe", "tips")
    workflow.add_connection("tips", "format")
    workflow.add_connection("format", "end")

    return workflow