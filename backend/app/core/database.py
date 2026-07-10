"""
合同智能审核系统 — asyncpg 数据库操作模块
============================================================

本模块基于 asyncpg 实现 PostgreSQL 异步数据库访问，提供连接池管理
和完整的 CRUD 操作函数。所有数据库操作均为异步，适配 FastAPI 的
异步请求处理模型。

连接池管理：
    - init_pool():  初始化全局连接池（应用启动时调用）
    - close_pool(): 关闭全局连接池（应用关闭时调用）
    - get_pool():   获取全局连接池实例（单例模式）

CRUD 操作函数：
    - 用户管理：create_user / get_user_by_username
    - 会话管理：create_session / update_session_status / update_session_title / update_session_risk
    - 消息管理：insert_message / append_message_content / append_thinking_content /
                finalize_message / update_message_metadata
    - 文件管理：insert_file / update_file_ocr_result
    - 决策记录：insert_decision
    - 批量查询：get_user_sessions / get_session_messages

设计原则：
    1. 所有函数为 async，通过连接池获取连接后执行 SQL
    2. SQL 使用参数化查询（$1, $2...），防止 SQL 注入
    3. 返回值为 dict 或 None，不返回 asyncpg 原生 Record 对象
    4. 表名使用 contract_sessions / contract_messages / contract_files / contract_decisions

版权声明：开源项目，MIT License
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import asyncpg

from app.config.settings import get_app_settings

# ============================================================================
# 日志记录器
# ============================================================================
logger = logging.getLogger(__name__)


# ============================================================================
# 全局连接池单例
# ============================================================================
_pool: Optional[asyncpg.Pool] = None


# ============================================================================
# 连接池管理函数
# ============================================================================


async def init_pool() -> asyncpg.Pool:
    """
    初始化全局数据库连接池

    在应用启动时调用（如 FastAPI lifespan 中），创建 asyncpg 连接池。

    Returns:
        asyncpg.Pool: 初始化完成后的全局连接池实例

    Raises:
        asyncpg.PostgresConnectionError: 数据库连接失败时抛出
    """
    global _pool
    settings = get_app_settings()
    dsn = settings.database.get_dsn()

    logger.info(
        "初始化数据库连接池: host=%s, port=%s, database=%s, "
        "min_connections=%d, max_connections=%d",
        settings.database.host,
        settings.database.port,
        settings.database.database,
        settings.database.min_connections,
        settings.database.max_connections,
    )

    _pool = await asyncpg.create_pool(
        dsn=dsn,
        min_size=settings.database.min_connections,
        max_size=settings.database.max_connections,
    )

    logger.info("数据库连接池初始化完成")
    return _pool


async def close_pool() -> None:
    """
    关闭全局数据库连接池

    在应用关闭时调用，优雅关闭所有连接池中的连接。
    """
    global _pool

    if _pool is not None:
        logger.info("关闭数据库连接池...")
        await _pool.close()
        _pool = None
        logger.info("数据库连接池已关闭")


def get_pool() -> Optional[asyncpg.Pool]:
    """
    获取全局数据库连接池实例

    Returns:
        Optional[asyncpg.Pool]: 全局连接池实例，未初始化时为 None
    """
    return _pool


# ============================================================================
# 用户管理 CRUD
# ============================================================================


async def create_user(
    username: str,
    hashed_password: str,
    display_name: str,
) -> Dict[str, Any]:
    """
    创建新用户

    Args:
        username:        用户登录名（唯一）
        hashed_password: 密码哈希值（已加密）
        display_name:    用户显示名称

    Returns:
        Dict[str, Any]: 新创建的用户信息字典
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO users (username, hashed_password, display_name, created_at, updated_at)
            VALUES ($1, $2, $3, NOW(), NOW())
            RETURNING id, username, hashed_password, display_name, created_at, updated_at
            """,
            username,
            hashed_password,
            display_name,
        )
        return dict(row)


async def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    """
    根据用户名查询用户

    Args:
        username: 用户登录名（唯一）

    Returns:
        Optional[Dict[str, Any]]: 用户信息字典，不存在时为 None
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT id, username, hashed_password, display_name, created_at, updated_at
            FROM users
            WHERE username = $1
            """,
            username,
        )
        return dict(row) if row else None


# ============================================================================
# 会话管理 CRUD（表名：contract_sessions）
# ============================================================================


async def create_session(
    user_id: int,
    title: str,
) -> Dict[str, Any]:
    """
    创建合同审核会话

    为指定用户创建一个新的合同审核会话。会话代表一次完整的
    合同审核交互过程，包含多轮对话、文件上传、风险评估和审核决策。

    Args:
        user_id: 用户 ID，关联会话所属用户
        title:   会话标题

    Returns:
        Dict[str, Any]: 新创建的会话信息字典
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO contract_sessions (user_id, title, status, risk_score, risk_level, created_at, updated_at)
            VALUES ($1, $2, 'active', 0.0, 'none', NOW(), NOW())
            RETURNING id, user_id, title, status, risk_score, risk_level, created_at, updated_at
            """,
            user_id,
            title,
        )
        return dict(row)


async def update_session_status(
    session_id: int,
    status: str,
) -> Dict[str, Any]:
    """
    更新会话状态

    会话状态流转：active → completed → archived
    - active:    会话进行中
    - completed: 审核完成
    - archived:  会话归档

    Args:
        session_id: 会话 ID
        status:     目标状态（active / completed / archived）

    Returns:
        Dict[str, Any]: 更新后的会话信息字典

    Raises:
        ValueError: 会话不存在时抛出
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE contract_sessions
            SET status = $2, updated_at = NOW()
            WHERE id = $1
            RETURNING id, user_id, title, status, risk_score, risk_level, created_at, updated_at
            """,
            session_id,
            status,
        )
        if row is None:
            raise ValueError(f"会话不存在: session_id={session_id}")
        return dict(row)


async def update_session_title(
    session_id: int,
    title: str,
) -> Dict[str, Any]:
    """
    更新会话标题

    Args:
        session_id: 会话 ID
        title:      新标题内容

    Returns:
        Dict[str, Any]: 更新后的会话信息字典
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE contract_sessions
            SET title = $2, updated_at = NOW()
            WHERE id = $1
            RETURNING id, user_id, title, status, risk_score, risk_level, created_at, updated_at
            """,
            session_id,
            title,
        )
        if row is None:
            raise ValueError(f"会话不存在: session_id={session_id}")
        return dict(row)


async def update_session_risk(
    session_id: int,
    risk_score: float,
    risk_level: str,
) -> Dict[str, Any]:
    """
    更新会话风险评分和等级

    合同审核风险等级对照表：
        - none:     无风险（评分 0~10）
        - low:      低风险（评分 10~30），可自动通过
        - medium:   中风险（评分 30~60），需法务审核
        - high:     高风险（评分 60~80），需法务总监审批
        - critical: 严重风险（评分 80~100），阻断合同签署

    Args:
        session_id:  会话 ID
        risk_score:  风险评分（0.0~100.0）
        risk_level:  风险等级（none/low/medium/high/critical）

    Returns:
        Dict[str, Any]: 更新后的会话信息字典
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE contract_sessions
            SET risk_score = $2, risk_level = $3, updated_at = NOW()
            WHERE id = $1
            RETURNING id, user_id, title, status, risk_score, risk_level, created_at, updated_at
            """,
            session_id,
            risk_score,
            risk_level,
        )
        if row is None:
            raise ValueError(f"会话不存在: session_id={session_id}")
        return dict(row)


# ============================================================================
# 消息管理 CRUD（表名：contract_messages）
# ============================================================================


async def insert_message(
    session_id: int,
    role: str,
    content: str,
) -> Dict[str, Any]:
    """
    插入一条新消息

    Args:
        session_id: 所属会话 ID
        role:       消息角色（user / assistant / system）
        content:    消息完整文本内容

    Returns:
        Dict[str, Any]: 新创建的消息信息字典
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO contract_messages (session_id, role, content, thinking, metadata, created_at)
            VALUES ($1, $2, $3, '', '{}'::jsonb, NOW())
            RETURNING id, session_id, role, content, thinking, metadata, created_at
            """,
            session_id,
            role,
            content,
        )
        return dict(row)


async def append_message_content(
    message_id: int,
    content_chunk: str,
) -> None:
    """
    追加消息内容（流式输出场景）

    Args:
        message_id:    消息 ID
        content_chunk: 本次追加的文本块
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE contract_messages
            SET content = content || $2
            WHERE id = $1
            """,
            message_id,
            content_chunk,
        )


async def append_thinking_content(
    message_id: int,
    thinking_chunk: str,
) -> None:
    """
    追加推理过程内容（DeepSeek Reasoner 模型）

    Args:
        message_id:      消息 ID
        thinking_chunk:   推理过程文本块
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE contract_messages
            SET thinking = thinking || $2
            WHERE id = $1
            """,
            message_id,
            thinking_chunk,
        )


async def finalize_message(
    message_id: int,
    metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """
    完成消息（流式输出结束标记）

    Args:
        message_id: 消息 ID
        metadata:   消息元数据字典

    Returns:
        Dict[str, Any]: 更新后的完整消息信息字典
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    import json
    metadata_json = json.dumps(metadata)

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE contract_messages
            SET metadata = $2::jsonb
            WHERE id = $1
            RETURNING id, session_id, role, content, thinking, metadata, created_at
            """,
            message_id,
            metadata_json,
        )
        if row is None:
            raise ValueError(f"消息不存在: message_id={message_id}")
        return dict(row)


async def update_message_metadata(
    message_id: int,
    metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """
    更新消息元数据

    Args:
        message_id: 消息 ID
        metadata:   需要更新的元数据字典

    Returns:
        Dict[str, Any]: 更新后的完整消息信息字典
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    import json
    metadata_json = json.dumps(metadata)

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE contract_messages
            SET metadata = metadata || $2::jsonb
            WHERE id = $1
            RETURNING id, session_id, role, content, thinking, metadata, created_at
            """,
            message_id,
            metadata_json,
        )
        if row is None:
            raise ValueError(f"消息不存在: message_id={message_id}")
        return dict(row)


# ============================================================================
# 文件管理 CRUD（表名：contract_files）
# ============================================================================


async def insert_file(
    session_id: int,
    filename: str,
    original_name: str,
    file_type: str,
    file_size: int,
    ocr_status: str,
) -> Dict[str, Any]:
    """
    插入文件记录

    Args:
        session_id:    所属会话 ID
        filename:      存储在服务器上的文件名
        original_name: 用户上传时的原始文件名
        file_type:     文件类型分类（image/document/spreadsheet）
        file_size:     文件大小（字节）
        ocr_status:    OCR 处理状态

    Returns:
        Dict[str, Any]: 新创建的文件记录字典
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO contract_files (
                session_id, filename, original_name, file_type, file_size,
                ocr_status, ocr_result, created_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, '{}'::jsonb, NOW())
            RETURNING id, session_id, filename, original_name, file_type,
                      file_size, ocr_status, ocr_result, created_at
            """,
            session_id,
            filename,
            original_name,
            file_type,
            file_size,
            ocr_status,
        )
        return dict(row)


async def update_file_ocr_result(
    file_id: int,
    ocr_result: Dict[str, Any],
    ocr_status: str,
) -> Dict[str, Any]:
    """
    更新文件 OCR 识别结果

    Args:
        file_id:     文件 ID
        ocr_result:  OCR 识别结果字典
        ocr_status:  OCR 状态

    Returns:
        Dict[str, Any]: 更新后的文件记录字典
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    import json
    ocr_result_json = json.dumps(ocr_result)

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE contract_files
            SET ocr_result = $2::jsonb, ocr_status = $3
            WHERE id = $1
            RETURNING id, session_id, filename, original_name, file_type,
                      file_size, ocr_status, ocr_result, created_at
            """,
            file_id,
            ocr_result_json,
            ocr_status,
        )
        if row is None:
            raise ValueError(f"文件不存在: file_id={file_id}")
        return dict(row)


# ============================================================================
# 决策记录 CRUD（表名：contract_decisions）
# ============================================================================


async def insert_decision(
    session_id: int,
    decision_type: str,
    decision_result: str,
    risk_items: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    插入审核决策记录

    合同审核决策类型：
    - approve:          批准通过
    - approve_with_note: 附条件通过
    - reject:           拒绝签署
    - legal_review:     法务审核（需法务意见）
    - legal_director:   法务总监审批
    - auto_approve:     自动通过

    Args:
        session_id:       所属会话 ID
        decision_type:    决策类型
        decision_result:  决策结果描述
        risk_items:       风险条目字典（可选）

    Returns:
        Dict[str, Any]: 新创建的决策记录字典
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    import json
    risk_items_json = json.dumps(risk_items or {})

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO contract_decisions (session_id, decision_type, decision_result, risk_items, created_at)
            VALUES ($1, $2, $3, $4::jsonb, NOW())
            RETURNING id, session_id, decision_type, decision_result, risk_items, created_at
            """,
            session_id,
            decision_type,
            decision_result,
            risk_items_json,
        )
        return dict(row)


