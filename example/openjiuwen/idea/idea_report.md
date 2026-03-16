# LG2Jiuwen 迁移报告

**生成时间**: 2026-02-12 16:54:02

## 概览

- **Agent 名称**: Idea
- **节点数量**: 4
- **边数量**: 5
- **工具数量**: 0

## 转换统计

| 指标 | 数量 |
|------|------|
| 规则处理 | 4 |
| AI 处理 | 0 |
| 总节点数 | 4 |
| 总边数 | 5 |
| 总工具数 | 0 |

## 节点详情

| 节点名 | 类名 | 输入 | 输出 | 转换来源 |
|--------|------|------|------|----------|
| generate | GenerateComp | messages, topic | response, raw_ideas | rule |
| evaluate | EvaluateComp | messages, raw_ideas | evaluation, response | rule |
| refine | RefineComp | evaluation, messages, raw_ideas | response, refined_idea | rule |
| format | FormatComp | messages, topic, refined_idea | final_output, response | rule |

## 边详情

| 源节点 | 目标节点 | 类型 |
|--------|----------|------|
| start | generate | 普通 |
| generate | evaluate | 普通 |
| evaluate | refine | 普通 |
| refine | format | 普通 |
| format | end | 普通 |

## 生成的代码文件

- `../example/openjiuwen/idea/idea/__init__.py`
- `../example/openjiuwen/idea/idea/config.py`
- `../example/openjiuwen/idea/idea/components/__init__.py`
- `../example/openjiuwen/idea/idea/components/generate_comp.py`
- `../example/openjiuwen/idea/idea/components/evaluate_comp.py`
- `../example/openjiuwen/idea/idea/components/refine_comp.py`
- `../example/openjiuwen/idea/idea/components/format_comp.py`
- `../example/openjiuwen/idea/idea/routers.py`
- `../example/openjiuwen/idea/idea/workflow.py`
- `../example/openjiuwen/idea/idea/main.py`
- `../example/openjiuwen/idea/idea_ir.json`

## 复制的资源文件

共复制 3 个资源文件到 `resources/` 目录：

- `config.yaml`
- `README.md`
- `requirements.txt`

---
*由 LG2Jiuwen 自动生成*