"""
配置文件
"""

import os
from openjiuwen.core.foundation.llm import Model, ModelClientConfig, ModelRequestConfig

# SSL 配置
os.environ['LLM_SSL_VERIFY'] = 'false'

# 全局变量
MAX_LOOPS = 3

# LLM 配置
LLM_MODEL_NAME = 'glm-4-flash'
LLM_API_KEY = ''
LLM_API_BASE = 'https://open.bigmodel.cn/api/paas/v4/'
SENIVERSE_API_KEY = ''


def get_llm():
    """获取 LLM 实例 (openjiuwen v0.1.4)"""
    client_config = ModelClientConfig(
        client_id="default_llm",
        client_provider="OpenAI",
        api_key=LLM_API_KEY,
        api_base=LLM_API_BASE,
        verify_ssl=False,  # 禁用 SSL 验证，避免证书问题
    )
    model_config = ModelRequestConfig(
        model_name=LLM_MODEL_NAME,
        temperature=0.7,
    )
    return Model(model_client_config=client_config, model_config=model_config)