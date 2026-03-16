"""
工作流构建
"""

from openjiuwen.core.workflow import Workflow, Start, End

from .components.analyze_comp import AnalyzeComp
from .components.recommend_comp import RecommendComp
from .components.enrich_comp import EnrichComp
from .components.rank_comp import RankComp
from .components.format_comp import FormatComp


def build_filmrec_workflow() -> Workflow:
    """构建 FilmRec 工作流"""

    workflow = Workflow()

    # 设置起点
    workflow.set_start_comp("start", Start(), inputs_schema={
        "candidates": "${candidates}",
        "enriched": "${enriched}",
        "final_output": "${final_output}",
        "preference": "${preference}",
        "ranked": "${ranked}",
        "user_input": "${user_input}",
    })

    # 添加组件
    workflow.add_workflow_comp(
        "analyze",
        AnalyzeComp(),
        inputs_schema={"messages": "${start.messages}", "user_input": "${start.user_input}"}
    )

    workflow.add_workflow_comp(
        "recommend",
        RecommendComp(),
        inputs_schema={"messages": "${start.messages}", "preference": "${analyze.preference}", "user_input": "${start.user_input}"}
    )

    workflow.add_workflow_comp(
        "enrich",
        EnrichComp(),
        inputs_schema={"messages": "${start.messages}", "candidates": "${recommend.candidates}"}
    )

    workflow.add_workflow_comp(
        "rank",
        RankComp(),
        inputs_schema={"messages": "${start.messages}", "enriched": "${enrich.enriched}", "preference": "${analyze.preference}"}
    )

    workflow.add_workflow_comp(
        "format",
        FormatComp(),
        inputs_schema={"messages": "${start.messages}", "enriched": "${enrich.enriched}", "ranked": "${rank.ranked}", "user_input": "${start.user_input}", "preference": "${analyze.preference}"}
    )

    # 设置终点
    workflow.set_end_comp("end", End(), inputs_schema={"response": "${analyze.response}", "preference": "${analyze.preference}", "candidates": "${recommend.candidates}", "enriched": "${enrich.enriched}", "ranked": "${rank.ranked}", "final_output": "${format.final_output}"})

    # 添加连接
    workflow.add_connection("start", "analyze")
    workflow.add_connection("analyze", "recommend")
    workflow.add_connection("recommend", "enrich")
    workflow.add_connection("enrich", "rank")
    workflow.add_connection("rank", "format")
    workflow.add_connection("format", "end")

    return workflow