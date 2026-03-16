# 餐馆推荐 Agent

基于 **LangGraph** 基础能力（节点、边、LLM 链接）构建的智能餐馆推荐 Agent，根据用餐场景、口味、预算等需求精准推荐。

## 工作流程

```
START ──► parse ──► recommend ──► detail ──► rank ──► format ──► END
```

| 节点 | 职责 |
|------|------|
| **parse** | 解析用餐需求（场景、人数、口味、预算、位置、特殊要求等） |
| **recommend** | 推荐 5 家匹配餐馆，涵盖不同价位和风格 |
| **detail** | 补充招牌菜、环境、服务、排队情况、交通等详细信息 |
| **rank** | 综合评分排序，为前 3 名给出 2 人/4 人推荐点单方案 |
| **format** | 输出精美的 Markdown 推荐清单 |

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 设置环境变量

```bash
# 必须
export OPENAI_API_KEY="sk-xxx"

# 可选 —— 兼容第三方 API
export OPENAI_BASE_URL="https://your-api-base-url/v1"

# 可选 —— 指定模型，默认 gpt-4o-mini
export MODEL_NAME="gpt-4o-mini"
```

或者直接编辑 `config.yaml` 填入配置。

### 3. 运行

```bash
python restaurant_rec_agent.py
```

程序启动后会提示输入用餐需求，随后自动完成
"需求解析 → 餐馆推荐 → 详情补充 → 评分排序 → 清单生成" 全流程，
最终输出一份包含推荐排序、点单方案、用餐贴士的精美推荐清单。

## 输入示例

- "周末想和朋友 4 个人在北京三里屯附近吃饭，人均 150 左右，想吃点有氛围的"
- "今晚和女朋友约会，上海静安寺附近，想吃日料，预算不限"
- "公司团建 10 个人，成都市中心，要有包间，川菜或火锅都行"
- "一个人在杭州西湖边，想吃碗面或简餐，人均 50 以内"
- "家庭聚餐，有老人小孩，广州天河区，口味清淡一些"

## 项目结构

```
RecRestaurant/
├── restaurant_rec_agent.py   # Agent 主程序
├── config.yaml               # LLM 配置文件
├── requirements.txt          # Python 依赖
└── README.md                 # 说明文档
```
