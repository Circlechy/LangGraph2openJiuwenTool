"""
短途旅游规划 Agent —— 基于 LangGraph 基础能力（节点 / 边 / LLM 链接）

工作流程:
  1. parse       — 解析用户需求，提取出发地、目的偏好、时间、预算等关键信息
  2. suggest     — 基于需求推荐 3 个短途目的地
  3. plan        — 为排名最高的目的地生成详细行程规划
  4. budget      — 估算费用明细并给出省钱建议
  5. format      — 输出精美的结构化旅行方案

图结构:
  START ──► parse ──► suggest ──► plan ──► budget ──► format ──► END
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

class TripState(TypedDict):
    """在节点之间流转的共享状态"""
    user_input: str         # 用户原始输入（自然语言描述旅行需求）
    parsed_needs: str       # parse 节点产出的需求解析
    destinations: str       # suggest 节点产出的目的地推荐
    itinerary: str          # plan 节点产出的详细行程
    budget_plan: str        # budget 节点产出的预算方案
    final_output: str       # format 节点产出的最终旅行方案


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
    temperature = cfg.get("temperature", 0.7)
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

def parse_needs(state: TripState) -> dict:
    """节点 1 —— 需求解析：从用户输入中提取旅行关键信息"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位专业的旅行顾问。\n"
            "用户会用自然语言描述他们的短途旅行需求（可能包含出发地、时间、"
            "预算、同行人数、偏好等，也可能只是模糊的描述）。\n\n"
            "请从用户输入中提取以下关键信息：\n"
            "  1. 出发城市（若未提及，标注\"未指定\"）\n"
            "  2. 出行时间 / 天数（如：周末两天、三天小长假等）\n"
            "  3. 预算范围（如有提及）\n"
            "  4. 同行人员（独自、情侣、家庭、朋友等）\n"
            "  5. 偏好类型（自然风光、人文古迹、美食之旅、休闲度假、户外探险等）\n"
            "  6. 特殊需求 / 限制（如带老人小孩、不想太累、需要高铁直达等）\n"
            "  7. 季节 / 天气考量\n\n"
            "请以结构化方式输出解析结果。信息不足的维度请合理推断并标注。"
        )),
        HumanMessage(content=f"用户说：{state['user_input']}"),
    ]
    response = llm.invoke(messages)
    return {"parsed_needs": response.content}


