"""
generate 组件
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


class GenerateComp(WorkflowComponent, ComponentExecutable):
    """节点 1 —— 头脑风暴：围绕主题生成多个 idea"""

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
        raw_ideas = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位极具创造力的创新顾问。用户会给你一个主题或领域，请围绕该主题头脑风暴，生成 5 个有创意、有商业/社会价值的 idea。每个 idea 用一句话概括核心思路，并编号列出。'), UserMessage(content=f'主题：{session.get_global_state("topic")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"raw_ideas": response.content})
        return {'raw_ideas': response.content}