# ============================================================================
# 批量查询函数
# ============================================================================


async def get_user_sessions(
    user_id: int,
    limit: int = 20,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    """
    获取用户的会话列表

    Args:
        user_id: 用户 ID
        limit:   每页数量（默认 20）
        offset:  偏移量（默认 0）

    Returns:
        List[Dict[str, Any]]: 会话信息字典列表
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, user_id, title, status, risk_score, risk_level, created_at, updated_at
            FROM contract_sessions
            WHERE user_id = $1
            ORDER BY created_at DESC
            LIMIT $2 OFFSET $3
            """,
            user_id,
            limit,
            offset,
        )
        return [dict(row) for row in rows]


async def get_session_messages(
    session_id: int,
    limit: int = 50,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    """
    获取会话的消息列表

    Args:
        session_id: 会话 ID
        limit:      每页数量（默认 50）
        offset:     偏移量（默认 0）

    Returns:
        List[Dict[str, Any]]: 消息信息字典列表
    """
    pool = get_pool()
    if pool is None:
        raise RuntimeError("数据库连接池未初始化")

    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, session_id, role, content, thinking, metadata, created_at
            FROM contract_messages
            WHERE session_id = $1
            ORDER BY created_at ASC
            LIMIT $2 OFFSET $3
            """,
            session_id,
            limit,
            offset,
        )
        return [dict(row) for row in rows]
