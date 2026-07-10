"""
合同智能审核系统 — JWT 认证模块
============================================================

本模块实现基于 JWT（JSON Web Token）的用户身份认证机制，
包括令牌创建、验证和用户信息提取三个核心功能。

令牌传递方式：
    与 SCRM 系统统一使用 HTTP 头 x-token 传递令牌。

合同审核系统令牌安全策略：
    1. Access Token 过期时间较短（默认 120 分钟）
    2. 签名密钥必须高强度（建议 >= 32 字符）
    3. 令牌验证失败时返回 401 Unauthorized

版权声明：开源项目，MIT License
"""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from fastapi import HTTPException, status
from jose import JWTError, jwt

from app.config.settings import get_app_settings
from app.core.database import get_user_by_username

# ============================================================================
# 日志记录器
# ============================================================================
logger = logging.getLogger(__name__)

# ============================================================================
# 请求头常量
# ============================================================================
TOKEN_HEADER = "x-token"


# ============================================================================
# JWT 令牌操作函数
# ============================================================================


def create_token(
    data: dict,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    创建 JWT 令牌

    根据提供的用户数据字典创建 JWT 令牌。令牌包含用户身份信息
    和过期时间，使用 HMAC-SHA256 算法签名。

    Args:
        data:          需要编码到令牌中的用户数据字典
        expires_delta: 令牌过期时间增量（可选，默认 120 分钟）

    Returns:
        str: 编码后的 JWT 令牌字符串
    """
    settings = get_app_settings()
    jwt_config = settings.jwt

    to_encode = data.copy()

    if expires_delta is not None:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=jwt_config.access_token_expire_minutes
        )

    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        # 签发者标识 — 合同审核系统
        "iss": "smart-review-contract",
    })

    encoded_jwt = jwt.encode(
        to_encode,
        jwt_config.secret,
        algorithm=jwt_config.algorithm,
    )

    logger.debug(
        "JWT 令牌已创建: sub=%s, username=%s, expires_at=%s",
        data.get("sub"),
        data.get("username"),
        expire.isoformat(),
    )

    return encoded_jwt


def verify_token(token: str) -> Dict[str, Any]:
    """
    验证并解码 JWT 令牌

    对传入的 JWT 令牌进行签名验证和时间有效性检查。

    Args:
        token: JWT 令牌字符串

    Returns:
        Dict[str, Any]: 解码后的令牌载荷数据

    Raises:
        HTTPException: 令牌无效或过期时抛出 401 Unauthorized
    """
    settings = get_app_settings()
    jwt_config = settings.jwt

    try:
        payload = jwt.decode(
            token,
            jwt_config.secret,
            algorithms=[jwt_config.algorithm],
        )

        # 检查签发者 — 合同审核系统
        issuer = payload.get("iss")
        if issuer != "smart-review-contract":
            logger.warning(
                "JWT 令牌签发者不匹配: expected='smart-review-contract', actual='%s'",
                issuer,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="令牌签发者不匹配，拒绝访问",
                headers={"WWW-Authenticate": "Bearer"},
            )

        logger.debug(
            "JWT 令牌验证成功: sub=%s, username=%s",
            payload.get("sub"),
            payload.get("username"),
        )

        return payload

    except JWTError as e:
        logger.warning("JWT 令牌验证失败: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌无效或已过期，请重新登录",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(token: str) -> Dict[str, Any]:
    """
    从 JWT 令牌中提取用户信息并查询完整用户数据

    流程：
    1. 验证 JWT 令牌
    2. 从令牌载荷中提取 username
    3. 查询数据库获取完整用户信息
    4. 返回完整用户信息字典

    Args:
        token: JWT 令牌字符串

    Returns:
        Dict[str, Any]: 完整用户信息字典

    Raises:
        HTTPException: 令牌无效或用户不存在时抛出 401
    """
    payload = verify_token(token)

    username: Optional[str] = payload.get("username")
    if username is None:
        logger.warning("JWT 令牌缺少 username 字段")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌中缺少用户身份信息",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = await get_user_by_username(username)

    if user is None:
        logger.warning("JWT 令牌用户不存在: username=%s", username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被禁用",
            headers={"WWW-Authenticate": "Bearer"},
        )

    logger.debug(
        "用户认证成功: id=%d, username=%s, display_name=%s",
        user["id"],
        user["username"],
        user["display_name"],
    )

    return user
