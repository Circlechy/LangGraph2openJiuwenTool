# LG2Jiuwen 迁移报告

**生成时间**: 2026-02-12 16:51:41

## 概览

- **Agent 名称**: FirstAid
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
| assess | AssessComp | user_input, messages | assessment, response | rule |
| immediate | ImmediateComp | messages, user_input, assessment | immediate_actions, response | rule |
| guide | GuideComp | immediate_actions, assessment, messages | detailed_guide, response | rule |
| aftercare | AftercareComp | immediate_actions, detailed_guide, assessment, messages | aftercare_advice, response | rule |
| format | FormatComp | messages, user_input, immediate_actions, detailed_guide, assessment, aftercare_advice | response, final_output | rule |

## 边详情

| 源节点 | 目标节点 | 类型 |
|--------|----------|------|
| start | assess | 普通 |
| assess | immediate | 普通 |
| immediate | guide | 普通 |
| guide | aftercare | 普通 |
| aftercare | format | 普通 |
| format | end | 普通 |

## 生成的代码文件

- `../example/openjiuwen/FirstAidAssistant/firstaid/__init__.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid/config.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid/components/__init__.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid/components/assess_comp.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid/components/immediate_comp.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid/components/guide_comp.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid/components/aftercare_comp.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid/components/format_comp.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid/routers.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid/workflow.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid/main.py`
- `../example/openjiuwen/FirstAidAssistant/firstaid_ir.json`

## 复制的资源文件

共复制 3 个资源文件到 `resources/` 目录：

- `config.yaml`
- `README.md`
- `requirements.txt`

---
*由 LG2Jiuwen 自动生成*