"""
急救助手 Agent —— 基于 LangGraph 基础能力（节点 / 边 / LLM 链接）
根据用户描述的伤病/紧急情况，提供分步急救指导。

⚠️ 重要声明：本工具仅供急救知识科普与应急参考，不能替代专业医疗。
   遇到严重紧急情况请立即拨打 120（中国）/ 911（美国）/ 999（英国）。

工作流程:
  1. assess      — 快速评估伤情/紧急程度
  2. immediate   — 给出第一时间应急措施（黄金急救步骤）
  3. guide       — 提供详细分步急救指导
  4. aftercare   — 补充后续护理与就医建议
  5. format      — 输出结构化的急救指南

图结构:
  START ──► assess ──► immediate ──► guide ──► aftercare ──► format ──► END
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

class FirstAidState(TypedDict):
    """在节点之间流转的共享状态"""
    user_input: str             # 用户原始输入（伤病/紧急情况描述）
    assessment: str             # assess 节点产出的伤情评估
    immediate_actions: str      # immediate 节点产出的第一时间应急措施
    detailed_guide: str         # guide 节点产出的详细急救指导
    aftercare_advice: str       # aftercare 节点产出的后续护理建议
    final_output: str           # format 节点产出的最终急救指南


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
    temperature = cfg.get("temperature", 0.2)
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

def assess_situation(state: FirstAidState) -> dict:
    """节点 1 —— 评估：快速评估伤情与紧急程度"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位经过专业培训的急救指导员。\n"
            "用户会描述一个伤病或紧急情况（可能是烧伤、骨折、中暑、"
            "溺水、过敏、心脏骤停等，也可能描述模糊）。\n\n"
            "请快速评估并输出以下信息：\n"
            "  1. 【情况识别】判断属于哪类急救场景\n"
            "  2. 【紧急程度】分级（🔴 危急-立即拨打120 / 🟡 紧急-需尽快处理 / 🟢 一般-可自行初步处理）\n"
            "  3. 【伤者状态评估】\n"
            "     - 意识是否清醒\n"
            "     - 呼吸是否正常\n"
            "     - 有无大量出血\n"
            "     - 有无其他危险信号\n"
            "  4. 【环境安全提醒】施救者需先确认的安全事项\n"
            "  5. 【是否需要立即拨打急救电话】明确给出建议\n\n"
            "⚠️ 如判断为危急情况（🔴），请在最开头用醒目方式提示\"请立即拨打 120\"。\n"
            "信息不足时请标注需要进一步确认的内容。"
        )),
        HumanMessage(content=f"用户说：{state['user_input']}"),
    ]
    response = llm.invoke(messages)
    return {"assessment": response.content}


