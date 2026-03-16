"""
Idea 生成 Agent —— 基于 LangGraph 基础能力（节点 / 边 / LLM 链接）

工作流程:
  1. generate    — 根据用户主题，让 LLM 产出多个初始 idea
  2. evaluate    — LLM 对每个 idea 打分并给出简评
  3. refine      — LLM 挑选最优 idea 并深度完善
  4. format      — LLM 输出最终结构化方案

图结构:
  START ──► generate ──► evaluate ──► refine ──► format ──► END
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
class IdeaState(TypedDict):
    """在节点之间流转的共享状态"""
    topic: str              # 用户输入的主题 / 领域
    raw_ideas: str          # generate 节点产出的原始 idea 列表
    evaluation: str         # evaluate 节点产出的评估结果
    refined_idea: str       # refine 节点产出的精炼 idea
    final_output: str       # format 节点产出的最终方案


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
    temperature = cfg.get("temperature", 0.8)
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

def generate_ideas(state: IdeaState) -> dict:
    """节点 1 —— 头脑风暴：围绕主题生成多个 idea"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位极具创造力的创新顾问。"
            "用户会给你一个主题或领域，请围绕该主题头脑风暴，"
            "生成 5 个有创意、有商业/社会价值的 idea。"
            "每个 idea 用一句话概括核心思路，并编号列出。"
        )),
        HumanMessage(content=f"主题：{state['topic']}"),
    ]
    response = llm.invoke(messages)
    return {"raw_ideas": response.content}


def evaluate_ideas(state: IdeaState) -> dict:
    """节点 2 —— 评估：对每个 idea 从多个维度打分"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位经验丰富的商业分析师。\n"
            "请对以下 idea 列表逐一评估，评估维度包括：\n"
            "  - 创新性 (1-10)\n"
            "  - 可行性 (1-10)\n"
            "  - 市场潜力 (1-10)\n"
            "  - 综合评分 (三项均分)\n"
            "请以表格形式输出评估结果，并在最后指出综合评分最高的 idea 编号。"
        )),
        HumanMessage(content=f"以下是待评估的 idea 列表：\n\n{state['raw_ideas']}"),
    ]
    response = llm.invoke(messages)
    return {"evaluation": response.content}


def refine_idea(state: IdeaState) -> dict:
    """节点 3 —— 精炼：深度完善最优 idea"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位产品策略专家。\n"
            "基于下方的评估结果，选取综合评分最高的 idea，\n"
            "并从以下方面深入展开：\n"
            "  1. 核心价值主张\n"
            "  2. 目标用户画像\n"
            "  3. 关键功能 (列出 3-5 个)\n"
            "  4. 初步商业模式\n"
            "  5. 可能的技术方案概述\n"
            "  6. 主要风险与应对策略\n"
            "请输出详细的精炼方案。"
        )),
        HumanMessage(content=(
            f"原始 idea 列表：\n{state['raw_ideas']}\n\n"
            f"评估结果：\n{state['evaluation']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"refined_idea": response.content}


def format_output(state: IdeaState) -> dict:
    """节点 4 —— 格式化：输出最终结构化方案"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位专业的方案撰写者。\n"
            "请将下方的精炼方案整理为一份清晰、专业的最终方案文档。\n"
            "要求：\n"
            "  - 使用 Markdown 格式\n"
            "  - 包含标题、摘要、正文各部分\n"
            "  - 语言精练、逻辑清晰\n"
            "  - 在文档末尾附上\"下一步行动建议\"(3 条)\n"
        )),
        HumanMessage(content=(
            f"主题：{state['topic']}\n\n"
            f"精炼方案：\n{state['refined_idea']}"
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

        START ──► generate ──► evaluate ──► refine ──► format ──► END
    """
    graph = StateGraph(IdeaState)

    # 添加节点
    graph.add_node("generate", generate_ideas)
    graph.add_node("evaluate", evaluate_ideas)
    graph.add_node("refine", refine_idea)
    graph.add_node("format", format_output)

    # 添加边 —— 线性流程
    graph.add_edge(START, "generate")
    graph.add_edge("generate", "evaluate")
    graph.add_edge("evaluate", "refine")
    graph.add_edge("refine", "format")
    graph.add_edge("format", END)

    return graph


# ──────────────────────────────────────────────
# 6. 编译并运行
# ──────────────────────────────────────────────

def run_idea_agent(topic: str) -> str:
    """
    运行 idea 生成 Agent。

    Args:
        topic: 用户输入的主题 / 领域描述

    Returns:
        最终的结构化方案（Markdown 文本）
    """
    graph = build_graph()
    app = graph.compile()

    # 初始化状态并执行
    initial_state: IdeaState = {
        "topic": topic,
        "raw_ideas": "",
        "evaluation": "",
        "refined_idea": "",
        "final_output": "",
    }

    result = app.invoke(initial_state)
    return result["final_output"]


# ──────────────────────────────────────────────
# 7. 入口
# ──────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  💡 Idea 生成 Agent (LangGraph)")
    print("=" * 60)

    user_topic = input("\n请输入你感兴趣的主题或领域：\n> ").strip()
    if not user_topic:
        user_topic = "利用 AI 技术改善城市交通"

    print(f"\n🚀 正在围绕「{user_topic}」生成创意方案，请稍候...\n")

    final = run_idea_agent(user_topic)

    print("\n" + "=" * 60)
    print("  📋 最终方案")
    print("=" * 60)
    print(final)
