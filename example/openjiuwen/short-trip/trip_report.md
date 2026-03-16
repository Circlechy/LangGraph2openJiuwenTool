# LG2Jiuwen 迁移报告

**生成时间**: 2026-02-12 17:00:17

## 概览

- **Agent 名称**: Trip
- **节点数量**: 5
- **边数量**: 6
- **工具数量**: 0

## 转换统计

| 指标 | 数量 |
|------|------|
| 规则处理 | 5 |
| AI 处理 | 0 |
| 总节点数 | 5 |
| 总边数 | 6 |
| 总工具数 | 0 |

## 节点详情

| 节点名 | 类名 | 输入 | 输出 | 转换来源 |
|--------|------|------|------|----------|
| parse | ParseComp | messages, user_input | response, parsed_needs | rule |
| suggest | SuggestComp | parsed_needs, messages, user_input | destinations, response | rule |
| plan | PlanComp | destinations, messages, parsed_needs | response, itinerary | rule |
| budget | BudgetComp | messages, itinerary, parsed_needs | budget_plan, response | rule |
| format | FormatComp | budget_plan, itinerary, user_input, parsed_needs, destinations, messages | response, final_output | rule |

## 边详情

| 源节点 | 目标节点 | 类型 |
|--------|----------|------|
| start | parse | 普通 |
| parse | suggest | 普通 |
| suggest | plan | 普通 |
| plan | budget | 普通 |
| budget | format | 普通 |
| format | end | 普通 |

## 生成的代码文件

- `../example/openjiuwen/short-trip/trip/__init__.py`
- `../example/openjiuwen/short-trip/trip/config.py`
- `../example/openjiuwen/short-trip/trip/components/__init__.py`
- `../example/openjiuwen/short-trip/trip/components/parse_comp.py`
- `../example/openjiuwen/short-trip/trip/components/suggest_comp.py`
- `../example/openjiuwen/short-trip/trip/components/plan_comp.py`
- `../example/openjiuwen/short-trip/trip/components/budget_comp.py`
- `../example/openjiuwen/short-trip/trip/components/format_comp.py`
- `../example/openjiuwen/short-trip/trip/routers.py`
- `../example/openjiuwen/short-trip/trip/workflow.py`
- `../example/openjiuwen/short-trip/trip/main.py`
- `../example/openjiuwen/short-trip/trip_ir.json`

## 复制的资源文件

共复制 3 个资源文件到 `resources/` 目录：

- `config.yaml`
- `README.md`
- `requirements.txt`

---
*由 LG2Jiuwen 自动生成*