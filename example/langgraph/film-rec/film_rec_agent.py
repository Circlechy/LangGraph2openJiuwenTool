"""
电影推荐 Agent —— 基于 LangGraph 基础能力（节点 / 边 / LLM 链接）

工作流程:
  1. analyze     — 分析用户偏好，提取关键维度（类型、风格、情绪等）
  2. recommend   — 基于偏好分析，推荐 5 部匹配电影
  3. enrich      — 为每部电影补充详细信息（剧情、亮点、适合人群）
  4. rank        — 综合打分排序，给出最终推荐理由
  5. format      — 输出精美的结构化推荐清单

图结构:
  START ──► analyze ──► recommend ──► enrich ──► rank ──► format ──► END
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

class FilmRecState(TypedDict):
    """在节点之间流转的共享状态"""
    user_input: str         # 用户原始输入（口味描述 / 心情 / 关键词等）
    preference: str         # analyze 节点产出的偏好分析
    candidates: str         # recommend 节点产出的候选电影列表
    enriched: str           # enrich 节点产出的详细电影信息
    ranked: str             # rank 节点产出的排序结果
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

def analyze_preference(state: FilmRecState) -> dict:
    """节点 1 —— 偏好分析：从用户输入中提取观影偏好"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位资深影评人兼观影顾问。\n"
            "用户会用自然语言描述他们的观影需求（可能是心情、喜欢的类型、"
            "看过的电影、某个演员/导演，甚至只是一个模糊的关键词）。\n\n"
            "请从用户输入中提取以下维度的偏好信息：\n"
            "  1. 偏好类型（如：科幻、悬疑、爱情、动作、文艺等）\n"
            "  2. 情绪/氛围偏好（如：轻松、烧脑、催泪、热血等）\n"
            "  3. 时代偏好（如：经典老片、近年新片、不限）\n"
            "  4. 地区偏好（如：好莱坞、日韩、欧洲、华语、不限）\n"
            "  5. 其他关键线索（演员、导演、类似作品等）\n\n"
            "请以结构化方式输出分析结果。如果用户信息不足，请合理推断并标注。"
        )),
        HumanMessage(content=f"用户说：{state['user_input']}"),
    ]
    response = llm.invoke(messages)
    return {"preference": response.content}


def recommend_films(state: FilmRecState) -> dict:
    """节点 2 —— 推荐候选：基于偏好推荐 5 部电影"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位拥有海量观影经验的电影推荐专家。\n"
            "基于下方的用户偏好分析，推荐 5 部最匹配的电影。\n\n"
            "要求：\n"
            "  - 每部电影给出：中文片名、英文片名、上映年份、导演\n"
            "  - 推荐的电影应尽量多样（不要全是同一个导演或同一系列）\n"
            "  - 确保推荐的是真实存在的电影，不要编造\n"
            "  - 用编号列表输出"
        )),
        HumanMessage(content=(
            f"用户原始输入：{state['user_input']}\n\n"
            f"偏好分析：\n{state['preference']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"candidates": response.content}


def enrich_details(state: FilmRecState) -> dict:
    """节点 3 —— 信息补充：为每部候选电影添加详细信息"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位专业的电影资料编辑。\n"
            "请为下方的每部候选电影补充以下详细信息：\n"
            "  1. 一句话剧情简介（无剧透）\n"
            "  2. 核心看点 / 亮点（2-3 个）\n"
            "  3. 适合人群（什么心情/场景下观看最佳）\n"
            "  4. 豆瓣/IMDb 大致评分区间（凭你的知识给出）\n\n"
            "请保持编号与候选列表一致，输出结构清晰的详细信息。"
        )),
        HumanMessage(content=f"候选电影列表：\n{state['candidates']}"),
    ]
    response = llm.invoke(messages)
    return {"enriched": response.content}


def rank_films(state: FilmRecState) -> dict:
    """节点 4 —— 排序打分：综合匹配度排序并给出推荐理由"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位观影决策顾问。\n"
            "请根据用户的偏好和每部电影的详细信息，从以下维度综合打分：\n"
            "  - 偏好匹配度 (1-10)\n"
            "  - 口碑质量 (1-10)\n"
            "  - 观影体验 (1-10)\n"
            "  - 综合推荐指数 (三项均分)\n\n"
            "请以表格形式输出排序结果（综合推荐指数从高到低），\n"
            "并为排名第一的电影写一段 2-3 句的「为什么最推荐它」。"
        )),
        HumanMessage(content=(
            f"用户偏好：\n{state['preference']}\n\n"
            f"电影详细信息：\n{state['enriched']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"ranked": response.content}


def format_output(state: FilmRecState) -> dict:
    """节点 5 —— 格式化：输出最终精美推荐清单"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位出色的内容编辑。\n"
            "请将下方的电影推荐结果整理为一份精美的 Markdown 推荐清单。\n\n"
            "格式要求：\n"
            "  - 标题：「为你精选的电影推荐」\n"
            "  - 开头：一段简短的个性化导语（基于用户偏好）\n"
            "  - 正文：按推荐排序列出每部电影，包含片名、年份、导演、\n"
            "          一句话简介、核心看点、推荐理由\n"
            "  - 用 🥇🥈🥉 标记前三名\n"
            "  - 末尾：一段「观影小贴士」（如搭配零食、观影顺序建议等，轻松有趣）"
        )),
        HumanMessage(content=(
            f"用户说：{state['user_input']}\n\n"
            f"偏好分析：\n{state['preference']}\n\n"
            f"排序结果：\n{state['ranked']}\n\n"
            f"电影详情：\n{state['enriched']}"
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

        START ──► analyze ──► recommend ──► enrich ──► rank ──► format ──► END
    """
    graph = StateGraph(FilmRecState)

    # 添加节点
    graph.add_node("analyze", analyze_preference)
    graph.add_node("recommend", recommend_films)
    graph.add_node("enrich", enrich_details)
    graph.add_node("rank", rank_films)
    graph.add_node("format", format_output)

    # 添加边 —— 线性流程
    graph.add_edge(START, "analyze")
    graph.add_edge("analyze", "recommend")
    graph.add_edge("recommend", "enrich")
    graph.add_edge("enrich", "rank")
    graph.add_edge("rank", "format")
    graph.add_edge("format", END)

    return graph


# ──────────────────────────────────────────────
# 6. 编译并运行
# ──────────────────────────────────────────────

def run_film_rec_agent(user_input: str) -> str:
    """
    运行电影推荐 Agent。

    Args:
        user_input: 用户的观影需求描述

    Returns:
        最终的推荐清单（Markdown 文本）
    """
    graph = build_graph()
    app = graph.compile()

    # 初始化状态并执行
    initial_state: FilmRecState = {
        "user_input": user_input,
        "preference": "",
        "candidates": "",
        "enriched": "",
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
    print("  🎬 电影推荐 Agent (LangGraph)")
    print("=" * 60)

    user_text = input("\n请描述你想看什么样的电影：\n> ").strip()
    if not user_text:
        user_text = "最近心情有点低落，想看一部温暖治愈的电影"

    print(f"\n🔍 正在为你分析并推荐电影，请稍候...\n")

    final = run_film_rec_agent(user_text)

    print("\n" + "=" * 60)
    print("  🎬 推荐结果")
    print("=" * 60)
    print(final)
