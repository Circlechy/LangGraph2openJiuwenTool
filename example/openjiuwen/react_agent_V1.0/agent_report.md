# LG2Jiuwen 迁移报告

**生成时间**: 2026-02-12 16:57:27

## 概览

- **Agent 名称**: Agent
- **节点数量**: 3
- **边数量**: 3
- **工具数量**: 2

## 转换统计

| 指标 | 数量 |
|------|------|
| 规则处理 | 3 |
| AI 处理 | 0 |
| 总节点数 | 3 |
| 总边数 | 3 |
| 总工具数 | 2 |

## 节点详情

| 节点名 | 类名 | 输入 | 输出 | 转换来源 |
|--------|------|------|------|----------|
| think | ThinkComp | input, loop_count | thought, tool_input, loop_count, selected_tool | rule |
| select_tool | SelectToolComp | tool_input, selected_tool | result | rule |
| judge | JudgeComp | result, input, selected_tool | reason, is_end | rule |

## 边详情

| 源节点 | 目标节点 | 类型 |
|--------|----------|------|
| think | select_tool | 普通 |
| select_tool | judge | 普通 |
| judge | (路由: judge_router) | 条件 |

## 工具详情

| 工具名 | 描述 |
|--------|------|
| calculator | 用于数学加减乘除计算 |
| weather | 按城市+自然语言日期查天气（使用心知天气API） |

## 生成的代码文件

- `../example/openjiuwen/react_agent_V1.0/agent/__init__.py`
- `../example/openjiuwen/react_agent_V1.0/agent/config.py`
- `../example/openjiuwen/react_agent_V1.0/agent/tools.py`
- `../example/openjiuwen/react_agent_V1.0/agent/components/__init__.py`
- `../example/openjiuwen/react_agent_V1.0/agent/components/think_comp.py`
- `../example/openjiuwen/react_agent_V1.0/agent/components/select_tool_comp.py`
- `../example/openjiuwen/react_agent_V1.0/agent/components/judge_comp.py`
- `../example/openjiuwen/react_agent_V1.0/agent/routers.py`
- `../example/openjiuwen/react_agent_V1.0/agent/workflow.py`
- `../example/openjiuwen/react_agent_V1.0/agent/main.py`
- `../example/openjiuwen/react_agent_V1.0/agent/utils/main.py`
- `../example/openjiuwen/react_agent_V1.0/agent/models/state.py`
- `../example/openjiuwen/react_agent_V1.0/agent/utils/router.py`
- `../example/openjiuwen/react_agent_V1.0/agent/utils/nodes.py`
- `../example/openjiuwen/react_agent_V1.0/agent_ir.json`

## 框架无关的依赖文件

自动识别并复制了 6 个框架无关的依赖文件：

| 源文件 | 目标路径 | 类型 | 导出 |
|--------|----------|------|------|
| main.py | utils/main.py | util | run |
| state.py | models/state.py | model | AgentState |
| router.py | utils/router.py | util | judge_router |
| tools/__init__.py | tools/__init__.py | other | - |
| nodes.py | utils/nodes.py | util | think_node, select_tool_node, judge_node |
| __init__.py | __init__.py | other | - |

---
*由 LG2Jiuwen 自动生成*