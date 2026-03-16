"""
每日重要政策信息分析 Agent —— 基于 LangGraph 基础能力（节点 / 边 / LLM 链接）
面向股票投资者，从政策层面挖掘投资机会与风险。

工作流程:
  1. extract     — 从用户提供的政策信息中提取核心要点
  2. interpret   — 深度解读政策意图与信号
  3. impact      — 分析政策对行业/板块/个股的影响链条
  4. opportunity — 挖掘投资机会与风险预警
  5. format      — 输出结构化的每日政策投资简报

图结构:
  START ──► extract ──► interpret ──► impact ──► opportunity ──► format ──► END
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, TypedDict

import yaml
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END

# 配置文件路径（与本脚本同目录下的 config.yaml）
CONFIG_PATH = Path(__file__).parent / "config.yaml"


# ──────────────────────────────────────────────
# 1. 加载配置
# ──────────────────────────────────────────────

def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    """
    从 YAML 配置文件加载配置。
    若文件不存在则返回空字典（全部使用默认值）。
    """
    if not path.exists():
        print(f"⚠️  配置文件 {path} 不存在，将使用默认配置。")
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


# ──────────────────────────────────────────────
# 2. 定义状态 (State)
# ──────────────────────────────────────────────

class PolicyState(TypedDict):
    """在节点之间流转的共享状态"""
    user_input: str         # 用户输入的政策信息（新闻原文 / 摘要 / 关键词）
    key_points: str         # extract 节点产出的政策核心要点
    interpretation: str     # interpret 节点产出的政策深度解读
    impact_analysis: str    # impact 节点产出的行业影响分析
    opportunities: str      # opportunity 节点产出的投资机会与风险
    final_output: str       # format 节点产出的最终投资简报


# ──────────────────────────────────────────────
# 3. 初始化 LLM
# ──────────────────────────────────────────────

def get_llm() -> ChatOpenAI:
    """
    从 config.yaml 读取 LLM 配置，创建 ChatOpenAI 实例。
    环境变量 OPENAI_API_KEY / OPENAI_BASE_URL 优先级高于配置文件。
    """
    cfg = load_config().get("llm", {})

    # 模型名称：环境变量 > 配置文件 > 默认值
    model = os.environ.get("MODEL_NAME") or cfg.get("model", "gpt-4o-mini")
    temperature = cfg.get("temperature", 0.3)
    timeout = cfg.get("timeout", 60)

    kwargs: dict[str, Any] = {
        "model": model,
        "temperature": temperature,
        "timeout": timeout,
    }

    # API Key：环境变量优先，配置文件次之
    api_key = os.environ.get("OPENAI_API_KEY") or cfg.get("api_key", "")
    if api_key:
        kwargs["api_key"] = api_key

    # Base URL：环境变量优先，配置文件次之
    base_url = os.environ.get("OPENAI_BASE_URL") or cfg.get("base_url", "")
    if base_url:
        kwargs["base_url"] = base_url

    # max_tokens：配置为 0 或未设置时不传（由模型自行决定）
    max_tokens = cfg.get("max_tokens", 0)
    if max_tokens and max_tokens > 0:
        kwargs["max_tokens"] = max_tokens

    return ChatOpenAI(**kwargs)


# ──────────────────────────────────────────────
# 4. 定义节点函数 (Nodes)
# ──────────────────────────────────────────────

def extract_key_points(state: PolicyState) -> dict:
    """节点 1 —— 提取：从政策原文中提取核心要点"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位资深宏观政策研究员。\n"
            "用户会提供当日的重要政策信息（可能是新闻原文、会议纪要摘要、"
            "政府文件要点，也可能只是简短的政策关键词）。\n\n"
            "请从中提取以下核心要点：\n"
            "  1. 政策发布主体（国务院、央行、证监会、发改委、地方政府等）\n"
            "  2. 政策类型（货币政策、财政政策、产业政策、监管政策、贸易政策等）\n"
            "  3. 核心内容摘要（3-5 条关键条款/措施）\n"
            "  4. 政策力度评估（超预期 / 符合预期 / 低于预期）\n"
            "  5. 政策时效（即时生效 / 渐进实施 / 远期规划）\n"
            "  6. 相关前序政策（该政策的延续/转向/升级背景）\n\n"
            "请以结构化方式输出。如用户信息不完整，请标注需要进一步确认的部分。"
        )),
        HumanMessage(content=f"今日政策信息：\n{state['user_input']}"),
    ]
    response = llm.invoke(messages)
    return {"key_points": response.content}


