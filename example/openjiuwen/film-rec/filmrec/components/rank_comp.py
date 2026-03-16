"""
rank 组件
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


class RankComp(WorkflowComponent, ComponentExecutable):
    """节点 4 —— 排序打分：综合匹配度排序并给出推荐理由"""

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
        ranked = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位观影决策顾问。\n请根据用户的偏好和每部电影的详细信息，从以下维度综合打分：\n  - 偏好匹配度 (1-10)\n  - 口碑质量 (1-10)\n  - 观影体验 (1-10)\n  - 综合推荐指数 (三项均分)\n\n请以表格形式输出排序结果（综合推荐指数从高到低），\n并为排名第一的电影写一段 2-3 句的「为什么最推荐它」。'), UserMessage(content=f'用户偏好：\n{session.get_global_state("preference")}\n\n电影详细信息：\n{session.get_global_state("enriched")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"ranked": response.content})
        return {'ranked': response.content}