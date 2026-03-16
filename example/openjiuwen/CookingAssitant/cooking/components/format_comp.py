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
    """节点 5 —— 格式化：输出最终精美菜谱文档"""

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
        messages = [SystemMessage(content='你是一位美食内容编辑。\n请将下方所有信息整合为一份精美实用的菜谱文档。\n\n格式要求（Markdown）：\n  - 标题：「今日菜单」+ 包含菜品名称\n  - 开头：一段温馨的导语（基于用户需求，如"冰箱大作战"风格）\n  - 「今日菜单概览」：列出 3 道菜及基本信息（类型、难度、耗时）\n  - 「采购清单」：如果需要额外采购，统一列出（去重合并）\n  - 每道菜独立一节：\n    - 菜名作为二级标题\n    - 食材清单（表格形式）\n    - 准备工作\n    - 分步骤做法（编号，关键处加粗）\n    - 小窍门（用 💡 标记）\n    - 常见翻车提醒（用 ⚠️ 标记）\n  - 「营养搭配」：简要点评\n  - 「摆盘灵感」：简洁的摆盘建议\n  - 末尾：一句温馨鼓励（如"开火吧，大厨！"风格）\n\n语言要亲切有趣，让做饭变成一件开心的事！'), UserMessage(content=f'用户说：{session.get_global_state("user_input")}\n\n做菜需求：\n{session.get_global_state("cooking_needs")}\n\n推荐菜品：\n{session.get_global_state("dish_list")}\n\n详细菜谱：\n{session.get_global_state("recipes")}\n\n烹饪技巧：\n{session.get_global_state("cooking_tips")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"final_output": response.content})
        return {'final_output': response.content}