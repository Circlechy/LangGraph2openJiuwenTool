"""
immediate 组件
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


class ImmediateComp(WorkflowComponent, ComponentExecutable):
    """节点 2 —— 应急：给出第一时间应急措施"""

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
        immediate_actions = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位急救行动指导专家。\n基于下方的伤情评估，给出第一时间（前 1-3 分钟）最关键的应急措施。\n\n要求：\n  1. 【立即行动】（最重要的 3-5 个步骤，按优先级排列）\n     - 每步用一句简短有力的指令（如"用力按压伤口止血"）\n     - 标注每步的关键要点\n  2. 【绝对禁忌】（千万不能做的事，2-3 条）\n     - 明确说明为什么不能这样做\n  3. 【急救电话指引】\n     - 拨打 120 时需要告知的关键信息模板\n\n语言要简洁、指令清晰、一看就能执行。\n这是紧急场景，不需要解释原理，只需要明确的行动指令。'), UserMessage(content=f'紧急情况描述：{session.get_global_state("user_input")}\n\n伤情评估：\n{session.get_global_state("assessment")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"immediate_actions": response.content})
        return {'immediate_actions': response.content}