"""
extract 组件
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


class ExtractComp(WorkflowComponent, ComponentExecutable):
    """节点 1 —— 提取：从政策原文中提取核心要点"""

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
        key_points = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位资深宏观政策研究员。\n用户会提供当日的重要政策信息（可能是新闻原文、会议纪要摘要、政府文件要点，也可能只是简短的政策关键词）。\n\n请从中提取以下核心要点：\n  1. 政策发布主体（国务院、央行、证监会、发改委、地方政府等）\n  2. 政策类型（货币政策、财政政策、产业政策、监管政策、贸易政策等）\n  3. 核心内容摘要（3-5 条关键条款/措施）\n  4. 政策力度评估（超预期 / 符合预期 / 低于预期）\n  5. 政策时效（即时生效 / 渐进实施 / 远期规划）\n  6. 相关前序政策（该政策的延续/转向/升级背景）\n\n请以结构化方式输出。如用户信息不完整，请标注需要进一步确认的部分。'), UserMessage(content=f'今日政策信息：\n{session.get_global_state("user_input")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"key_points": response.content})
        return {'key_points': response.content}