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
    """节点 5 —— 格式化：输出最终精美推荐清单"""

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
        messages = [SystemMessage(content='你是一位出色的美食内容编辑。\n请将下方所有信息整合为一份精美的餐馆推荐清单。\n\n格式要求（Markdown）：\n  - 标题：「今天吃什么？—— 为你精选的餐馆推荐」\n  - 开头：一段基于用户需求的个性化导语\n  - 「精选推荐」：按排序列出每家餐馆，包含：\n    名称、菜系、位置、人均、招牌菜、推荐理由\n  - 用 🥇🥈🥉 标记前三名\n  - 「点单参考」：前 3 名餐馆的推荐点单方案\n  - 「用餐小贴士」：\n    - 预约/排队建议\n    - 就餐高峰提醒\n    - 一个有趣的美食小知识或用餐礼仪\n  - 末尾：一句温馨的结语（如"祝用餐愉快"风格）\n\n语言生动有食欲感，让读者看完就想去吃！'), UserMessage(content=f'用户说：{session.get_global_state("user_input")}\n\n用餐需求：\n{session.get_global_state("dining_needs")}\n\n排序结果与点单建议：\n{session.get_global_state("ranked")}\n\n餐馆详情：\n{session.get_global_state("details")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"final_output": response.content})
        return {'final_output': response.content}