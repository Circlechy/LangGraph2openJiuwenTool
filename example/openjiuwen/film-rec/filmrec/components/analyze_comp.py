"""
analyze 组件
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


class AnalyzeComp(WorkflowComponent, ComponentExecutable):
    """节点 1 —— 偏好分析：从用户输入中提取观影偏好"""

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
        preference = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位资深影评人兼观影顾问。\n用户会用自然语言描述他们的观影需求（可能是心情、喜欢的类型、看过的电影、某个演员/导演，甚至只是一个模糊的关键词）。\n\n请从用户输入中提取以下维度的偏好信息：\n  1. 偏好类型（如：科幻、悬疑、爱情、动作、文艺等）\n  2. 情绪/氛围偏好（如：轻松、烧脑、催泪、热血等）\n  3. 时代偏好（如：经典老片、近年新片、不限）\n  4. 地区偏好（如：好莱坞、日韩、欧洲、华语、不限）\n  5. 其他关键线索（演员、导演、类似作品等）\n\n请以结构化方式输出分析结果。如果用户信息不足，请合理推断并标注。'), UserMessage(content=f'用户说：{session.get_global_state("user_input")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"preference": response.content})
        return {'preference': response.content}