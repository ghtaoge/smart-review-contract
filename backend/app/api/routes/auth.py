"""
@fileoverview 认证路由模块
@description 智能合同审核系统的用户认证接口，包括注册和登录两个端点。
  注册流程：接收用户名和密码 -> 校验用户名唯一性 -> bcrypt 哈希密码 -> 写入数据库 -> 返回 JWT 令牌。
  登录流程：接收用户名和密码 -> 查询用户记录 -> bcrypt 校验密码 -> 生成 JWT 令牌 -> 返回令牌和用户信息。
  所有令牌使用 HS256 算法签发，包含用户 ID、用户名、角色等声明，过期时间由配置决定。
@author smart-review-contract 开源社区
@license MIT
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, status
from passlib.context import CryptContext
from pydantic import BaseModel, Field

from app.core.auth import create_access_token
from app.core.database import get_db_connection

# =============================================================================
# 路由器实例
# =============================================================================
# 认证路由前缀为 /auth，所有认证相关端点均挂载在此路由器下
auth_router = APIRouter(prefix="/auth", tags=["认证"])

# =============================================================================
# 密码哈希上下文
# =============================================================================
# 使用 bcrypt 算法进行密码哈希，bcrypt 是业界公认的安全哈希方案：
#   - 自动加盐（salt），防止彩虹表攻击
#   - 可调节工作因子（cost factor），默认 12 轮，平衡安全性与性能
#   - 不存储明文密码，即使数据库泄露也无法还原原始密码
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# =============================================================================
# Pydantic 请求/响应模型
# =============================================================================

class RegisterRequest(BaseModel):
    """用户注册请求模型

    新用户注册时提交的数据结构，包含用户名、密码和可选的显示名称。
    用户名要求唯一，长度 3-64 字符；密码要求至少 8 位，确保基本安全强度。
    """
    # 用户名：唯一标识，用于登录认证
    username: str = Field(
        ..., min_length=3, max_length=64,
        description="用户名，3-64 字符，全局唯一",
        examples=["zhangsan"],
    )
    # 密码：明文传输（HTTPS 加密通道），存储前会经过 bcrypt 哈希处理
    password: str = Field(
        ..., min_length=8, max_length=128,
        description="密码，8-128 字符，存储时使用 bcrypt 哈希",
        examples=["MySecurePwd123!"],
    )
    # 显示名称：用户在界面上的展示名称，可选
    display_name: str = Field(
        default="", max_length=64,
        description="显示名称，可选，默认为空",
        examples=["张三"],
    )


class LoginRequest(BaseModel):
    """用户登录请求模型"""
    username: str = Field(
        ..., min_length=3, max_length=64,
        description="用户名", examples=["zhangsan"],
    )
    password: str = Field(
        ..., min_length=8, max_length=128,
        description="密码", examples=["MySecurePwd123!"],
    )


class TokenResponse(BaseModel):
    """令牌响应模型

    注册或登录成功后返回的数据结构，包含 JWT 访问令牌和用户信息。
    """
    access_token: str = Field(..., description="JWT 访问令牌")
    token_type: str = Field(default="bearer", description="令牌类型，固定为 bearer")
    user_id: int = Field(..., description="用户 ID，数据库主键")
    username: str = Field(..., description="用户名")
    display_name: str = Field(..., description="显示名称")
    # 用户角色：admin/auditor/submitter，决定合同审核功能权限
    role: str = Field(..., description="用户角色：admin/auditor/submitter")
    expires_at: str = Field(..., description="令牌过期时间（ISO 8601 格式）")


class UserInfoResponse(BaseModel):
    """用户信息响应模型，不含密码等敏感字段"""
    user_id: int = Field(..., description="用户 ID")
    username: str = Field(..., description="用户名")
    display_name: str = Field(..., description="显示名称")
    role: str = Field(..., description="用户角色")
    tenant_id: int = Field(..., description="租户 ID")
    dept_id: int = Field(..., description="部门 ID")


# =============================================================================
# 注册端点
# =============================================================================

@auth_router.post(
    "/register",
    response_model=TokenResponse,
    summary="用户注册",
    description="创建新用户账户，密码使用 bcrypt 哈希存储，注册成功后自动签发 JWT 令牌",
    status_code=status.HTTP_201_CREATED,
)
async def register(request: RegisterRequest) -> TokenResponse:
    """用户注册端点

    认证流程：
    1. 接收用户名和密码
    2. 校验用户名是否已被占用（查询 users 表）
    3. 使用 bcrypt 对密码进行哈希处理（自动加盐，12 轮哈希）
    4. 将用户记录写入数据库
    5. 生成 JWT 访问令牌
    6. 返回令牌和用户信息

    异常处理：
    - 409 Conflict：用户名已被占用
    - 500 Internal Server Error：数据库写入失败
    """
    conn = await get_db_connection()

    # 校验用户名唯一性
    existing_user = await conn.fetchrow(
        "SELECT id FROM users WHERE username = $1",
        request.username,
    )
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"用户名 '{request.username}' 已被注册，请选择其他用户名",
        )

    # bcrypt 哈希密码
    hashed_password = pwd_context.hash(request.password)

    # 写入数据库，新注册用户默认角色为 submitter
    display_name = request.display_name or request.username
    row = await conn.fetchrow(
        """
        INSERT INTO users (username, hashed_password, display_name, tenant_id, dept_id, role)
        VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING id, username, display_name, role, tenant_id, dept_id
        """,
        request.username,
        hashed_password,
        display_name,
        0,  # tenant_id：默认租户 ID
        0,  # dept_id：默认部门 ID
        "submitter",  # role：新注册用户默认为提交者角色
    )

    if not row:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="用户注册失败，数据库写入异常",
        )

    # 生成 JWT 访问令牌
    access_token = create_access_token(
        data={
            "sub": str(row["id"]),
            "username": row["username"],
            "role": row["role"],
        }
    )

    from app.config.settings import settings
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user_id=row["id"],
        username=row["username"],
        display_name=row["display_name"],
        role=row["role"],
        expires_at=expires_at.isoformat(),
    )


# =============================================================================
# 登录端点
# =============================================================================

@auth_router.post(
    "/login",
    response_model=TokenResponse,
    summary="用户登录",
    description="验证用户名和密码，校验成功后签发 JWT 令牌",
)
async def login(request: LoginRequest) -> TokenResponse:
    """用户登录端点

    认证流程：
    1. 接收用户名和密码
    2. 查询数据库中是否存在该用户名的用户记录
    3. 校验用户是否处于活跃状态（is_active = TRUE）
    4. 使用 bcrypt 校验密码哈希是否匹配
    5. 生成 JWT 访问令牌
    6. 返回令牌和用户信息

    安全措施：不区分"用户名不存在"与"密码错误"，防止用户名枚举攻击
    """
    conn = await get_db_connection()

    # 查询用户记录
    user_row = await conn.fetchrow(
        """
        SELECT id, username, hashed_password, display_name, role, tenant_id, dept_id, is_active
        FROM users WHERE username = $1
        """,
        request.username,
    )

    # 校验用户存在性，统一错误信息防止枚举攻击
    if not user_row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误，请检查输入信息",
        )

    # 校验用户活跃状态
    if not user_row["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误，请检查输入信息",
        )

    # bcrypt 校验密码
    password_valid = pwd_context.verify(request.password, user_row["hashed_password"])
    if not password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误，请检查输入信息",
        )

    # 生成 JWT 访问令牌
    access_token = create_access_token(
        data={
            "sub": str(user_row["id"]),
            "username": user_row["username"],
            "role": user_row["role"],
        }
    )

    from app.config.settings import settings
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user_id=user_row["id"],
        username=user_row["username"],
        display_name=user_row["display_name"],
        role=user_row["role"],
        expires_at=expires_at.isoformat(),
    )


# =============================================================================
# 令牌刷新端点
# =============================================================================

@auth_router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="刷新令牌",
    description="基于当前有效的 JWT 令牌签发新的访问令牌，延长会话有效期",
)
async def refresh_token(current_user: dict = None) -> TokenResponse:
    """令牌刷新端点

    刷新流程：
    1. 从 Authorization 头部提取当前 JWT 令牌
    2. 验证令牌有效性
    3. 从令牌声明中提取用户信息
    4. 重新签发 JWT 令牌
    5. 返回新令牌和用户信息
    """
    if current_user is None:
        from app.core.auth import get_current_user_from_request
        try:
            current_user = await get_current_user_from_request()
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="令牌无效或已过期，请重新登录",
            )

    # 查询用户最新信息
    conn = await get_db_connection()
    user_row = await conn.fetchrow(
        """
        SELECT id, username, display_name, role, tenant_id, dept_id, is_active
        FROM users WHERE id = $1
        """,
        int(current_user["sub"]),
    )

    if not user_row or not user_row["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被禁用",
        )

    access_token = create_access_token(
        data={
            "sub": str(user_row["id"]),
            "username": user_row["username"],
            "role": user_row["role"],
        }
    )

    from app.config.settings import settings
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user_id=user_row["id"],
        username=user_row["username"],
        display_name=user_row["display_name"],
        role=user_row["role"],
        expires_at=expires_at.isoformat(),
    )
