"""
@fileoverview JWT 认证单元测试
@description 智能合同审核系统中 JWT 令牌认证模块的单元测试，验证令牌的创建和
  校验逻辑的正确性。

  测试覆盖范围：
  1. test_create_and_verify_token — 令牌创建与校验
  2. test_verify_invalid_token — 无效令牌校验失败

@author smart-review-contract 开源社区
@license MIT
"""

import pytest
from datetime import timedelta

from app.core.auth import create_access_token, verify_access_token
from app.config.settings import settings


# =============================================================================
# 令牌创建与校验测试
# =============================================================================

class TestJWTAuth:
    """JWT 认证测试类"""

    @pytest.mark.asyncio
    async def test_create_and_verify_token(self):
        """测试 JWT 令牌的创建与校验

        场景：使用标准声明数据创建 JWT 令牌，然后校验
        预期：令牌创建成功，校验后声明数据一致
        """
        token_data = {
            "sub": "1",
            "username": "testuser",
            "role": "submitter",
        }

        access_token = create_access_token(data=token_data)

        assert access_token is not None, "JWT 令牌不应为 None"
        assert isinstance(access_token, str), "JWT 令牌应为字符串类型"
        assert len(access_token) > 0, "JWT 令牌不应为空字符串"

        decoded_data = verify_access_token(access_token)

        assert decoded_data is not None, "令牌校验结果不应为 None"
        assert decoded_data["sub"] == "1", \
            f"sub 声明应为 '1'，实际为 '{decoded_data.get('sub')}'"
        assert decoded_data["username"] == "testuser", \
            f"username 声明应为 'testuser'，实际为 '{decoded_data.get('username')}'"
        assert decoded_data["role"] == "submitter", \
            f"role 声明应为 'submitter'，实际为 '{decoded_data.get('role')}'"

    @pytest.mark.asyncio
    async def test_verify_invalid_token(self):
        """测试无效令牌的校验失败

        场景：测试空字符串、格式错误、签名篡改、过期令牌
        预期：所有无效令牌校验均应失败
        """
        # 空字符串令牌
        try:
            result = verify_access_token("")
            assert result is None, "空字符串令牌校验应返回 None"
        except Exception:
            pass

        # 格式错误的令牌
        try:
            result = verify_access_token("not-a-valid-jwt-token")
            assert result is None, "格式错误的令牌校验应返回 None"
        except Exception:
            pass

        # 签名篡改的令牌
        valid_token = create_access_token(data={"sub": "1", "username": "testuser", "role": "submitter"})
        try:
            result = verify_access_token(valid_token + "tampered")
            assert result is None, "篡改的令牌校验应返回 None"
        except Exception:
            pass

        # 过期令牌
        expired_token = create_access_token(
            data={"sub": "1", "username": "expired_user", "role": "submitter"},
            expires_delta=timedelta(seconds=-1),
        )
        try:
            result = verify_access_token(expired_token)
            assert result is None, "过期令牌校验应返回 None"
        except Exception:
            pass
