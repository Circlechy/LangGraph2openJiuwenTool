# 短途旅游规划 Agent

基于 **LangGraph** 基础能力（节点、边、LLM 链接）构建的智能短途旅行规划 Agent。

## 工作流程

```
START ──► parse ──► suggest ──► plan ──► budget ──► format ──► END
```

| 节点 | 职责 |
|------|------|
| **parse** | 从用户自然语言中提取旅行关键信息（出发地、时间、预算、偏好等） |
| **suggest** | 推荐 3 个最匹配的短途目的地，含推荐理由和核心景点 |
| **plan** | 为最佳目的地生成按天拆分的详细行程，含交通、美食、住宿 |
| **budget** | 估算费用明细（经济版 / 舒适版），附省钱技巧 |
| **format** | 整合输出精美的 Markdown 旅行方案文档 |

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
python short_trip_agent.py
```

程序启动后会提示输入旅行需求，随后自动完成
"需求解析 → 目的地推荐 → 行程规划 → 预算估算 → 格式化" 全流程，
最终输出一份包含行程、美食、预算、贴士的完整旅行方案。

## 输入示例

- "从上海出发，周末两天，和女朋友一起，预算 2000 左右，想去看看江南古镇"
- "北京出发，带孩子三天，想去海边玩"
- "成都周边自驾游，三天两晚，喜欢自然风光"
- "广州出发，一个人独自旅行，想去安静的地方放松两天"
- "杭州附近有什么适合老人的短途游？两天一晚"

## 项目结构

```
short-trip/
├── short_trip_agent.py   # Agent 主程序
├── config.yaml           # LLM 配置文件
├── requirements.txt      # Python 依赖
└── README.md             # 说明文档
```
