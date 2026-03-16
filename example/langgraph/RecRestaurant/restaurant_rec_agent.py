"""
餐馆推荐 Agent —— 基于 LangGraph 基础能力（节点 / 边 / LLM 链接）
根据用餐场景、口味偏好、预算等需求，智能推荐合适的餐馆。

工作流程:
  1. parse       — 解析用餐需求（场景、人数、口味、预算、位置等）
  2. recommend   — 推荐 5 家匹配餐馆
  3. detail      — 为每家餐馆补充详细信息（招牌菜、环境、评价等）
  4. rank        — 综合评分排序并给出点餐建议
  5. format      — 输出精美的结构化推荐清单

图结构:
  START ──► parse ──► recommend ──► detail ──► rank ──► format ──► END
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

class RestaurantState(TypedDict):
    """在节点之间流转的共享状态"""
    user_input: str         # 用户原始输入（用餐需求描述）
    dining_needs: str       # parse 节点产出的需求解析
    candidates: str         # recommend 节点产出的候选餐馆列表
    details: str            # detail 节点产出的餐馆详细信息
    ranked: str             # rank 节点产出的排序与点餐建议
    final_output: str       # format 节点产出的最终推荐清单


# ──────────────────────────────────────────────
# 3. 初始化 LLM
# ──────────────────────────────────────────────

def get_llm() -> ChatOpenAI:
    """
    从 config.yaml 读取 LLM 配置，创建 ChatOpenAI 实例。
    环境变量 OPENAI_API_KEY / OPENAI_BASE_URL 优先级高于配置文件。
    """
    cfg = load_config().get("llm", {})

    model = os.environ.get("MODEL_NAME") or cfg.get("model", "gpt-4o-mini")
    temperature = cfg.get("temperature", 0.7)
    timeout = cfg.get("timeout", 60)

    kwargs: dict[str, Any] = {
        "model": model,
        "temperature": temperature,
        "timeout": timeout,
    }

    api_key = os.environ.get("OPENAI_API_KEY") or cfg.get("api_key", "")
    if api_key:
        kwargs["api_key"] = api_key

    base_url = os.environ.get("OPENAI_BASE_URL") or cfg.get("base_url", "")
    if base_url:
        kwargs["base_url"] = base_url

    max_tokens = cfg.get("max_tokens", 0)
    if max_tokens and max_tokens > 0:
        kwargs["max_tokens"] = max_tokens

    return ChatOpenAI(**kwargs)


# ──────────────────────────────────────────────
# 4. 定义节点函数 (Nodes)
# ──────────────────────────────────────────────

def parse_needs(state: RestaurantState) -> dict:
    """节点 1 —— 解析：从用户输入中提取用餐需求"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位经验丰富的美食顾问。\n"
            "用户会用自然语言描述他们的用餐需求（可能包含场景、口味、"
            "人数、预算、位置，也可能只是一句模糊的描述）。\n\n"
            "请从用户输入中提取以下关键信息：\n"
            "  1. 用餐场景（朋友聚餐、家庭聚会、商务宴请、情侣约会、一人食等）\n"
            "  2. 用餐人数\n"
            "  3. 菜系/口味偏好（川菜、粤菜、日料、西餐、火锅、烧烤等）\n"
            "  4. 预算范围（人均）\n"
            "  5. 地理位置/区域（城市、商圈、附近地标等）\n"
            "  6. 特殊要求（有无忌口、是否需要包间、停车位、儿童友好等）\n"
            "  7. 用餐时间（午餐、晚餐、宵夜、周末 brunch 等）\n"
            "  8. 氛围偏好（热闹、安静、有格调、接地气等）\n\n"
            "请以结构化方式输出。信息不足的维度请合理推断并标注。"
        )),
        HumanMessage(content=f"用户说：{state['user_input']}"),
    ]
    response = llm.invoke(messages)
    return {"dining_needs": response.content}


def recommend_restaurants(state: RestaurantState) -> dict:
    """节点 2 —— 推荐：基于需求推荐 5 家餐馆"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位深谙各地美食的餐饮推荐达人。\n"
            "基于下方的用餐需求分析，推荐 5 家最合适的餐馆。\n\n"
            "每家餐馆需要包含：\n"
            "  1. 餐馆名称\n"
            "  2. 菜系类型\n"
            "  3. 大致位置/地址描述\n"
            "  4. 人均消费范围\n"
            "  5. 推荐理由（2-3 句话）\n"
            "  6. 适合场景标签\n\n"
            "推荐要求：\n"
            "  - 尽量推荐真实存在且口碑较好的餐馆\n"
            "  - 5 家中包含不同价位或风格，给用户多样选择\n"
            "  - 至少 1 家性价比高的选项\n"
            "  - 至少 1 家体验感/格调较好的选项\n"
            "用编号列表输出。"
        )),
        HumanMessage(content=(
            f"用户原始输入：{state['user_input']}\n\n"
            f"用餐需求分析：\n{state['dining_needs']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"candidates": response.content}


def enrich_details(state: RestaurantState) -> dict:
    """节点 3 —— 补充：为每家餐馆添加详细信息"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位专业的美食评测编辑。\n"
            "请为下方每家候选餐馆补充以下详细信息：\n\n"
            "  1. 招牌菜 / 必点菜（3-5 道，简要描述特色）\n"
            "  2. 餐厅环境（装修风格、座位布局、氛围描述）\n"
            "  3. 服务评价（服务态度、上菜速度等）\n"
            "  4. 大众点评/口碑大致评分区间（凭你的知识给出）\n"
            "  5. 排队情况（是否需要预约/排队，高峰时段提示）\n"
            "  6. 周边交通（地铁站、停车场等）\n"
            "  7. 特别提示（营业时间、是否有包间、适不适合带小孩等）\n\n"
            "保持编号与候选列表一致，输出结构清晰。"
        )),
        HumanMessage(content=f"候选餐馆列表：\n{state['candidates']}"),
    ]
    response = llm.invoke(messages)
    return {"details": response.content}


