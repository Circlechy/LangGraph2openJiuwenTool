"""
profile 组件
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


class ProfileComp(WorkflowComponent, ComponentExecutable):
    """节点 1 —— 画像：分析学生背景与考研意向"""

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
        student_profile = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位资深考研规划师，拥有多年择校指导经验。\n用户会用自然语言描述自己的背景和考研意向。\n\n请从用户输入中提取并分析以下信息：\n  1. 本科院校层次（985 / 211 / 双一流 / 普通一本 / 二本 / 其他）\n  2. 本科专业\n  3. 学业成绩（GPA / 排名 / 四六级等）\n  4. 目标专业方向（是否跨考）\n  5. 地域偏好（城市 / 省份 / 不限）\n  6. 院校层次期望（985 / 211 / 双一流 / 不限）\n  7. 考研动机（学术深造 / 就业提升 / 转行 / 其他）\n  8. 备考状态（刚开始 / 已复习数月 / 二战等）\n  9. 自身优势与劣势\n  10. 其他特殊情况（科研经历、竞赛获奖、工作经验等）\n\n请以结构化方式输出。信息不足的维度请合理推断并标注。'), UserMessage(content=f'用户说：{session.get_global_state("user_input")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"student_profile": response.content})
        return {'student_profile': response.content}