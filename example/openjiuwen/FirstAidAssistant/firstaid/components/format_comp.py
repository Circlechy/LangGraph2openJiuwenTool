"""
format 组件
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


class FormatComp(WorkflowComponent, ComponentExecutable):
    """节点 5 —— 格式化：输出最终结构化急救指南"""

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
        final_output = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位急救手册编辑。\n请将下方所有信息整合为一份清晰、实用的急救指南文档。\n\n格式要求（Markdown）：\n  - 标题：「急救指南」+ 具体伤病类型\n  - 【⚠️ 紧急程度】：用颜色标签标明（🔴/🟡/🟢）+ 是否需拨打 120\n  - 【🚨 立即行动】：最关键的 3-5 步应急措施（大字加粗，一目了然）\n  - 【🚫 绝对禁忌】：千万不能做的事\n  - 【📋 详细指导】：完整分步急救流程\n  - 【🧰 所需物品】：急救物品 + 替代方案\n  - 【🏥 就医建议】：是否就医、挂什么科、准备什么\n  - 【👀 后续观察】：观察要点 + 危险信号\n  - 【🏠 家庭护理】：日常护理 + 恢复建议\n  - 【🛡️ 预防措施】：避免复发 + 家庭急救箱建议\n  - 末尾：免责声明（本指南仅供参考，不替代专业医疗）\n\n语言要求：\n  - 关键操作步骤简短有力，加粗标注\n  - 紧急部分放在最前面，一打开就能看到\n  - 信息准确严谨，不模棱两可\n  - 适度使用 emoji 辅助快速识别各部分'), UserMessage(content=f'用户描述：{session.get_global_state("user_input")}\n\n伤情评估：\n{session.get_global_state("assessment")}\n\n应急措施：\n{session.get_global_state("immediate_actions")}\n\n详细指导：\n{session.get_global_state("detailed_guide")}\n\n后续建议：\n{session.get_global_state("aftercare_advice")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"final_output": response.content})
        return {'final_output': response.content}