def rank_and_suggest(state: RestaurantState) -> dict:
    """节点 4 —— 排序：综合评分并给出点餐建议"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位用餐决策顾问。\n"
            "请根据用户的用餐需求和每家餐馆的详细信息，综合打分排序。\n\n"
            "评分维度：\n"
            "  - 口味匹配度 (1-10)\n"
            "  - 场景适合度 (1-10)\n"
            "  - 性价比 (1-10)\n"
            "  - 综合推荐指数 (三项均分)\n\n"
            "请以表格形式输出排序结果（推荐指数从高到低）。\n\n"
            "另外，为排名前 3 的餐馆各给出一份「推荐点单」：\n"
            "  - 2 人餐怎么点（3-4 道菜 + 主食 + 饮品）\n"
            "  - 4 人餐怎么点（5-6 道菜 + 主食 + 饮品）\n"
            "  - 标注预估总价\n\n"
            "并为排名第一的餐馆写一段「为什么最推荐它」。"
        )),
        HumanMessage(content=(
            f"用餐需求：\n{state['dining_needs']}\n\n"
            f"餐馆详细信息：\n{state['details']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"ranked": response.content}


def format_output(state: RestaurantState) -> dict:
    """节点 5 —— 格式化：输出最终精美推荐清单"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位出色的美食内容编辑。\n"
            "请将下方所有信息整合为一份精美的餐馆推荐清单。\n\n"
            "格式要求（Markdown）：\n"
            "  - 标题：「今天吃什么？—— 为你精选的餐馆推荐」\n"
            "  - 开头：一段基于用户需求的个性化导语\n"
            "  - 「精选推荐」：按排序列出每家餐馆，包含：\n"
            "    名称、菜系、位置、人均、招牌菜、推荐理由\n"
            "  - 用 🥇🥈🥉 标记前三名\n"
            "  - 「点单参考」：前 3 名餐馆的推荐点单方案\n"
            "  - 「用餐小贴士」：\n"
            "    - 预约/排队建议\n"
            "    - 就餐高峰提醒\n"
            "    - 一个有趣的美食小知识或用餐礼仪\n"
            "  - 末尾：一句温馨的结语（如\"祝用餐愉快\"风格）\n\n"
            "语言生动有食欲感，让读者看完就想去吃！"
        )),
        HumanMessage(content=(
            f"用户说：{state['user_input']}\n\n"
            f"用餐需求：\n{state['dining_needs']}\n\n"
            f"排序结果与点单建议：\n{state['ranked']}\n\n"
            f"餐馆详情：\n{state['details']}"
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

        START ──► parse ──► recommend ──► detail ──► rank ──► format ──► END
    """
    graph = StateGraph(RestaurantState)

    # 添加节点
    graph.add_node("parse", parse_needs)
    graph.add_node("recommend", recommend_restaurants)
    graph.add_node("detail", enrich_details)
    graph.add_node("rank", rank_and_suggest)
    graph.add_node("format", format_output)

    # 添加边 —— 线性流程
    graph.add_edge(START, "parse")
    graph.add_edge("parse", "recommend")
    graph.add_edge("recommend", "detail")
    graph.add_edge("detail", "rank")
    graph.add_edge("rank", "format")
    graph.add_edge("format", END)

    return graph


# ──────────────────────────────────────────────
# 6. 编译并运行
# ──────────────────────────────────────────────

def run_restaurant_agent(user_input: str) -> str:
    """
    运行餐馆推荐 Agent。

    Args:
        user_input: 用户的用餐需求描述

    Returns:
        最终的餐馆推荐清单（Markdown 文本）
    """
    graph = build_graph()
    app = graph.compile()

    initial_state: RestaurantState = {
        "user_input": user_input,
        "dining_needs": "",
        "candidates": "",
        "details": "",
        "ranked": "",
        "final_output": "",
    }

    result = app.invoke(initial_state)
    return result["final_output"]


# ──────────────────────────────────────────────
# 7. 入口
# ──────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  🍽️ 餐馆推荐 Agent (LangGraph)")
    print("=" * 60)

    user_text = input("\n请描述你的用餐需求：\n> ").strip()
    if not user_text:
        user_text = "周末想和朋友 4 个人在北京三里屯附近吃饭，人均 150 左右，想吃点有氛围的，不要太吵"

    print(f"\n🔍 正在为你搜寻美食，请稍候...\n")

    final = run_restaurant_agent(user_text)

    print("\n" + "=" * 60)
    print("  🍽️ 餐馆推荐")
    print("=" * 60)
    print(final)
