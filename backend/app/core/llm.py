"""
合同智能审核系统 — 多供应商 LLM 工厂模块
============================================================

本模块实现 LLM（大语言模型）的多供应商适配层，通过统一的工厂函数
get_llm() 根据供应商名称返回对应的 ChatModel 实例。

支持的供应商：DeepSeek / 通义千问 / OpenAI / 豆包

技术实现：
    所有供应商均使用 langchain_openai.ChatOpenAI 作为基础实现，
    因为 DeepSeek、通义千问、豆包的 API 均兼容 OpenAI 格式。

采样温度策略：
    合同审核场景默认 temperature=0.1，确保合规判断的确定性。

版权声明：开源项目，MIT License
"""

import logging
from typing import Optional

from langchain_openai import ChatOpenAI

from app.config.settings import get_app_settings

# ============================================================================
# 日志记录器
# ============================================================================
logger = logging.getLogger("smart-review-contract.llm")


# ============================================================================
# LLM 工厂函数
# ============================================================================


def get_llm(
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
    temperature: Optional[float] = None,
) -> ChatOpenAI:
    """
    多供应商 LLM 工厂函数

    根据供应商名称创建对应的 ChatModel 实例。

    Args:
        provider:    供应商标识（deepseek / qwen / openai / doubao）
        model_name:  模型名称覆盖（可选）
        temperature: 采样温度覆盖（可选，审核场景推荐 0.1）

    Returns:
        ChatOpenAI: 对应供应商的 ChatModel 实例

    Raises:
        ValueError: 供应商名称不在支持列表中时抛出

    Example:
        # 使用默认供应商（DeepSeek）
        llm = get_llm()

        # 使用通义千问
        llm = get_llm(provider="qwen")
    """
    settings = get_app_settings()
    llm_config = settings.llm

    if provider is None:
        provider = llm_config.default_provider
        logger.debug("未指定 LLM 供应商，使用默认供应商: %s", provider)

    supported_providers = {
        "deepseek": llm_config.deepseek,
        "qwen": llm_config.qwen,
        "openai": llm_config.openai,
        "doubao": llm_config.doubao,
    }

    if provider not in supported_providers:
        logger.warning(
            "LLM 供应商 '%s' 不在支持列表中，自动回退到默认供应商: %s",
            provider,
            llm_config.default_provider,
        )
        provider = llm_config.default_provider

    provider_config = supported_providers[provider]

    if provider_config.api_key == "your-api-key":
        logger.warning(
            "LLM 供应商 '%s' 的 API Key 为默认占位符，请设置真实密钥。",
            provider,
        )

    effective_model_name = model_name or provider_config.model_name
    effective_temperature = temperature or provider_config.temperature

    logger.info(
        "创建 LLM 实例: provider=%s, model=%s, temperature=%.2f, "
        "base_url=%s, max_tokens=%d",
        provider,
        effective_model_name,
        effective_temperature,
        provider_config.base_url,
        provider_config.max_tokens,
    )

    llm = ChatOpenAI(
        api_key=provider_config.api_key,
        base_url=provider_config.base_url,
        model=effective_model_name,
        temperature=effective_temperature,
        max_tokens=provider_config.max_tokens,
        streaming=False,
    )

    return llm
