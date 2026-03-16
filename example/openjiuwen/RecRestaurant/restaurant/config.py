"""
配置文件
"""

import os
from openjiuwen.core.foundation.llm import Model, ModelClientConfig, ModelRequestConfig

# SSL 配置
os.environ['LLM_SSL_VERIFY'] = 'false'

# 全局变量依赖
from pathlib import Path

# 全局变量
CONFIG_PATH = Path(__file__).parent / 'config.yaml'

# LLM 模型名称
MODEL_NAME = os.getenv("MODEL_NAME", "glm-4-flash")


def get_llm():
    """获取 LLM 实例 (openjiuwen v0.1.4)"""
    client_config = ModelClientConfig(
        client_id="default_llm",
        client_provider="OpenAI",
        api_key=os.getenv("OPENAI_API_KEY", ""),
        api_base=os.getenv("OPENAI_API_BASE", "https://open.bigmodel.cn/api/paas/v4/"),
        verify_ssl=False,  # 禁用 SSL 验证，避免证书问题
    )
    model_config = ModelRequestConfig(
        model_name=MODEL_NAME,
        temperature=0.7,
    )
    return Model(model_client_config=client_config, model_config=model_config)