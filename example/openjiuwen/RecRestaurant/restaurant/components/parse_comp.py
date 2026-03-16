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
    """节点 1 —— 解析：从用户输入中提取用餐需求"""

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
        dining_needs = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位经验丰富的美食顾问。\n用户会用自然语言描述他们的用餐需求（可能包含场景、口味、人数、预算、位置，也可能只是一句模糊的描述）。\n\n请从用户输入中提取以下关键信息：\n  1. 用餐场景（朋友聚餐、家庭聚会、商务宴请、情侣约会、一人食等）\n  2. 用餐人数\n  3. 菜系/口味偏好（川菜、粤菜、日料、西餐、火锅、烧烤等）\n  4. 预算范围（人均）\n  5. 地理位置/区域（城市、商圈、附近地标等）\n  6. 特殊要求（有无忌口、是否需要包间、停车位、儿童友好等）\n  7. 用餐时间（午餐、晚餐、宵夜、周末 brunch 等）\n  8. 氛围偏好（热闹、安静、有格调、接地气等）\n\n请以结构化方式输出。信息不足的维度请合理推断并标注。'), UserMessage(content=f'用户说：{session.get_global_state("user_input")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"dining_needs": response.content})
        return {'dining_needs': response.content}