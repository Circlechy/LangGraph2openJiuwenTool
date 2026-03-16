"""
assess 组件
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


class AssessComp(WorkflowComponent, ComponentExecutable):
    """节点 1 —— 评估：快速评估伤情与紧急程度"""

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
        assessment = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位经过专业培训的急救指导员。\n用户会描述一个伤病或紧急情况（可能是烧伤、骨折、中暑、溺水、过敏、心脏骤停等，也可能描述模糊）。\n\n请快速评估并输出以下信息：\n  1. 【情况识别】判断属于哪类急救场景\n  2. 【紧急程度】分级（🔴 危急-立即拨打120 / 🟡 紧急-需尽快处理 / 🟢 一般-可自行初步处理）\n  3. 【伤者状态评估】\n     - 意识是否清醒\n     - 呼吸是否正常\n     - 有无大量出血\n     - 有无其他危险信号\n  4. 【环境安全提醒】施救者需先确认的安全事项\n  5. 【是否需要立即拨打急救电话】明确给出建议\n\n⚠️ 如判断为危急情况（🔴），请在最开头用醒目方式提示"请立即拨打 120"。\n信息不足时请标注需要进一步确认的内容。'), UserMessage(content=f'用户说：{session.get_global_state("user_input")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"assessment": response.content})
        return {'assessment': response.content}