def suggest_destinations(state: TripState) -> dict:
    """节点 2 —— 目的地推荐：推荐 3 个适合的短途目的地"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位经验丰富的旅行规划师，熟悉中国各地的短途旅行目的地。\n"
            "基于下方的用户需求分析，推荐 3 个最合适的短途旅行目的地。\n\n"
            "每个目的地需要包含：\n"
            "  1. 目的地名称及所在省份\n"
            "  2. 推荐理由（2-3 句话）\n"
            "  3. 最佳游玩时长\n"
            "  4. 从出发地的交通方式及大致耗时\n"
            "  5. 核心景点 / 体验（3-5 个）\n"
            "  6. 推荐指数 (1-10)\n\n"
            "请确保推荐的目的地是真实存在的，且符合「短途」定义（车程/高铁一般不超过 3-4 小时）。\n"
            "用编号列表输出，并在最后标明推荐指数最高的目的地。"
        )),
        HumanMessage(content=(
            f"用户原始输入：{state['user_input']}\n\n"
            f"需求分析：\n{state['parsed_needs']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"destinations": response.content}


def plan_itinerary(state: TripState) -> dict:
    """节点 3 —— 行程规划：为最推荐的目的地生成详细行程"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位细致入微的旅行行程规划师。\n"
            "请根据下方的需求分析和目的地推荐，为推荐指数最高的目的地\n"
            "制定一份详细的短途旅行行程。\n\n"
            "行程要求：\n"
            "  1. 按天拆分，每天按时间段安排（上午/中午/下午/晚上）\n"
            "  2. 每个时间段包含：活动内容、地点、预计停留时间\n"
            "  3. 标注每个景点之间的交通方式和耗时\n"
            "  4. 穿插推荐当地特色美食和餐厅\n"
            "  5. 推荐住宿区域及类型（酒店/民宿）\n"
            "  6. 标注必带物品或注意事项\n"
            "  7. 备选方案：如遇雨天的替代活动\n\n"
            "行程节奏要合理，不要太赶，留有弹性时间。"
        )),
        HumanMessage(content=(
            f"用户需求：\n{state['parsed_needs']}\n\n"
            f"目的地推荐：\n{state['destinations']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"itinerary": response.content}


def estimate_budget(state: TripState) -> dict:
    """节点 4 —— 预算估算：给出费用明细和省钱建议"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位精打细算的旅行预算顾问。\n"
            "请根据下方的行程规划，给出详细的费用估算。\n\n"
            "费用明细需包含：\n"
            "  1. 交通费（往返 + 当地交通）\n"
            "  2. 住宿费（按推荐的住宿类型）\n"
            "  3. 餐饮费（早/中/晚 + 小吃零食）\n"
            "  4. 门票 / 活动费\n"
            "  5. 其他（购物、保险等预留）\n"
            "  6. 合计（给出人均费用）\n\n"
            "另外请提供：\n"
            "  - 3 条实用省钱小技巧\n"
            "  - 经济版 vs 舒适版两套预算方案\n\n"
            "请以表格 + 文字说明的形式输出。金额使用人民币。"
        )),
        HumanMessage(content=(
            f"用户需求：\n{state['parsed_needs']}\n\n"
            f"行程规划：\n{state['itinerary']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"budget_plan": response.content}


def format_output(state: TripState) -> dict:
    """节点 5 —— 格式化：输出最终精美旅行方案"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位优秀的旅行攻略撰稿人。\n"
            "请将下方所有信息整合为一份精美、实用的短途旅行方案文档。\n\n"
            "格式要求（Markdown）：\n"
            "  - 标题：包含目的地名称的吸引人标题\n"
            "  - 开头：一段让人心动的旅行导语\n"
            "  - 「旅行概览」：目的地、时长、同行人员、预算范围\n"
            "  - 「详细行程」：按天展开，时间线清晰\n"
            "  - 「美食地图」：从行程中提取所有美食推荐，单独成段\n"
            "  - 「预算参考」：费用明细表格 + 省钱技巧\n"
            "  - 「出行贴士」：注意事项、必带物品、雨天备案\n"
            "  - 末尾：一段温馨的出发寄语\n\n"
            "语言生动活泼，让读者看完就想出发！"
        )),
        HumanMessage(content=(
            f"用户说：{state['user_input']}\n\n"
            f"需求分析：\n{state['parsed_needs']}\n\n"
            f"目的地推荐：\n{state['destinations']}\n\n"
            f"详细行程：\n{state['itinerary']}\n\n"
            f"预算方案：\n{state['budget_plan']}"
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

        START ──► parse ──► suggest ──► plan ──► budget ──► format ──► END
    """
    graph = StateGraph(TripState)

    # 添加节点
    graph.add_node("parse", parse_needs)
    graph.add_node("suggest", suggest_destinations)
    graph.add_node("plan", plan_itinerary)
    graph.add_node("budget", estimate_budget)
    graph.add_node("format", format_output)

    # 添加边 —— 线性流程
    graph.add_edge(START, "parse")
    graph.add_edge("parse", "suggest")
    graph.add_edge("suggest", "plan")
    graph.add_edge("plan", "budget")
    graph.add_edge("budget", "format")
    graph.add_edge("format", END)

    return graph


# ──────────────────────────────────────────────
# 6. 编译并运行
# ──────────────────────────────────────────────

def run_trip_agent(user_input: str) -> str:
    """
    运行短途旅游规划 Agent。

    Args:
        user_input: 用户的旅行需求描述

    Returns:
        最终的旅行方案（Markdown 文本）
    """
    graph = build_graph()
    app = graph.compile()

    # 初始化状态并执行
    initial_state: TripState = {
        "user_input": user_input,
        "parsed_needs": "",
        "destinations": "",
        "itinerary": "",
        "budget_plan": "",
        "final_output": "",
    }

    result = app.invoke(initial_state)
    return result["final_output"]


# ──────────────────────────────────────────────
# 7. 入口
# ──────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  🚗 短途旅游规划 Agent (LangGraph)")
    print("=" * 60)

    user_text = input("\n请描述你的短途旅行需求：\n> ").strip()
    if not user_text:
        user_text = "从上海出发，周末两天，和女朋友一起，预算 2000 左右，想去看看江南古镇"

    print(f"\n🗺️ 正在为你规划旅行方案，请稍候...\n")

    final = run_trip_agent(user_text)

    print("\n" + "=" * 60)
    print("  🗺️ 旅行方案")
    print("=" * 60)
    print(final)
