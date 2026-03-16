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
    """节点 5 —— 格式化：输出最终择校报告"""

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
        final_output = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位专业的教育咨询报告编辑。\n请将下方所有分析内容整合为一份完整的考研择校报告。\n\n格式要求（Markdown）：\n  - 标题：「考研择校方案 —— 为你量身定制」\n  - 「个人画像」：简洁呈现学生背景要点\n  - 「择校推荐」：按梯度列出 5 所推荐院校，每所附简要理由\n  - 「对比分析」：核心维度对比表格 + 点评\n  - 「首选方案」：标明最推荐的院校+专业及推荐理由\n  - 「备考规划」：分科策略 + 时间线规划\n  - 「信息锦囊」：实用信息收集渠道和工具\n  - 「寄语」：一段温暖鼓励的结尾\n\n语言要求：\n  - 专业但亲切，像一位靠谱的学长在指导你\n  - 关键信息用加粗标注\n  - 适度使用 emoji 提升可读性\n  - 数据和结论要清晰明确'), UserMessage(content=f'用户说：{session.get_global_state("user_input")}\n\n学生画像：\n{session.get_global_state("student_profile")}\n\n择校推荐：\n{session.get_global_state("recommendations")}\n\n对比分析：\n{session.get_global_state("comparison")}\n\n备考规划：\n{session.get_global_state("study_plan")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"final_output": response.content})
        return {'final_output': response.content}