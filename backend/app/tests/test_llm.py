"""
@fileoverview LLM 工厂单元测试
@description 智能合同审核系统中 LLM 工厂模块的单元测试，验证 LLM 实例创建逻辑。

  测试覆盖范围：
  1. test_get_llm_default — 默认供应商 LLM 创建
  2. test_get_llm_qwen — 通义千问 LLM 创建

@author smart-review-contract 开源社区
@license MIT
"""

import pytest

from app.core.llm import get_llm
from app.config.settings import settings


# =============================================================================
# LLM 工厂测试
# =============================================================================

class TestLLMFactory:
    """LLM 工厂测试类"""

    @pytest.mark.asyncio
    async def test_get_llm_default(self):
        """测试默认供应商 LLM 实例创建

        验证：LLM 实例成功创建，为 ChatOpenAI 类型，模型名称与配置一致。
        """
        llm = get_llm()

        assert llm is not None, "默认供应商 LLM 实例不应为 None"

        from langchain_openai import ChatOpenAI
        assert isinstance(llm, ChatOpenAI), \
            f"LLM 实例应为 ChatOpenAI 类型，实际为 {type(llm).__name__}"

        # 验证模型名称
        default_provider = settings.LANGGRAPH_DEFAULT_PROVIDER
        expected_model = None
        if default_provider == "deepseek":
            expected_model = settings.DEEPSEEK_MODEL_NAME
        elif default_provider == "qwen":
            expected_model = settings.QWEN_MODEL_NAME
        elif default_provider == "openai":
            expected_model = settings.OPENAI_MODEL_NAME
        elif default_provider == "doubao":
            expected_model = settings.Doubao_MODEL_NAME

        if expected_model:
            actual_model = llm.model_name
            assert actual_model == expected_model, \
                f"默认 LLM 模型名称应为 '{expected_model}'，实际为 '{actual_model}'"

    @pytest.mark.asyncio
    async def test_get_llm_qwen(self):
        """测试通义千问供应商 LLM 实例创建"""
        llm = get_llm(provider="qwen")

        assert llm is not None, "通义千问 LLM 实例不应为 None"

        from langchain_openai import ChatOpenAI
        assert isinstance(llm, ChatOpenAI), \
            f"通义千问 LLM 实例应为 ChatOpenAI 类型"

        expected_model = settings.QWEN_MODEL_NAME
        if expected_model:
            actual_model = llm.model_name
            assert actual_model == expected_model, \
                f"通义千问模型名称应为 '{expected_model}'，实际为 '{actual_model}'"
