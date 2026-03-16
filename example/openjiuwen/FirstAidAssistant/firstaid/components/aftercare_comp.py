"""
aftercare 组件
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


class AftercareComp(WorkflowComponent, ComponentExecutable):
    """节点 4 —— 后续：后续护理与就医建议"""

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
        aftercare_advice = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位全科医学顾问。\n急救处理之后，请提供后续护理和就医建议。\n\n请包含以下内容：\n  1. 【就医建议】\n     - 是否需要去医院（急诊/门诊/可观察）\n     - 应该挂什么科\n     - 去医院前需要准备什么（证件、描述信息等）\n  2. 【后续观察要点】\n     - 接下来 24-72 小时需要观察的症状/指标\n     - 出现哪些情况必须立即就医\n  3. 【家庭护理】\n     - 伤口/患处的日常护理方法\n     - 用药建议（常见非处方药，标注禁忌）\n     - 饮食注意事项\n     - 休息与活动建议\n  4. 【恢复周期】\n     - 大致恢复时间预估\n     - 恢复期间的注意事项\n  5. 【预防建议】\n     - 如何避免类似情况再次发生\n     - 推荐家庭常备的急救物品\n\n⚠️ 提醒：以上建议仅供参考，具体用药和治疗请遵医嘱。'), UserMessage(content=f'伤情评估：\n{session.get_global_state("assessment")}\n\n已执行的急救措施：\n{session.get_global_state("immediate_actions")}\n\n详细急救过程：\n{session.get_global_state("detailed_guide")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"aftercare_advice": response.content})
        return {'aftercare_advice': response.content}