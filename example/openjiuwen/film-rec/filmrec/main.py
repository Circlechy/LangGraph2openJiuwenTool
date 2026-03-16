"""
主入口
"""

import asyncio
import sys
import os

# 设置工作流超时时间（秒），默认 60s 对多 LLM 节点不够
os.environ.setdefault("WORKFLOW_EXECUTE_TIMEOUT", "300")

# 支持直接运行
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openjiuwen.core.workflow import create_workflow_session

from filmrec.workflow import build_filmrec_workflow


async def main():
    """主函数"""
    workflow = build_filmrec_workflow()
    session = create_workflow_session()

    # 示例输入
    inputs = {
        "user_input": '想看一部恐怖电影',
        "preference": '',
        "candidates": '',
        "enriched": '',
        "ranked": '',
        "final_output": ''
    }

    result = await workflow.invoke(inputs, session)
    print("执行结果:", result)


def run(inputs: dict) -> dict:
    """运行 Agent"""
    workflow = build_filmrec_workflow()
    session = create_workflow_session()
    return asyncio.run(workflow.invoke(inputs, session))


if __name__ == "__main__":
    asyncio.run(main())
