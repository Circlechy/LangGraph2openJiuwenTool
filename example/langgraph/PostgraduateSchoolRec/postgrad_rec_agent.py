"""
考研专业学校推荐 Agent —— 基于 LangGraph 基础能力（节点 / 边 / LLM 链接）
帮助考研学生根据自身条件，科学选择目标院校和专业。

工作流程:
  1. profile     — 分析学生背景画像（本科院校、专业、成绩、意向等）
  2. match       — 匹配推荐 5 所目标院校+专业（冲刺/稳妥/保底梯度）
  3. compare     — 多维度对比分析各院校（分数线、报录比、导师、就业等）
  4. plan        — 为首选院校生成备考规划建议
  5. format      — 输出结构化的择校报告

图结构:
  START ──► profile ──► match ──► compare ──► plan ──► format ──► END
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

class PostgradState(TypedDict):
    """在节点之间流转的共享状态"""
    user_input: str         # 用户原始输入（背景描述 + 考研意向）
    student_profile: str    # profile 节点产出的学生画像分析
    recommendations: str    # match 节点产出的院校专业推荐
    comparison: str         # compare 节点产出的多维度对比
    study_plan: str         # plan 节点产出的备考规划
    final_output: str       # format 节点产出的最终择校报告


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
    temperature = cfg.get("temperature", 0.4)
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

def analyze_profile(state: PostgradState) -> dict:
    """节点 1 —— 画像：分析学生背景与考研意向"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位资深考研规划师，拥有多年择校指导经验。\n"
            "用户会用自然语言描述自己的背景和考研意向。\n\n"
            "请从用户输入中提取并分析以下信息：\n"
            "  1. 本科院校层次（985 / 211 / 双一流 / 普通一本 / 二本 / 其他）\n"
            "  2. 本科专业\n"
            "  3. 学业成绩（GPA / 排名 / 四六级等）\n"
            "  4. 目标专业方向（是否跨考）\n"
            "  5. 地域偏好（城市 / 省份 / 不限）\n"
            "  6. 院校层次期望（985 / 211 / 双一流 / 不限）\n"
            "  7. 考研动机（学术深造 / 就业提升 / 转行 / 其他）\n"
            "  8. 备考状态（刚开始 / 已复习数月 / 二战等）\n"
            "  9. 自身优势与劣势\n"
            "  10. 其他特殊情况（科研经历、竞赛获奖、工作经验等）\n\n"
            "请以结构化方式输出。信息不足的维度请合理推断并标注。"
        )),
        HumanMessage(content=f"用户说：{state['user_input']}"),
    ]
    response = llm.invoke(messages)
    return {"student_profile": response.content}


