"""
enrich 组件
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


class EnrichComp(WorkflowComponent, ComponentExecutable):
    """节点 3 —— 信息补充：为每部候选电影添加详细信息"""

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
        enriched = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位专业的电影资料编辑。\n请为下方的每部候选电影补充以下详细信息：\n  1. 一句话剧情简介（无剧透）\n  2. 核心看点 / 亮点（2-3 个）\n  3. 适合人群（什么心情/场景下观看最佳）\n  4. 豆瓣/IMDb 大致评分区间（凭你的知识给出）\n\n请保持编号与候选列表一致，输出结构清晰的详细信息。'), UserMessage(content=f'候选电影列表：\n{session.get_global_state("candidates")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"enriched": response.content})
        return {'enriched': response.content}