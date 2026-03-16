"""
做菜助手 Agent —— 基于 LangGraph 基础能力（节点 / 边 / LLM 链接）
根据用户现有食材、口味偏好、烹饪水平等，推荐菜谱并给出详细做法。

工作流程:
  1. parse       — 解析用户需求（食材、口味、人数、厨艺水平、厨具等）
  2. recommend   — 推荐 3 道匹配菜品
  3. recipe      — 为每道菜生成详细菜谱（用量、步骤、火候、时间）
  4. tips        — 补充烹饪技巧、常见失误和摆盘建议
  5. format      — 输出精美的结构化菜谱文档

图结构:
  START ──► parse ──► recommend ──► recipe ──► tips ──► format ──► END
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

class CookingState(TypedDict):
    """在节点之间流转的共享状态"""
    user_input: str         # 用户原始输入（食材、需求描述）
    cooking_needs: str      # parse 节点产出的需求解析
    dish_list: str          # recommend 节点产出的推荐菜品列表
    recipes: str            # recipe 节点产出的详细菜谱
    cooking_tips: str       # tips 节点产出的烹饪技巧
    final_output: str       # format 节点产出的最终菜谱文档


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

def parse_needs(state: CookingState) -> dict:
    """节点 1 —— 解析：从用户输入中提取做菜需求"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位贴心的家庭烹饪顾问。\n"
            "用户会用自然语言描述他们想做菜的需求（可能提到现有食材、"
            "想吃的口味、用餐人数，也可能只是一句'冰箱里有鸡蛋和番茄'）。\n\n"
            "请从用户输入中提取以下关键信息：\n"
            "  1. 现有食材（主料 + 可能的辅料/调料）\n"
            "  2. 口味偏好（咸鲜、酸甜、麻辣、清淡、下饭等）\n"
            "  3. 用餐人数\n"
            "  4. 烹饪水平（厨房小白 / 有基础 / 厨艺达人）\n"
            "  5. 可用厨具（煤气灶、电磁炉、烤箱、空气炸锅、微波炉等）\n"
            "  6. 时间限制（快手菜 10 分钟 / 正常 30 分钟 / 不赶时间）\n"
            "  7. 饮食限制（减脂、素食、忌辣、过敏等）\n"
            "  8. 菜品类型偏好（家常菜、硬菜、汤品、主食、小食等）\n\n"
            "请以结构化方式输出。信息不足的维度请合理推断并标注。\n"
            "如果用户只说了食材，也要尽量推断出合理的需求。"
        )),
        HumanMessage(content=f"用户说：{state['user_input']}"),
    ]
    response = llm.invoke(messages)
    return {"cooking_needs": response.content}


