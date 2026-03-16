# LG2Jiuwen 迁移报告

**生成时间**: 2026-02-12 16:59:56

## 概览

- **Agent 名称**: Restaurant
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
| parse | ParseComp | messages, user_input | dining_needs, response | rule |
| recommend | RecommendComp | dining_needs, messages, user_input | response, candidates | rule |
| detail | DetailComp | candidates, messages | response, details | rule |
| rank | RankComp | dining_needs, messages, details | response, ranked | rule |
| format | FormatComp | messages, details, dining_needs, ranked, user_input | final_output, response | rule |

## 边详情

| 源节点 | 目标节点 | 类型 |
|--------|----------|------|
| start | parse | 普通 |
| parse | recommend | 普通 |
| recommend | detail | 普通 |
| detail | rank | 普通 |
| rank | format | 普通 |
| format | end | 普通 |

## 生成的代码文件

- `../example/openjiuwen/RecRestaurant/restaurant/__init__.py`
- `../example/openjiuwen/RecRestaurant/restaurant/config.py`
- `../example/openjiuwen/RecRestaurant/restaurant/components/__init__.py`
- `../example/openjiuwen/RecRestaurant/restaurant/components/parse_comp.py`
- `../example/openjiuwen/RecRestaurant/restaurant/components/recommend_comp.py`
- `../example/openjiuwen/RecRestaurant/restaurant/components/detail_comp.py`
- `../example/openjiuwen/RecRestaurant/restaurant/components/rank_comp.py`
- `../example/openjiuwen/RecRestaurant/restaurant/components/format_comp.py`
- `../example/openjiuwen/RecRestaurant/restaurant/routers.py`
- `../example/openjiuwen/RecRestaurant/restaurant/workflow.py`
- `../example/openjiuwen/RecRestaurant/restaurant/main.py`
- `../example/openjiuwen/RecRestaurant/restaurant_ir.json`

## 复制的资源文件

共复制 3 个资源文件到 `resources/` 目录：

- `config.yaml`
- `README.md`
- `requirements.txt`

---
*由 LG2Jiuwen 自动生成*