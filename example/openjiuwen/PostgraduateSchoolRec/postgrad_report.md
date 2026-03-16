# LG2Jiuwen 迁移报告

**生成时间**: 2026-02-12 16:56:50

## 概览

- **Agent 名称**: Postgrad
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
| profile | ProfileComp | user_input, messages | student_profile, response | rule |
| match | MatchComp | user_input, student_profile, messages | recommendations, response | rule |
| compare | CompareComp | student_profile, recommendations, messages | response, comparison | rule |
| plan | PlanComp | student_profile, comparison, messages | response, study_plan | rule |
| format | FormatComp | user_input, comparison, messages, student_profile, study_plan, recommendations | final_output, response | rule |

## 边详情

| 源节点 | 目标节点 | 类型 |
|--------|----------|------|
| start | profile | 普通 |
| profile | match | 普通 |
| match | compare | 普通 |
| compare | plan | 普通 |
| plan | format | 普通 |
| format | end | 普通 |

## 生成的代码文件

- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/__init__.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/config.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/components/__init__.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/components/profile_comp.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/components/match_comp.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/components/compare_comp.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/components/plan_comp.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/components/format_comp.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/routers.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/workflow.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad/main.py`
- `../example/openjiuwen/PostgraduateSchoolRec/postgrad_ir.json`

## 复制的资源文件

共复制 3 个资源文件到 `resources/` 目录：

- `config.yaml`
- `README.md`
- `requirements.txt`

---
*由 LG2Jiuwen 自动生成*