def match_schools(state: PostgradState) -> dict:
    """节点 2 —— 匹配：推荐目标院校+专业（梯度分布）"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位熟悉全国研究生招生情况的择校专家。\n"
            "基于下方的学生画像，推荐 5 所目标院校及对应专业。\n\n"
            "推荐要求：\n"
            "  - 按梯度分布：冲刺（1-2 所）、稳妥（2 所）、保底（1 所）\n"
            "  - 每所院校给出：\n"
            "    1. 院校名称 + 所在城市\n"
            "    2. 推荐专业（学硕/专硕）+ 所属学院\n"
            "    3. 该专业的学科评估等级（如 A+/A/B+ 等）\n"
            "    4. 近年大致分数线范围\n"
            "    5. 推荐理由（2-3 句话）\n"
            "    6. 梯度标签（冲刺⭐ / 稳妥✅ / 保底🛡️）\n\n"
            "确保推荐的院校和专业是真实存在的，信息尽量准确。\n"
            "用编号列表输出。"
        )),
        HumanMessage(content=(
            f"用户原始输入：{state['user_input']}\n\n"
            f"学生画像：\n{state['student_profile']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"recommendations": response.content}


def compare_schools(state: PostgradState) -> dict:
    """节点 3 —— 对比：多维度详细对比各推荐院校"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位考研信息分析专家。\n"
            "请对下方推荐的 5 所院校进行多维度详细对比分析。\n\n"
            "对比维度：\n"
            "  1. 院校综合实力（全国排名、学科实力）\n"
            "  2. 报考难度（报录比、分数线趋势、复试差额比）\n"
            "  3. 初试科目（公共课 + 专业课，标注考数几/考哪些专业课）\n"
            "  4. 导师资源（知名导师、课题组科研方向）\n"
            "  5. 就业前景（毕业去向、薪资水平、地域就业优势）\n"
            "  6. 读研体验（学制、奖助学金、住宿条件、城市生活成本）\n"
            "  7. 竞争压力指数（综合以上因素给出 1-10 分）\n\n"
            "请以对比表格 + 文字点评的形式输出。\n"
            "最后给出综合推荐排名和简要推荐理由。"
        )),
        HumanMessage(content=(
            f"学生画像：\n{state['student_profile']}\n\n"
            f"推荐院校列表：\n{state['recommendations']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"comparison": response.content}


def make_study_plan(state: PostgradState) -> dict:
    """节点 4 —— 规划：为首选院校生成备考策略"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位经验丰富的考研备考规划师。\n"
            "基于下方的院校对比结果，选择综合推荐排名第一的院校，\n"
            "为学生制定一份针对性的备考规划建议。\n\n"
            "规划内容：\n"
            "  1. 【各科备考策略】\n"
            "     - 政治：推荐教材/网课 + 时间安排\n"
            "     - 英语（一/二）：各模块复习重点和方法\n"
            "     - 数学（如需要）：复习阶段划分和建议\n"
            "     - 专业课：参考书目、真题获取渠道、复习方法\n"
            "  2. 【时间线规划】\n"
            "     - 基础阶段（目标 + 任务）\n"
            "     - 强化阶段（目标 + 任务）\n"
            "     - 冲刺阶段（目标 + 任务）\n"
            "     - 考前阶段（目标 + 任务）\n"
            "  3. 【信息收集建议】\n"
            "     - 目标院校官方信息获取渠道\n"
            "     - 历年真题 / 大纲变动关注\n"
            "     - 学长学姐经验帖获取方式\n"
            "  4. 【心态与生活】\n"
            "     - 作息建议\n"
            "     - 心态调节方法\n"
            "     - 是否建议报班\n"
            "  5. 【复试提前准备】\n"
            "     - 简历/自我介绍准备\n"
            "     - 科研经历梳理\n"
            "     - 英语口语准备\n\n"
            "规划要切实可行，考虑学生的实际背景和时间。"
        )),
        HumanMessage(content=(
            f"学生画像：\n{state['student_profile']}\n\n"
            f"院校对比结果：\n{state['comparison']}"
        )),
    ]
    response = llm.invoke(messages)
    return {"study_plan": response.content}


def format_output(state: PostgradState) -> dict:
    """节点 5 —— 格式化：输出最终择校报告"""
    llm = get_llm()
    messages = [
        SystemMessage(content=(
            "你是一位专业的教育咨询报告编辑。\n"
            "请将下方所有分析内容整合为一份完整的考研择校报告。\n\n"
            "格式要求（Markdown）：\n"
            "  - 标题：「考研择校方案 —— 为你量身定制」\n"
            "  - 「个人画像」：简洁呈现学生背景要点\n"
            "  - 「择校推荐」：按梯度列出 5 所推荐院校，每所附简要理由\n"
            "  - 「对比分析」：核心维度对比表格 + 点评\n"
            "  - 「首选方案」：标明最推荐的院校+专业及推荐理由\n"
            "  - 「备考规划」：分科策略 + 时间线规划\n"
            "  - 「信息锦囊」：实用信息收集渠道和工具\n"
            "  - 「寄语」：一段温暖鼓励的结尾\n\n"
            "语言要求：\n"
            "  - 专业但亲切，像一位靠谱的学长在指导你\n"
            "  - 关键信息用加粗标注\n"
            "  - 适度使用 emoji 提升可读性\n"
            "  - 数据和结论要清晰明确"
        )),
        HumanMessage(content=(
            f"用户说：{state['user_input']}\n\n"
            f"学生画像：\n{state['student_profile']}\n\n"
            f"择校推荐：\n{state['recommendations']}\n\n"
            f"对比分析：\n{state['comparison']}\n\n"
            f"备考规划：\n{state['study_plan']}"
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

        START ──► profile ──► match ──► compare ──► plan ──► format ──► END
    """
    graph = StateGraph(PostgradState)

    # 添加节点
    graph.add_node("profile", analyze_profile)
    graph.add_node("match", match_schools)
    graph.add_node("compare", compare_schools)
    graph.add_node("plan", make_study_plan)
    graph.add_node("format", format_output)

    # 添加边 —— 线性流程
    graph.add_edge(START, "profile")
    graph.add_edge("profile", "match")
    graph.add_edge("match", "compare")
    graph.add_edge("compare", "plan")
    graph.add_edge("plan", "format")
    graph.add_edge("format", END)

    return graph


# ──────────────────────────────────────────────
# 6. 编译并运行
# ──────────────────────────────────────────────

def run_postgrad_agent(user_input: str) -> str:
    """
    运行考研择校推荐 Agent。

    Args:
        user_input: 用户的背景描述和考研意向

    Returns:
        最终的择校报告（Markdown 文本）
    """
    graph = build_graph()
    app = graph.compile()

    initial_state: PostgradState = {
        "user_input": user_input,
        "student_profile": "",
        "recommendations": "",
        "comparison": "",
        "study_plan": "",
        "final_output": "",
    }

    result = app.invoke(initial_state)
    return result["final_output"]


# ──────────────────────────────────────────────
# 7. 入口
# ──────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  🎓 考研专业学校推荐 Agent (LangGraph)")
    print("=" * 60)

    print("\n请描述你的背景和考研意向（支持多行输入，输入空行结束）：")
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
            "我是普通一本计算机科学与技术专业，大三，GPA 3.5/4.0，"
            "英语六级 520，想考计算机相关的研究生，希望去 985 或强势 211，"
            "偏好北京上海的学校，对人工智能方向比较感兴趣，"
            "目前刚开始准备，数学基础还可以。"
        )

    print(f"\n📚 正在为你分析并推荐院校，请稍候...\n")

    final = run_postgrad_agent(user_text)

    print("\n" + "=" * 60)
    print("  🎓 考研择校报告")
    print("=" * 60)
    print(final)