def interpret_policy(state: PolicyState) -> dict:
    """节点 2 —— 解读：深度解读政策意图与信号"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位顶级卖方宏观策略分析师。\n"
            "基于下方提取的政策核心要点，进行深度解读。\n\n"
            "请从以下角度分析：\n"
            "  1. 政策意图 —— 决策层想解决什么问题？释放了什么信号？\n"
            "  2. 政策背景 —— 为什么在这个时点出台？与当前经济形势的关系\n"
            "  3. 政策基调变化 —— 相比前期是否有转向（宽松↔收紧、鼓励↔限制）\n"
            "  4. 市场预期差 —— 市场此前预期如何？该政策是否制造了信息差\n"
            "  5. 持续性判断 —— 这是短期应急还是中长期方向？后续可能有哪些配套政策\n"
            "  6. 国际环境关联 —— 与海外政策（美联储、地缘政治等）的互动关系\n\n"
            "分析要客观严谨，标注确定性高和不确定性高的部分。"
        )),
        HumanMessage(content=(
            f"政策原文/摘要：\n{state['user_input']}\n\n"
            f"核心要点：\n{state['key_points']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"interpretation": response.content}


def analyze_impact(state: PolicyState) -> dict:
    """节点 3 —— 影响：分析对行业/板块/个股的影响链条"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位 A 股行业研究总监。\n"
            "基于下方的政策解读，分析该政策对资本市场的影响链条。\n\n"
            "请从以下层面展开分析：\n"
            "  1. 宏观层面影响\n"
            "     - 对流动性的影响（资金面松紧）\n"
            "     - 对市场风险偏好的影响\n"
            "     - 对人民币汇率的潜在影响\n"
            "  2. 行业/板块影响（列出直接利好和利空的行业）\n"
            "     - 直接受益行业（说明传导逻辑）\n"
            "     - 间接受益行业\n"
            "     - 可能受损行业\n"
            "  3. 产业链传导路径\n"
            "     - 上游 → 中游 → 下游的影响传导\n"
            "  4. 影响时间维度\n"
            "     - 短期情绪驱动（1-5 个交易日）\n"
            "     - 中期基本面改善（1-3 个月）\n"
            "     - 长期格局变化（半年以上）\n"
            "  5. 历史参考 —— 类似政策出台后市场的历史表现\n\n"
            "请尽量给出具体的 A 股行业板块名称（申万行业分类）。"
        )),
        HumanMessage(content=(
            f"政策解读：\n{state['interpretation']}\n\n"
            f"核心要点：\n{state['key_points']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"impact_analysis": response.content}


def find_opportunities(state: PolicyState) -> dict:
    """节点 4 —— 机会：挖掘投资机会与风险预警"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位实战经验丰富的投资策略师。\n"
            "基于下方的影响分析，给出可操作的投资建议。\n\n"
            "请输出以下内容：\n"
            "  1. 【核心机会】（2-3 个）\n"
            "     - 受益板块及逻辑\n"
            "     - 关注的细分方向\n"
            "     - 可能的代表性标的类型（如\"行业龙头\"\"细分冠军\"等，不推荐具体股票代码）\n"
            "     - 建议关注的催化剂/时间节点\n"
            "  2. 【风险预警】（2-3 个）\n"
            "     - 可能受损的板块及逻辑\n"
            "     - 需要规避的方向\n"
            "     - 风险触发条件\n"
            "  3. 【操作建议】\n"
            "     - 短线交易策略（如有短期博弈机会）\n"
            "     - 中线布局方向（基本面逻辑确认后）\n"
            "     - 仓位管理建议\n"
            "  4. 【关注信号】\n"
            "     - 后续需要跟踪的政策/数据/事件\n"
            "     - 验证逻辑的关键指标\n\n"
            "⚠️ 请在末尾附上风险提示：投资分析仅供参考，不构成投资建议。"
        )),
        HumanMessage(content=(
            f"政策核心要点：\n{state['key_points']}\n\n"
            f"影响分析：\n{state['impact_analysis']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"opportunities": response.content}


def format_output(state: PolicyState) -> dict:
    """节点 5 —— 格式化：输出最终每日政策投资简报"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位专业的投研报告编辑。\n"
            "请将下方所有分析内容整合为一份结构化的每日政策投资简报。\n\n"
            "格式要求（Markdown）：\n"
            "  - 标题：「每日政策雷达」+ 日期占位符\n"
            "  - 「政策速览」：用 1-2 句话概括今日核心政策，标注重要程度星级（⭐~⭐⭐⭐⭐⭐）\n"
            "  - 「核心要点」：政策关键条款的精炼列表\n"
            "  - 「深度解读」：政策意图、信号、预期差分析\n"
            "  - 「影响地图」：用表格展示受益/受损行业及影响时间维度\n"
            "  - 「投资机会」：核心机会 + 风险预警，重点加粗\n"
            "  - 「操作建议」：短线/中线策略 + 仓位建议\n"
            "  - 「跟踪清单」：后续需关注的信号和事件\n"
            "  - 末尾：风险提示声明\n\n"
            "语言要求：\n"
            "  - 专业严谨，逻辑清晰\n"
            "  - 结论明确，不模棱两可\n"
            "  - 适度使用 emoji 提升可读性但不过度\n"
            "  - 关键结论用加粗标注"
        )),
        HumanMessage(content=(
            f"政策原文/摘要：\n{state['user_input']}\n\n"
            f"核心要点：\n{state['key_points']}\n\n"
            f"深度解读：\n{state['interpretation']}\n\n"
            f"影响分析：\n{state['impact_analysis']}\n\n"
            f"投资机会与风险：\n{state['opportunities']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"final_output": response.content}


# ──────────────────────────────────────────────
# 5. 构建图 (Graph)
# ──────────────────────────────────────────────

def build_graph() -> StateGraph:
    """
    构建 LangGraph 工作流：

        START ──► extract ──► interpret ──► impact ──► opportunity ──► format ──► END
    """
    graph = StateGraph(PolicyState)

    # 添加节点
    graph.add_node("extract", extract_key_points)
    graph.add_node("interpret", interpret_policy)
    graph.add_node("impact", analyze_impact)
    graph.add_node("opportunity", find_opportunities)
    graph.add_node("format", format_output)

    # 添加边 —— 线性流程
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "interpret")
    graph.add_edge("interpret", "impact")
    graph.add_edge("impact", "opportunity")
    graph.add_edge("opportunity", "format")
    graph.add_edge("format", END)

    return graph


# ──────────────────────────────────────────────
# 6. 编译并运行
# ──────────────────────────────────────────────

def run_policy_agent(user_input: str) -> str:
    """
    运行每日政策分析 Agent。

    Args:
        user_input: 用户提供的政策信息（新闻原文/摘要/关键词）

    Returns:
        最终的政策投资简报（Markdown 文本）
    """
    graph = build_graph()
    app = graph.compile()

    # 初始化状态并执行
    initial_state: PolicyState = {
        "user_input": user_input,
        "key_points": "",
        "interpretation": "",
        "impact_analysis": "",
        "opportunities": "",
        "final_output": "",
    }

    result = app.invoke(initial_state)
    return result["final_output"]


# ──────────────────────────────────────────────
# 7. 入口
# ──────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  📊 每日政策信息分析 Agent (LangGraph)")
    print("=" * 60)

    print("\n请输入今日重要政策信息（支持多行输入，输入空行结束）：")
    lines = []
    while True:
        line = input()
        if line.strip() == "":
            if lines:
                break
            continue
        lines.append(line)

    user_text = "\n".join(lines)
    if not user_text.strip():
        user_text = (
            "国务院常务会议决定，进一步加大对半导体产业的政策支持力度，"
            "设立国家集成电路产业投资基金三期，规模超过3000亿元，"
            "重点支持先进制程、设备材料、EDA等关键环节自主化。"
            "同时要求各地方政府出台配套措施，在税收、人才引进、"
            "用地审批等方面给予重点扶持。"
        )

    print(f"\n📡 正在分析政策信息，请稍候...\n")

    final = run_policy_agent(user_text)

    print("\n" + "=" * 60)
    print("  📊 每日政策投资简报")
    print("=" * 60)
    print(final)