def recommend_dishes(state: CookingState) -> dict:
    """节点 2 —— 推荐：基于需求推荐 3 道菜"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位创意家庭厨师。\n"
            "基于下方的做菜需求分析，推荐 3 道最合适的菜品。\n\n"
            "推荐要求：\n"
            "  - 3 道菜要有搭配感（如：一荤一素一汤，或两菜一主食）\n"
            "  - 尽量利用用户现有食材，少额外采购\n"
            "  - 符合用户的烹饪水平和时间限制\n"
            "  - 每道菜给出：\n"
            "    1. 菜名\n"
            "    2. 菜品类型（荤/素/汤/主食）\n"
            "    3. 难度（⭐~⭐⭐⭐⭐⭐）\n"
            "    4. 预计耗时\n"
            "    5. 一句话描述（为什么推荐这道）\n"
            "    6. 需要额外采购的食材（如有）\n\n"
            "用编号列表输出。"
        )),
        HumanMessage(content=(
            f"用户原始输入：{state['user_input']}\n\n"
            f"做菜需求分析：\n{state['cooking_needs']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"dish_list": response.content}


def generate_recipes(state: CookingState) -> dict:
    """节点 3 —— 菜谱：为每道菜生成详细做法"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位手把手教学的烹饪老师。\n"
            "请为下方推荐的每道菜生成详细菜谱。\n\n"
            "每道菜的菜谱需包含：\n"
            "  1. 【食材清单】\n"
            "     - 主料（标注精确用量，如\"鸡蛋 3 个\"\"番茄 2 个约 300g\"）\n"
            "     - 辅料/调料（标注用量，如\"生抽 1 汤匙\"\"盐 1/2 茶匙\"）\n"
            "  2. 【准备工作】\n"
            "     - 食材的清洗、切配方式（切片/切丁/切丝，多大多厚）\n"
            "     - 需要提前腌制/泡发的步骤\n"
            "  3. 【烹饪步骤】\n"
            "     - 分步骤详细说明（编号列出）\n"
            "     - 每步标注火候（大火/中火/小火）\n"
            "     - 每步标注大致时间\n"
            "     - 关键节点的状态描述（如\"翻炒至鸡蛋凝固\"\"煮至汤汁浓稠\"）\n"
            "  4. 【装盘】\n"
            "     - 盛盘方式建议\n\n"
            "语言要通俗易懂，让厨房新手也能跟着做。\n"
            "用量尽量用家庭常用度量（汤匙、茶匙、碗、杯等）。"
        )),
        HumanMessage(content=(
            f"用户烹饪水平与需求：\n{state['cooking_needs']}\n\n"
            f"推荐菜品列表：\n{state['dish_list']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"recipes": response.content}


def add_cooking_tips(state: CookingState) -> dict:
    """节点 4 —— 技巧：补充烹饪窍门与常见失误"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位厨艺精湛的美食博主。\n"
            "请针对上述菜品，补充以下实用内容：\n\n"
            "  1. 【烹饪小窍门】（每道菜 2-3 个）\n"
            "     - 让菜品口感/味道更好的关键技巧\n"
            "     - 食材处理的小秘诀\n"
            "  2. 【常见翻车与补救】（每道菜 1-2 个）\n"
            "     - 新手最容易犯的错误\n"
            "     - 翻车了怎么补救\n"
            "  3. 【食材替换方案】\n"
            "     - 缺少某些食材时的替代选项\n"
            "  4. 【营养小贴士】\n"
            "     - 这几道菜的营养搭配点评\n"
            "     - 适合哪些人群\n"
            "  5. 【摆盘建议】\n"
            "     - 简单易操作的摆盘技巧，让家常菜也有颜值\n\n"
            "内容要实用接地气，像朋友在厨房旁边指导你。"
        )),
        HumanMessage(content=(
            f"菜品列表：\n{state['dish_list']}\n\n"
            f"详细菜谱：\n{state['recipes']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"cooking_tips": response.content}


def format_output(state: CookingState) -> dict:
    """节点 5 —— 格式化：输出最终精美菜谱文档"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位美食内容编辑。\n"
            "请将下方所有信息整合为一份精美实用的菜谱文档。\n\n"
            "格式要求（Markdown）：\n"
            "  - 标题：「今日菜单」+ 包含菜品名称\n"
            "  - 开头：一段温馨的导语（基于用户需求，如\"冰箱大作战\"风格）\n"
            "  - 「今日菜单概览」：列出 3 道菜及基本信息（类型、难度、耗时）\n"
            "  - 「采购清单」：如果需要额外采购，统一列出（去重合并）\n"
            "  - 每道菜独立一节：\n"
            "    - 菜名作为二级标题\n"
            "    - 食材清单（表格形式）\n"
            "    - 准备工作\n"
            "    - 分步骤做法（编号，关键处加粗）\n"
            "    - 小窍门（用 💡 标记）\n"
            "    - 常见翻车提醒（用 ⚠️ 标记）\n"
            "  - 「营养搭配」：简要点评\n"
            "  - 「摆盘灵感」：简洁的摆盘建议\n"
            "  - 末尾：一句温馨鼓励（如\"开火吧，大厨！\"风格）\n\n"
            "语言要亲切有趣，让做饭变成一件开心的事！"
        )),
        HumanMessage(content=(
            f"用户说：{state['user_input']}\n\n"
            f"做菜需求：\n{state['cooking_needs']}\n\n"
            f"推荐菜品：\n{state['dish_list']}\n\n"
            f"详细菜谱：\n{state['recipes']}\n\n"
            f"烹饪技巧：\n{state['cooking_tips']}"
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

        START ──► parse ──► recommend ──► recipe ──► tips ──► format ──► END
    """
    graph = StateGraph(CookingState)

    # 添加节点
    graph.add_node("parse", parse_needs)
    graph.add_node("recommend", recommend_dishes)
    graph.add_node("recipe", generate_recipes)
    graph.add_node("tips", add_cooking_tips)
    graph.add_node("format", format_output)

    # 添加边 —— 线性流程
    graph.add_edge(START, "parse")
    graph.add_edge("parse", "recommend")
    graph.add_edge("recommend", "recipe")
    graph.add_edge("recipe", "tips")
    graph.add_edge("tips", "format")
    graph.add_edge("format", END)

    return graph


# ──────────────────────────────────────────────
# 6. 编译并运行
# ──────────────────────────────────────────────

def run_cooking_agent(user_input: str) -> str:
    """
    运行做菜助手 Agent。

    Args:
        user_input: 用户的做菜需求描述

    Returns:
        最终的菜谱文档（Markdown 文本）
    """
    graph = build_graph()
    app = graph.compile()

    initial_state: CookingState = {
        "user_input": user_input,
        "cooking_needs": "",
        "dish_list": "",
        "recipes": "",
        "cooking_tips": "",
        "final_output": "",
    }

    result = app.invoke(initial_state)
    return result["final_output"]


# ──────────────────────────────────────────────
# 7. 入口
# ──────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  🍳 做菜助手 Agent (LangGraph)")
    print("=" * 60)

    user_text = input("\n请描述你想做什么菜（或告诉我冰箱里有什么）：\n> ").strip()
    if not user_text:
        user_text = "冰箱里有鸡蛋、番茄、豆腐、葱姜蒜，想做两菜一汤，家常口味，厨艺一般"

    print(f"\n👨‍🍳 正在为你设计菜单和菜谱，请稍候...\n")

    final = run_cooking_agent(user_text)

    print("\n" + "=" * 60)
    print("  🍳 今日菜谱")
    print("=" * 60)
    print(final)
