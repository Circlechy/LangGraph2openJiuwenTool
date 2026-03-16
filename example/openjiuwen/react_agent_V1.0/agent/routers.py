"""
路由函数
"""

from openjiuwen.core.workflow.components import Session
from .config import MAX_LOOPS

def judge_router(session: Session) -> str:
    """路由函数：根据 judge 的输出决定下一个节点"""
    if session.get_global_state('judge.is_end'):
        return 'end'
    if (session.get_global_state('loop_count') or 0) >= MAX_LOOPS:
        print(f'达到最大循环次数 {MAX_LOOPS}，强制结束')
        return 'end'
    return 'think'
