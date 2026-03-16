# LG2Jiuwen 迁移报告

**生成时间**: 2026-02-12 16:54:49

## 概览

- **Agent 名称**: Policy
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
| extract | ExtractComp | messages, user_input | key_points, response | rule |
| interpret | InterpretComp | messages, key_points, user_input | interpretation, response | rule |
| impact | ImpactComp | messages, key_points, interpretation | impact_analysis, response | rule |
| opportunity | OpportunityComp | impact_analysis, messages, key_points | opportunities, response | rule |
| format | FormatComp | impact_analysis, messages, key_points, user_input, opportunities, interpretation | response, final_output | rule |

## 边详情

| 源节点 | 目标节点 | 类型 |
|--------|----------|------|
| start | extract | 普通 |
| extract | interpret | 普通 |
| interpret | impact | 普通 |
| impact | opportunity | 普通 |
| opportunity | format | 普通 |
| format | end | 普通 |

## 生成的代码文件

- `../example/openjiuwen/InfoGap/policy/__init__.py`
- `../example/openjiuwen/InfoGap/policy/config.py`
- `../example/openjiuwen/InfoGap/policy/components/__init__.py`
- `../example/openjiuwen/InfoGap/policy/components/extract_comp.py`
- `../example/openjiuwen/InfoGap/policy/components/interpret_comp.py`
- `../example/openjiuwen/InfoGap/policy/components/impact_comp.py`
- `../example/openjiuwen/InfoGap/policy/components/opportunity_comp.py`
- `../example/openjiuwen/InfoGap/policy/components/format_comp.py`
- `../example/openjiuwen/InfoGap/policy/routers.py`
- `../example/openjiuwen/InfoGap/policy/workflow.py`
- `../example/openjiuwen/InfoGap/policy/main.py`
- `../example/openjiuwen/InfoGap/policy_ir.json`

## 复制的资源文件

共复制 3 个资源文件到 `resources/` 目录：

- `config.yaml`
- `README.md`
- `requirements.txt`

---
*由 LG2Jiuwen 自动生成*