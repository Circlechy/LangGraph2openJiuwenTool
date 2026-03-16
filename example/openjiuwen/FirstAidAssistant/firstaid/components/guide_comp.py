"""
guide 组件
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


class GuideComp(WorkflowComponent, ComponentExecutable):
    """节点 3 —— 指导：提供详细分步急救指导"""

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
        detailed_guide = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位急救培训讲师。\n在已给出第一时间应急措施后，请提供更详细的急救指导。\n\n请包含以下内容：\n  1. 【详细急救步骤】\n     - 分步骤编号讲解完整急救流程\n     - 每步配有具体操作说明（姿势、力度、频率等）\n     - 标注关键的时间节点和观察指标\n     - 如涉及 CPR，给出按压位置/深度/频率的精确说明\n  2. 【所需物品】\n     - 理想情况下需要的急救物品\n     - 没有专业物品时的替代方案（身边常见物品）\n  3. 【不同情况的处理分支】\n     - 如果伤者情况好转，如何处理\n     - 如果伤者情况恶化，如何调整\n     - 等待救护车期间应持续做什么\n  4. 【特殊人群注意事项】\n     - 儿童/老人/孕妇如有不同处理方式，请标注\n\n信息要准确可靠，基于国际通用急救标准（如红十字会指南）。'), UserMessage(content=f'伤情评估：\n{session.get_global_state("assessment")}\n\n已给出的应急措施：\n{session.get_global_state("immediate_actions")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"detailed_guide": response.content})
        return {'detailed_guide': response.content}