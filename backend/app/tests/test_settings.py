"""
@fileoverview 应用配置单元测试
@description 智能合同审核系统中配置模块的单元测试，验证 Settings 类的加载
  和 LLM 供应商配置的正确性。

  测试覆盖范围：
  1. test_settings_loaded — 配置加载验证
  2. test_llm_providers_configured — LLM 供应商配置验证

@author smart-review-contract 开源社区
@license MIT
"""

import pytest

from app.config.settings import settings


# =============================================================================
# 配置加载测试
# =============================================================================

class TestSettings:
    """配置测试类"""

    @pytest.mark.asyncio
    async def test_settings_loaded(self):
        """测试配置成功加载

        验证内容：
        - settings 实例非 None
        - 关键配置项不为空
        - 配置项类型校验正确
        """
        assert settings is not None, "Settings 实例不应为 None"

        # 应用基础配置
        assert settings.APP_NAME is not None, "APP_NAME 不应为 None"
        assert len(settings.APP_NAME) > 0, "APP_NAME 不应为空字符串"
        assert settings.APP_PORT > 0, f"APP_PORT 应为正整数"
        assert isinstance(settings.APP_PORT, int), "APP_PORT 应为整数类型"

        # 数据库配置
        assert settings.DB_HOST is not None, "DB_HOST 不应为 None"
        assert len(settings.DB_HOST) > 0, "DB_HOST 不应为空字符串"
        assert settings.DB_PORT > 0, f"DB_PORT 应为正整数"
        assert settings.DB_DATABASE is not None, "DB_DATABASE 不应为 None"

        # JWT 配置
        assert settings.JWT_SECRET is not None, "JWT_SECRET 不应为 None"
        assert len(settings.JWT_SECRET) >= 32, \
            f"JWT_SECRET 应至少 32 字符，实际为 {len(settings.JWT_SECRET)} 字符"
        assert settings.JWT_ALGORITHM in ("HS256", "HS384", "HS512"), \
            f"JWT_ALGORITHM 应为合法算法"
        assert settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES > 0, "令牌过期时间应为正整数"

        # 文件上传配置
        assert settings.FILE_MAX_SIZE_MB > 0, "文件最大大小应为正数"
        assert len(settings.FILE_ALLOWED_EXTENSIONS) > 0, "允许的文件扩展名列表不应为空"

    @pytest.mark.asyncio
    async def test_llm_providers_configured(self):
        """测试 LLM 供应商配置有效性

        验证：至少一个 LLM 供应商的 API Key 配置有效。
        """
        valid_providers = ("deepseek", "qwen", "openai", "doubao")
        assert settings.LANGGRAPH_DEFAULT_PROVIDER in valid_providers, \
            f"默认 LLM 供应商应为有效名称"

        configured_providers = []
        if settings.DEEPSEEK_API_KEY and "your-" not in settings.DEEPSEEK_API_KEY:
            configured_providers.append("deepseek")
            assert settings.DEEPSEEK_MODEL_NAME is not None, "DeepSeek 模型名称不应为 None"
        if settings.QWEN_API_KEY and "your-" not in settings.QWEN_API_KEY:
            configured_providers.append("qwen")
            assert settings.QWEN_MODEL_NAME is not None, "Qwen 模型名称不应为 None"
        if settings.OPENAI_API_KEY and "your-" not in settings.OPENAI_API_KEY:
            configured_providers.append("openai")
            assert settings.OPENAI_MODEL_NAME is not None, "OpenAI 模型名称不应为 None"
        if settings.Doubao_API_KEY and "your-" not in settings.Doubao_API_KEY:
            configured_providers.append("doubao")
            assert settings.Doubao_MODEL_NAME is not None, "Doubao 模型名称不应为 None"

        if len(configured_providers) == 0:
            pytest.skip(
                "未配置任何有效的 LLM 供应商 API Key，跳过供应商配置验证 "
                "（生产环境必须配置至少一个真实 API Key）"
            )
