# LG2Jiuwen 迁移报告

**生成时间**: 2026-02-12 16:38:32

## 概览

- **Agent 名称**: Cooking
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
| parse | ParseComp | messages, user_input | response, cooking_needs | rule |
| recommend | RecommendComp | messages, user_input, cooking_needs | response, dish_list | rule |
| recipe | RecipeComp | messages, cooking_needs, dish_list | response, recipes | rule |
| tips | TipsComp | messages, dish_list, recipes | response, cooking_tips | rule |
| format | FormatComp | cooking_needs, recipes, messages, user_input, dish_list, cooking_tips | response, final_output | rule |

## 边详情

| 源节点 | 目标节点 | 类型 |
|--------|----------|------|
| start | parse | 普通 |
| parse | recommend | 普通 |
| recommend | recipe | 普通 |
| recipe | tips | 普通 |
| tips | format | 普通 |
| format | end | 普通 |

## 生成的代码文件

- `../example/openjiuwen/CookingAssitant/cooking/__init__.py`
- `../example/openjiuwen/CookingAssitant/cooking/config.py`
- `../example/openjiuwen/CookingAssitant/cooking/components/__init__.py`
- `../example/openjiuwen/CookingAssitant/cooking/components/parse_comp.py`
- `../example/openjiuwen/CookingAssitant/cooking/components/recommend_comp.py`
- `../example/openjiuwen/CookingAssitant/cooking/components/recipe_comp.py`
- `../example/openjiuwen/CookingAssitant/cooking/components/tips_comp.py`
- `../example/openjiuwen/CookingAssitant/cooking/components/format_comp.py`
- `../example/openjiuwen/CookingAssitant/cooking/routers.py`
- `../example/openjiuwen/CookingAssitant/cooking/workflow.py`
- `../example/openjiuwen/CookingAssitant/cooking/main.py`
- `../example/openjiuwen/CookingAssitant/cooking_ir.json`

## 复制的资源文件

共复制 3 个资源文件到 `resources/` 目录：

- `config.yaml`
- `README.md`
- `requirements.txt`

---
*由 LG2Jiuwen 自动生成*