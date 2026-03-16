# LG2Jiuwen 迁移报告

**生成时间**: 2026-02-12 16:48:38

## 概览

- **Agent 名称**: FilmRec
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
| analyze | AnalyzeComp | messages, user_input | response, preference | rule |
| recommend | RecommendComp | messages, preference, user_input | response, candidates | rule |
| enrich | EnrichComp | messages, candidates | response, enriched | rule |
| rank | RankComp | messages, enriched, preference | response, ranked | rule |
| format | FormatComp | messages, enriched, ranked, user_input, preference | response, final_output | rule |

## 边详情

| 源节点 | 目标节点 | 类型 |
|--------|----------|------|
| start | analyze | 普通 |
| analyze | recommend | 普通 |
| recommend | enrich | 普通 |
| enrich | rank | 普通 |
| rank | format | 普通 |
| format | end | 普通 |

## 生成的代码文件

- `../example/openjiuwen/film-rec/filmrec/__init__.py`
- `../example/openjiuwen/film-rec/filmrec/config.py`
- `../example/openjiuwen/film-rec/filmrec/components/__init__.py`
- `../example/openjiuwen/film-rec/filmrec/components/analyze_comp.py`
- `../example/openjiuwen/film-rec/filmrec/components/recommend_comp.py`
- `../example/openjiuwen/film-rec/filmrec/components/enrich_comp.py`
- `../example/openjiuwen/film-rec/filmrec/components/rank_comp.py`
- `../example/openjiuwen/film-rec/filmrec/components/format_comp.py`
- `../example/openjiuwen/film-rec/filmrec/routers.py`
- `../example/openjiuwen/film-rec/filmrec/workflow.py`
- `../example/openjiuwen/film-rec/filmrec/main.py`
- `../example/openjiuwen/film-rec/filmrec_ir.json`

## 复制的资源文件

共复制 3 个资源文件到 `resources/` 目录：

- `config.yaml`
- `README.md`
- `requirements.txt`

---
*由 LG2Jiuwen 自动生成*