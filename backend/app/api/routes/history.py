"""
@fileoverview 合同审核历史路由模块
@description 智能合同审核系统的审核历史记录查询接口，提供两个核心端点：

  1. get_history — 获取用户的合同审核会话列表，支持分页和筛选
  2. get_session_detail — 获取单个审核会话的详细信息，包括消息和决策

  数据来源：
  - contract_sessions 表：合同审核会话元数据
  - contract_messages 表：审核对话消息
  - contract_decisions 表：审核决策记录

@author smart-review-contract 开源社区
@license MIT
"""

import json
import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.core.auth import get_current_user_from_request
from app.core.database import get_db_connection

# =============================================================================
# 日志记录器
# =============================================================================
logger = logging.getLogger(__name__)

# =============================================================================
# 路由器实例
# =============================================================================
# 合同审核历史路由前缀为 /contract/history
history_router = APIRouter(prefix="/contract/history", tags=["合同审核历史"])


# =============================================================================
# Pydantic 响应模型
# =============================================================================

class SessionSummary(BaseModel):
    """合同审核会话摘要模型"""
    id: int = Field(..., description="会话 ID")
    title: str = Field(..., description="会话标题")
    status: str = Field(..., description="会话状态：active/completed/interrupted/error")
    risk_level: str = Field(..., description="风险等级：low/medium/high/critical")
    risk_score: float = Field(..., description="风险评分（0-100）")
    created_at: str = Field(..., description="创建时间（ISO 8601）")
    updated_at: str = Field(..., description="更新时间（ISO 8601）")
    mode: str = Field(default="normal", description="审核模式")
    file_id: str = Field(default="", description="待审核合同文件标识")


class HistoryListResponse(BaseModel):
    """合同审核历史列表响应模型"""
    items: List[SessionSummary] = Field(..., description="会话摘要列表")
    total: int = Field(..., description="总记录数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页数量")


class MessageDetail(BaseModel):
    """合同审核消息详情模型"""
    id: int = Field(..., description="消息 ID")
    session_id: int = Field(..., description="所属会话 ID")
    role: str = Field(..., description="消息角色：user/assistant/system/tool")
    content: str = Field(..., description="消息内容")
    thinking: str = Field(default="", description="思考过程")
    is_final: bool = Field(default=True, description="是否完成")
    created_at: str = Field(..., description="创建时间")


class DecisionDetail(BaseModel):
    """合同审核决策详情模型"""
    id: int = Field(..., description="决策 ID")
    session_id: int = Field(..., description="所属会话 ID")
    decision_type: str = Field(..., description="决策类型：approve/reject/escalate/modify")
    decision_result: dict = Field(default_factory=dict, description="决策结果详情")
    risk_items: list = Field(default_factory=list, description="风险条目列表")
    created_at: str = Field(..., description="创建时间")


class SessionDetailResponse(BaseModel):
    """合同审核会话详情响应模型"""
    id: int = Field(..., description="会话 ID")
    title: str = Field(..., description="会话标题")
    status: str = Field(..., description="会话状态")
    risk_level: str = Field(..., description="风险等级")
    risk_score: float = Field(..., description="风险评分")
    created_at: str = Field(..., description="创建时间")
    updated_at: str = Field(..., description="更新时间")
    messages: List[MessageDetail] = Field(..., description="消息列表")
    decisions: List[DecisionDetail] = Field(default_factory=list, description="决策列表")


# =============================================================================
# 审核历史列表端点
# =============================================================================

