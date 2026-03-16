"""
format 组件
"""

import os
from pathlib import Path
from typing import Any, TypedDict
import yaml

from openjiuwen.core.foundation.llm.schema.message import SystemMessage
from openjiuwen.core.foundation.llm.schema.message import UserMessage

from openjiuwen.core.workflow import WorkflowComponent, ComponentExecutable, Input, Output
from openjiuwen.core.workflow.components import Session
from openjiuwen.core.context_engine import ModelContext
from ..config import get_llm, MODEL_NAME


class FormatComp(WorkflowComponent, ComponentExecutable):
    """节点 5 —— 格式化：输出最终每日政策投资简报"""

    def __init__(self, llm=None):
        if llm:
            self._llm = llm
        else:
            self._llm = get_llm()
        self.model_name = MODEL_NAME

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
        # 初始化输出变量
        response = None
        final_output = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位专业的投研报告编辑。\n请将下方所有分析内容整合为一份结构化的每日政策投资简报。\n\n格式要求（Markdown）：\n  - 标题：「每日政策雷达」+ 日期占位符\n  - 「政策速览」：用 1-2 句话概括今日核心政策，标注重要程度星级（⭐~⭐⭐⭐⭐⭐）\n  - 「核心要点」：政策关键条款的精炼列表\n  - 「深度解读」：政策意图、信号、预期差分析\n  - 「影响地图」：用表格展示受益/受损行业及影响时间维度\n  - 「投资机会」：核心机会 + 风险预警，重点加粗\n  - 「操作建议」：短线/中线策略 + 仓位建议\n  - 「跟踪清单」：后续需关注的信号和事件\n  - 末尾：风险提示声明\n\n语言要求：\n  - 专业严谨，逻辑清晰\n  - 结论明确，不模棱两可\n  - 适度使用 emoji 提升可读性但不过度\n  - 关键结论用加粗标注'), UserMessage(content=f'政策原文/摘要：\n{session.get_global_state("user_input")}\n\n核心要点：\n{session.get_global_state("key_points")}\n\n深度解读：\n{session.get_global_state("interpretation")}\n\n影响分析：\n{session.get_global_state("impact_analysis")}\n\n投资机会与风险：\n{session.get_global_state("opportunities")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"final_output": response.content})
        return {'final_output': response.content}