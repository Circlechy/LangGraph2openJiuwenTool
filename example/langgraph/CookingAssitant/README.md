# 做菜助手 Agent

基于 **LangGraph** 基础能力（节点、边、LLM 链接）构建的智能做菜助手，根据现有食材、口味偏好和厨艺水平推荐菜品并给出详细菜谱。

## 工作流程

```
START ──► parse ──► recommend ──► recipe ──► tips ──► format ──► END
```

| 节点 | 职责 |
|------|------|
| **parse** | 解析做菜需求（现有食材、口味、人数、厨艺水平、厨具、时间限制等） |
| **recommend** | 推荐 3 道搭配合理的菜品（荤素搭配，附难度和耗时） |
| **recipe** | 为每道菜生成详细菜谱（精确用量、分步骤做法、火候、时间） |
| **tips** | 补充烹饪窍门、常见翻车补救、食材替换、营养贴士、摆盘建议 |
| **format** | 输出精美的 Markdown 菜谱文档 |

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
python cooking_agent.py
```

程序启动后会提示输入做菜需求，随后自动完成
"需求解析 → 菜品推荐 → 菜谱生成 → 技巧补充 → 文档格式化" 全流程，
最终输出一份包含食材清单、分步做法、烹饪技巧的完整菜谱。

## 输入示例

- "冰箱里有鸡蛋、番茄、豆腐、葱姜蒜，想做两菜一汤"
- "买了一条鲈鱼，不知道怎么做好吃，厨艺一般"
- "减脂期，只有鸡胸肉和西兰花，要好吃还要低卡"
- "家里来客人，要做 4 个硬菜，有排骨、虾、牛肉"
- "只有一个空气炸锅，想做个快手晚餐，15 分钟搞定"
- "给宝宝做辅食，有南瓜、胡萝卜和米粉"

## 项目结构

```
CookingAssitant/
├── cooking_agent.py      # Agent 主程序
├── config.yaml           # LLM 配置文件
├── requirements.txt      # Python 依赖
└── README.md             # 说明文档
```
