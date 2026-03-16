"""
select_tool 组件
"""

from openjiuwen.core.workflow import WorkflowComponent, ComponentExecutable, Input, Output
from openjiuwen.core.workflow.components import Session
from openjiuwen.core.context_engine import ModelContext
from ..tools import invoke_tool, tool_map


class SelectToolComp(WorkflowComponent, ComponentExecutable):
    """工具执行节点：根据选择调用对应工具"""

    def __init__(self):
        pass

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
        # 初始化输出变量
        result = None
        # 组件逻辑（转换来源: rule）
        selected_tool = inputs.get('selected_tool')
        tool_input = inputs.get('tool_input', '')
        if not selected_tool or selected_tool not in tool_map:
            return {'result': f'未知工具：{selected_tool}，可用工具：Calculator, Weather'}
        result = await invoke_tool(selected_tool, tool_input)
        return {'result': result}