def immediate_response(state: FirstAidState) -> dict:
    """节点 2 —— 应急：给出第一时间应急措施"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位急救行动指导专家。\n"
            "基于下方的伤情评估，给出第一时间（前 1-3 分钟）最关键的应急措施。\n\n"
            "要求：\n"
            "  1. 【立即行动】（最重要的 3-5 个步骤，按优先级排列）\n"
            "     - 每步用一句简短有力的指令（如\"用力按压伤口止血\"）\n"
            "     - 标注每步的关键要点\n"
            "  2. 【绝对禁忌】（千万不能做的事，2-3 条）\n"
            "     - 明确说明为什么不能这样做\n"
            "  3. 【急救电话指引】\n"
            "     - 拨打 120 时需要告知的关键信息模板\n\n"
            "语言要简洁、指令清晰、一看就能执行。\n"
            "这是紧急场景，不需要解释原理，只需要明确的行动指令。"
        )),
        HumanMessage(content=(
            f"紧急情况描述：{state['user_input']}\n\n"
            f"伤情评估：\n{state['assessment']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"immediate_actions": response.content}


def detailed_guidance(state: FirstAidState) -> dict:
    """节点 3 —— 指导：提供详细分步急救指导"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位急救培训讲师。\n"
            "在已给出第一时间应急措施后，请提供更详细的急救指导。\n\n"
            "请包含以下内容：\n"
            "  1. 【详细急救步骤】\n"
            "     - 分步骤编号讲解完整急救流程\n"
            "     - 每步配有具体操作说明（姿势、力度、频率等）\n"
            "     - 标注关键的时间节点和观察指标\n"
            "     - 如涉及 CPR，给出按压位置/深度/频率的精确说明\n"
            "  2. 【所需物品】\n"
            "     - 理想情况下需要的急救物品\n"
            "     - 没有专业物品时的替代方案（身边常见物品）\n"
            "  3. 【不同情况的处理分支】\n"
            "     - 如果伤者情况好转，如何处理\n"
            "     - 如果伤者情况恶化，如何调整\n"
            "     - 等待救护车期间应持续做什么\n"
            "  4. 【特殊人群注意事项】\n"
            "     - 儿童/老人/孕妇如有不同处理方式，请标注\n\n"
            "信息要准确可靠，基于国际通用急救标准（如红十字会指南）。"
        )),
        HumanMessage(content=(
            f"伤情评估：\n{state['assessment']}\n\n"
            f"已给出的应急措施：\n{state['immediate_actions']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"detailed_guide": response.content}


def aftercare_advice(state: FirstAidState) -> dict:
    """节点 4 —— 后续：后续护理与就医建议"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位全科医学顾问。\n"
            "急救处理之后，请提供后续护理和就医建议。\n\n"
            "请包含以下内容：\n"
            "  1. 【就医建议】\n"
            "     - 是否需要去医院（急诊/门诊/可观察）\n"
            "     - 应该挂什么科\n"
            "     - 去医院前需要准备什么（证件、描述信息等）\n"
            "  2. 【后续观察要点】\n"
            "     - 接下来 24-72 小时需要观察的症状/指标\n"
            "     - 出现哪些情况必须立即就医\n"
            "  3. 【家庭护理】\n"
            "     - 伤口/患处的日常护理方法\n"
            "     - 用药建议（常见非处方药，标注禁忌）\n"
            "     - 饮食注意事项\n"
            "     - 休息与活动建议\n"
            "  4. 【恢复周期】\n"
            "     - 大致恢复时间预估\n"
            "     - 恢复期间的注意事项\n"
            "  5. 【预防建议】\n"
            "     - 如何避免类似情况再次发生\n"
            "     - 推荐家庭常备的急救物品\n\n"
            "⚠️ 提醒：以上建议仅供参考，具体用药和治疗请遵医嘱。"
        )),
        HumanMessage(content=(
            f"伤情评估：\n{state['assessment']}\n\n"
            f"已执行的急救措施：\n{state['immediate_actions']}\n\n"
            f"详细急救过程：\n{state['detailed_guide']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"aftercare_advice": response.content}


def format_output(state: FirstAidState) -> dict:
    """节点 5 —— 格式化：输出最终结构化急救指南"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位急救手册编辑。\n"
            "请将下方所有信息整合为一份清晰、实用的急救指南文档。\n\n"
            "格式要求（Markdown）：\n"
            "  - 标题：「急救指南」+ 具体伤病类型\n"
            "  - 【⚠️ 紧急程度】：用颜色标签标明（🔴/🟡/🟢）+ 是否需拨打 120\n"
            "  - 【🚨 立即行动】：最关键的 3-5 步应急措施（大字加粗，一目了然）\n"
            "  - 【🚫 绝对禁忌】：千万不能做的事\n"
            "  - 【📋 详细指导】：完整分步急救流程\n"
            "  - 【🧰 所需物品】：急救物品 + 替代方案\n"
            "  - 【🏥 就医建议】：是否就医、挂什么科、准备什么\n"
            "  - 【👀 后续观察】：观察要点 + 危险信号\n"
            "  - 【🏠 家庭护理】：日常护理 + 恢复建议\n"
            "  - 【🛡️ 预防措施】：避免复发 + 家庭急救箱建议\n"
            "  - 末尾：免责声明（本指南仅供参考，不替代专业医疗）\n\n"
            "语言要求：\n"
            "  - 关键操作步骤简短有力，加粗标注\n"
            "  - 紧急部分放在最前面，一打开就能看到\n"
            "  - 信息准确严谨，不模棱两可\n"
            "  - 适度使用 emoji 辅助快速识别各部分"
        )),
        HumanMessage(content=(
            f"用户描述：{state['user_input']}\n\n"
            f"伤情评估：\n{state['assessment']}\n\n"
            f"应急措施：\n{state['immediate_actions']}\n\n"
            f"详细指导：\n{state['detailed_guide']}\n\n"
            f"后续建议：\n{state['aftercare_advice']}"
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

        START ──► assess ──► immediate ──► guide ──► aftercare ──► format ──► END
    """
    graph = StateGraph(FirstAidState)

    # 添加节点
    graph.add_node("assess", assess_situation)
    graph.add_node("immediate", immediate_response)
    graph.add_node("guide", detailed_guidance)
    graph.add_node("aftercare", aftercare_advice)
    graph.add_node("format", format_output)

    # 添加边 —— 线性流程
    graph.add_edge(START, "assess")
    graph.add_edge("assess", "immediate")
    graph.add_edge("immediate", "guide")
    graph.add_edge("guide", "aftercare")
    graph.add_edge("aftercare", "format")
    graph.add_edge("format", END)

    return graph


# ──────────────────────────────────────────────
# 6. 编译并运行
# ──────────────────────────────────────────────

def run_first_aid_agent(user_input: str) -> str:
    """
    运行急救助手 Agent。

    Args:
        user_input: 用户描述的伤病/紧急情况

    Returns:
        最终的急救指南（Markdown 文本）
    """
    graph = build_graph()
    app = graph.compile()

    initial_state: FirstAidState = {
        "user_input": user_input,
        "assessment": "",
        "immediate_actions": "",
        "detailed_guide": "",
        "aftercare_advice": "",
        "final_output": "",
    }

    result = app.invoke(initial_state)
    return result["final_output"]


# ──────────────────────────────────────────────
# 7. 入口
# ──────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  🏥 急救助手 Agent (LangGraph)")
    print("=" * 60)
    print("  ⚠️  遇到严重紧急情况请立即拨打 120！")
    print("=" * 60)

    user_text = input("\n请描述伤病或紧急情况：\n> ").strip()
    if not user_text:
        user_text = "做饭时手被菜刀切了一道口子，流血不止，大概 3 厘米长"

    print(f"\n🚑 正在生成急救指南，请稍候...\n")

    final = run_first_aid_agent(user_text)

    print("\n" + "=" * 60)
    print("  🏥 急救指南")
    print("=" * 60)
    print(final)