@history_router.get(
    "/list",
    response_model=HistoryListResponse,
    summary="获取合同审核历史列表",
    description="获取当前用户的合同审核会话列表，支持分页和筛选",
)
async def get_history(
    request: Request,
    page: int = 1,
    page_size: int = 20,
    status_filter: Optional[str] = None,
    risk_level: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> HistoryListResponse:
    """获取合同审核历史列表端点

    查询流程：
    1. 验证用户身份
    2. 构建 SQL 查询条件
    3. 查询 contract_sessions 表
    4. 返回分页结果
    """
    try:
        current_user = await get_current_user_from_request(request)
        user_id = int(current_user["sub"])
    except Exception as exc:
        logger.warning(f"合同审核历史查询认证失败: {exc}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证失败，请在 Authorization 头部携带有效的 JWT 令牌",
        )

    if page < 1:
        page = 1
    if page_size < 1 or page_size > 100:
        page_size = 20

    conn = await get_db_connection()

    # 计算总记录数
    count_sql = "SELECT COUNT(*) FROM contract_sessions WHERE user_id = $1"
    count_params = [user_id]
    param_idx = 2

    if status_filter:
        count_sql += f" AND status = ${param_idx}"
        count_params.append(status_filter)
        param_idx += 1
    if risk_level:
        count_sql += f" AND risk_level = ${param_idx}"
        count_params.append(risk_level)
        param_idx += 1
    if start_date:
        count_sql += f" AND created_at >= ${param_idx}"
        count_params.append(start_date)
        param_idx += 1
    if end_date:
        count_sql += f" AND created_at <= ${param_idx}"
        count_params.append(end_date)
        param_idx += 1

    total_count = await conn.fetchval(count_sql, *count_params)

    # 查询分页数据
    query_sql = """
        SELECT id, title, status, risk_level, risk_score, metadata,
               created_at::text, updated_at::text
        FROM contract_sessions WHERE user_id = $1
    """
    query_params = [user_id]
    param_idx = 2

    if status_filter:
        query_sql += f" AND status = ${param_idx}"
        query_params.append(status_filter)
        param_idx += 1
    if risk_level:
        query_sql += f" AND risk_level = ${param_idx}"
        query_params.append(risk_level)
        param_idx += 1
    if start_date:
        query_sql += f" AND created_at >= ${param_idx}"
        query_params.append(start_date)
        param_idx += 1
    if end_date:
        query_sql += f" AND created_at <= ${param_idx}"
        query_params.append(end_date)
        param_idx += 1

    query_sql += " ORDER BY created_at DESC"
    offset = (page - 1) * page_size
    query_sql += f" LIMIT ${param_idx} OFFSET ${param_idx + 1}"
    query_params.extend([page_size, offset])

    rows = await conn.fetch(query_sql, *query_params)

    # 构建响应列表
    items = []
    for row in rows:
        metadata = row["metadata"] if isinstance(row["metadata"], dict) else json.loads(row["metadata"] or "{}")
        items.append(SessionSummary(
            id=row["id"], title=row["title"], status=row["status"],
            risk_level=row["risk_level"], risk_score=row["risk_score"],
            created_at=row["created_at"], updated_at=row["updated_at"],
            mode=metadata.get("mode", "normal"),
            file_id=metadata.get("file_id", ""),
        ))

    return HistoryListResponse(
        items=items, total=total_count, page=page, page_size=page_size,
    )


# =============================================================================
# 会话详情端点
# =============================================================================

@history_router.get(
    "/detail/{session_id}",
    response_model=SessionDetailResponse,
    summary="获取合同审核会话详情",
    description="获取指定合同审核会话的完整信息",
)
async def get_session_detail(
    session_id: int,
    request: Request,
) -> SessionDetailResponse:
    """获取合同审核会话详情端点

    查询流程：
    1. 验证用户身份
    2. 查询 contract_sessions 表
    3. 校验数据权限
    4. 查询 contract_messages 和 contract_decisions 表
    5. 组合返回完整会话详情
    """
    try:
        current_user = await get_current_user_from_request(request)
        user_id = int(current_user["sub"])
        user_role = current_user.get("role", "submitter")
    except Exception as exc:
        logger.warning(f"合同审核会话详情查询认证失败: {exc}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证失败",
        )

    conn = await get_db_connection()

    # 查询会话基本信息
    session_row = await conn.fetchrow(
        """
        SELECT id, user_id, title, status, risk_level, risk_score,
               created_at::text, updated_at::text
        FROM contract_sessions WHERE id = $1
        """,
        session_id,
    )

    if not session_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"合同审核会话 {session_id} 不存在",
        )

    # 校验数据权限
    if user_role != "admin" and session_row["user_id"] != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限查看此合同审核会话",
        )

    # 查询消息列表
    message_rows = await conn.fetch(
        """
        SELECT id, session_id, role, content, thinking, is_final, created_at::text
        FROM contract_messages WHERE session_id = $1 ORDER BY created_at ASC
        """,
        session_id,
    )

    messages = [
        MessageDetail(
            id=row["id"], session_id=row["session_id"], role=row["role"],
            content=row["content"], thinking=row["thinking"],
            is_final=row["is_final"], created_at=row["created_at"],
        ) for row in message_rows
    ]

    # 查询决策列表
    decision_rows = await conn.fetch(
        """
        SELECT id, session_id, decision_type, decision_result, risk_items, created_at::text
        FROM contract_decisions WHERE session_id = $1 ORDER BY created_at ASC
        """,
        session_id,
    )

    decisions = [
        DecisionDetail(
            id=row["id"], session_id=row["session_id"],
            decision_type=row["decision_type"],
            decision_result=row["decision_result"] if isinstance(row["decision_result"], dict) else json.loads(row["decision_result"] or "{}"),
            risk_items=row["risk_items"] if isinstance(row["risk_items"], list) else json.loads(row["risk_items"] or "[]"),
            created_at=row["created_at"],
        ) for row in decision_rows
    ]

    return SessionDetailResponse(
        id=session_row["id"], title=session_row["title"],
        status=session_row["status"], risk_level=session_row["risk_level"],
        risk_score=session_row["risk_score"],
        created_at=session_row["created_at"], updated_at=session_row["updated_at"],
        messages=messages, decisions=decisions,
    )
