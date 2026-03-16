"""
parse 组件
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


class ParseComp(WorkflowComponent, ComponentExecutable):
    """节点 1 —— 需求解析：从用户输入中提取旅行关键信息"""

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
        parsed_needs = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位专业的旅行顾问。\n用户会用自然语言描述他们的短途旅行需求（可能包含出发地、时间、预算、同行人数、偏好等，也可能只是模糊的描述）。\n\n请从用户输入中提取以下关键信息：\n  1. 出发城市（若未提及，标注"未指定"）\n  2. 出行时间 / 天数（如：周末两天、三天小长假等）\n  3. 预算范围（如有提及）\n  4. 同行人员（独自、情侣、家庭、朋友等）\n  5. 偏好类型（自然风光、人文古迹、美食之旅、休闲度假、户外探险等）\n  6. 特殊需求 / 限制（如带老人小孩、不想太累、需要高铁直达等）\n  7. 季节 / 天气考量\n\n请以结构化方式输出解析结果。信息不足的维度请合理推断并标注。'), UserMessage(content=f'用户说：{session.get_global_state("user_input")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"parsed_needs": response.content})
        return {'parsed_needs': response.content}