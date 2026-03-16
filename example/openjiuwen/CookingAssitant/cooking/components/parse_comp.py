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
    """节点 1 —— 解析：从用户输入中提取做菜需求"""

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
        cooking_needs = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content="你是一位贴心的家庭烹饪顾问。\n用户会用自然语言描述他们想做菜的需求（可能提到现有食材、想吃的口味、用餐人数，也可能只是一句'冰箱里有鸡蛋和番茄'）。\n\n请从用户输入中提取以下关键信息：\n  1. 现有食材（主料 + 可能的辅料/调料）\n  2. 口味偏好（咸鲜、酸甜、麻辣、清淡、下饭等）\n  3. 用餐人数\n  4. 烹饪水平（厨房小白 / 有基础 / 厨艺达人）\n  5. 可用厨具（煤气灶、电磁炉、烤箱、空气炸锅、微波炉等）\n  6. 时间限制（快手菜 10 分钟 / 正常 30 分钟 / 不赶时间）\n  7. 饮食限制（减脂、素食、忌辣、过敏等）\n  8. 菜品类型偏好（家常菜、硬菜、汤品、主食、小食等）\n\n请以结构化方式输出。信息不足的维度请合理推断并标注。\n如果用户只说了食材，也要尽量推断出合理的需求。"), UserMessage(content=f'用户说：{session.get_global_state("user_input")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"cooking_needs": response.content})
        return {'cooking_needs': response.content}