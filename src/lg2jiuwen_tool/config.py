"""
LG2Jiuwen 配置文件
"""

import os

# LLM API 配置 (智谱 GLM-4-Flash)
LLM_MODEL_NAME = os.getenv(
    "LLM_MODEL_NAME",
    "glm-4-flash"
)

LLM_API_KEY = os.getenv(
    "LLM_API_KEY",
    ""
)

LLM_API_BASE = os.getenv(
    "LLM_API_BASE",
    "https://open.bigmodel.cn/api/paas/v4/"
)

# AI 语义分析配置
AI_SEMANTIC_ENABLED = os.getenv("AI_SEMANTIC_ENABLED", "true").lower() == "true"
AI_SEMANTIC_MAX_RETRIES = int(os.getenv("AI_SEMANTIC_MAX_RETRIES", "3"))
AI_SEMANTIC_TIMEOUT = int(os.getenv("AI_SEMANTIC_TIMEOUT", "60"))
