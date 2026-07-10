"""
@fileoverview SSE 合同审核流路由模块
@description 智能合同审核系统的核心审核流程接口，基于 Server-Sent Events (SSE) 实现
  流式审核输出。本模块提供三个核心端点：

  1. stream_review — 启动新的合同审核流，通过 SSE 实时推送审核进度
  2. resume_review — 恢复因人工干预（interrupt）而暂停的合同审核流
  3. rollback_review — 回滚到指定检查点，重新执行合同审核流程

  SSE 事件类型：
  - contract_review_started：审核流启动
  - contract_progress：审核进度更新（节点执行进度）
  - contract_interrupt：流程中断，需人工决策
  - contract_completed：审核流程完成，含最终结论
  - contract_error：审核流程异常

  interrupt 恢复机制：
  - 当合同审核遇到中等或高风险条款时，LangGraph 通过 interrupt 暂停执行
  - 用户通过 resume_review 端点提交决策（approve/reject/supplement）
  - 回滚功能允许选择特定检查点重新开始审核

@author smart-review-contract 开源社区
@license MIT
"""

import json
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.config.settings import settings
from app.core.auth import get_current_user_from_request
from app.core.streaming import stream_graph_execution

# =============================================================================
# 日志记录器
# =============================================================================
logger = logging.getLogger(__name__)

# =============================================================================
# 路由器实例
# =============================================================================
# 合同审核路由前缀为 /contract/review，与财务审核区分
review_router = APIRouter(prefix="/contract/review", tags=["合同审核"])


# =============================================================================
# Pydantic 请求/响应模型
# =============================================================================

class ContractReviewRequest(BaseModel):
    """合同审核请求模型

    用户发起一次新的合同审核时提交的数据结构。
    file_id 由文件上传接口返回，mode 决定审核流程的严格程度。
    """
    # 待审核合同文件的唯一标识
    file_id: str = Field(
        ..., description="待审核合同文件的唯一标识",
        examples=["20240115_abc123_contract.pdf"],
    )
    # 审核模式：normal 为标准审核，strict 增加法律合规专项检查
    mode: str = Field(
        default="normal",
        description="审核模式：normal（标准审核）或 strict（严格审核，增加法律合规专项检查）",
        examples=["normal"],
    )
    # 用户补充说明，可选；用于向 AI 提供额外的合同审核上下文信息
    description: Optional[str] = Field(
        default=None, max_length=2000,
        description="用户补充说明，可选，如合同类型、签约方背景等",
        examples=["此合同为 SaaS 服务采购合同，签约方为某科技公司"],
    )


class ResumeRequest(BaseModel):
    """恢复审核请求模型

    当审核流程因 interrupt 而暂停后，用户通过此请求恢复流程。
    """
    # 审核会话的唯一标识
    thread_id: str = Field(
        ..., description="审核会话唯一标识",
        examples=["thread_20240115_001"],
    )
    # 人工审核决策：approve 通过、reject 拒绝、supplement 补充信息后继续
    decision: str = Field(
        ..., description="人工审核决策：approve/reject/supplement",
        examples=["approve"],
    )
    # 人工审核意见，必填
    comment: str = Field(
        ..., min_length=1, max_length=2000,
        description="人工审核意见",
        examples=["条款合理，风险可控，同意签署"],
    )
    # 补充信息，仅 decision 为 supplement 时有效
    supplement_data: Optional[str] = Field(
        default=None, max_length=5000,
        description="补充信息内容",
        examples=["补充：此合同已有前期意向书支撑"],
    )


class RollbackRequest(BaseModel):
    """回滚检查点请求模型"""
    thread_id: str = Field(
        ..., description="审核会话唯一标识",
        examples=["thread_20240115_001"],
    )
    checkpoint_id: str = Field(
        ..., description="目标检查点 ID",
        examples=["checkpoint_20240115_step3"],
    )


class ContractReviewStatusResponse(BaseModel):
    """合同审核状态响应模型"""
    thread_id: str = Field(..., description="审核会话标识")
    status: str = Field(..., description="审核状态：active/completed/interrupted/error")
    current_node: str = Field(..., description="当前执行的审核节点名称")
    risk_level: str = Field(..., description="当前风险等级")
    risk_score: float = Field(..., description="当前风险评分（0-100）")


# =============================================================================
# SSE 流式审核端点
# =============================================================================

@review_router.post(
    "/stream",
    summary="启动合同审核流（SSE）",
    description="启动新的合同审核流程，通过 SSE 实时推送审核进度、节点状态和风险信息",
)
async def stream_review(
    request: ContractReviewRequest,
    http_request: Request,
) -> StreamingResponse:
    """启动合同审核流端点

    SSE 流式审核流程：
    1. 验证用户身份
    2. 构建审核初始状态（包含 file_id、mode、description、user_id）
    3. 生成唯一的 thread_id
    4. 在数据库中创建审核会话记录
    5. 启动 SSE 流式输出，推送以下事件类型：
       - contract_review_started：审核流启动
       - contract_progress：节点执行进度
       - contract_interrupt：流程中断需人工决策
       - contract_completed：审核完成含最终结论
       - contract_error：审核异常
    """
    # 提取并验证用户身份
    try:
        current_user = await get_current_user_from_request(http_request)
        user_id = int(current_user["sub"])
        username = current_user["username"]
    except Exception as exc:
        logger.warning(f"合同审核流启动认证失败: {exc}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证失败，请在 Authorization 头部携带有效的 JWT 令牌",
        )

    # 验证审核模式参数
    if request.mode not in ("normal", "strict"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的审核模式 '{request.mode}'，仅支持 normal 或 strict",
        )

    # 构建审核初始状态
    initial_state = {
        "file_id": request.file_id,
        "mode": request.mode,
        "description": request.description or "",
        "user_id": user_id,
        "username": username,
        "messages": [],
        "risk_level": "low",
        "risk_score": 0.0,
    }

    # 生成 thread_id
    from datetime import datetime, timezone
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    thread_id = f"thread_{user_id}_{timestamp}"

    logger.info(f"启动合同审核流: thread_id={thread_id}, file_id={request.file_id}, mode={request.mode}")

    # 在数据库中创建审核会话记录
    from app.core.database import get_db_connection
    conn = await get_db_connection()
    await conn.execute(
        """
        INSERT INTO contract_sessions (user_id, title, status, metadata)
        VALUES ($1, $2, $3, $4)
        """,
        user_id,
        f"合同审核 - {request.file_id}",
        "active",
        json.dumps({
            "thread_id": thread_id,
            "file_id": request.file_id,
            "mode": request.mode,
            "description": request.description or "",
        }),
    )

    # 启动 SSE 流式输出
    return StreamingResponse(
        stream_graph_execution(
            thread_id=thread_id,
            initial_state=initial_state,
            mode=request.mode,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# =============================================================================
# 恢复中断审核端点
# =============================================================================

@review_router.post(
    "/resume",
    response_model=ContractReviewStatusResponse,
    summary="恢复中断的合同审核",
    description="恢复因 interrupt 而暂停的合同审核流程，附带人工审核决策和意见",
)
async def resume_review(
    request: ResumeRequest,
    http_request: Request,
) -> ContractReviewStatusResponse:
    """恢复中断的合同审核端点

    interrupt 恢复机制流程：
    1. 验证用户身份
    2. 从 LangGraph 检查点中加载暂停状态
    3. 将用户决策注入到恢复状态
    4. 根据决策类型选择执行路径
    5. 更新数据库会话状态
    """
    try:
        current_user = await get_current_user_from_request(http_request)
        user_id = int(current_user["sub"])
    except Exception as exc:
        logger.warning(f"合同审核恢复认证失败: {exc}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证失败，请在 Authorization 头部携带有效的 JWT 令牌",
        )

    # 验证决策参数
    if request.decision not in ("approve", "reject", "supplement"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的审核决策 '{request.decision}'，仅支持 approve、reject 或 supplement",
        )

    # 构建恢复指令
    resume_value = {
        "decision": request.decision,
        "comment": request.comment,
        "supplement_data": request.supplement_data or "",
        "user_id": user_id,
    }

    logger.info(
        f"恢复合同审核流: thread_id={request.thread_id}, "
        f"decision={request.decision}, user_id={user_id}"
    )

    # 恢复图执行
    from app.core.streaming import resume_graph_execution
    try:
        result_state = await resume_graph_execution(
            thread_id=request.thread_id,
            resume_value=resume_value,
        )
    except ValueError as exc:
        logger.error(f"合同审核恢复失败: {exc}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"审核会话不存在或无法恢复: {exc}",
        )
    except Exception as exc:
        logger.error(f"合同审核恢复异常: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"审核恢复失败: {exc}",
        )

    # 更新数据库会话状态
    conn = await get_db_connection()
    new_status = result_state.get("status", "active")
    risk_level = result_state.get("risk_level", "low")
    risk_score = result_state.get("risk_score", 0.0)
    await conn.execute(
        """
        UPDATE contract_sessions
        SET status = $1, risk_level = $2, risk_score = $3, updated_at = NOW()
        WHERE metadata->>'thread_id' = $4
        """,
        new_status, risk_level, risk_score, request.thread_id,
    )

    return ContractReviewStatusResponse(
        thread_id=request.thread_id,
        status=new_status,
        current_node=result_state.get("current_node", ""),
        risk_level=risk_level,
        risk_score=risk_score,
    )


# =============================================================================
# 回滚检查点端点
# =============================================================================

@review_router.post(
    "/rollback",
    response_model=ContractReviewStatusResponse,
    summary="回滚合同审核检查点",
    description="回滚到指定检查点，从该点重新执行合同审核流程",
)
async def rollback_review(
    request: RollbackRequest,
    http_request: Request,
) -> ContractReviewStatusResponse:
    """回滚检查点端点

    回滚流程：
    1. 验证用户身份
    2. 查询指定 thread_id 的检查点记录
    3. 将状态回滚到目标检查点
    4. 从目标检查点重新开始执行审核
    5. 更新数据库会话状态
    """
    try:
        current_user = await get_current_user_from_request(http_request)
        user_id = int(current_user["sub"])
    except Exception as exc:
        logger.warning(f"合同审核回滚认证失败: {exc}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证失败，请在 Authorization 头部携带有效的 JWT 令牌",
        )

    logger.info(
        f"回滚合同审核流: thread_id={request.thread_id}, "
        f"checkpoint_id={request.checkpoint_id}, user_id={user_id}"
    )

    # 执行回滚操作
    from app.core.streaming import rollback_graph_execution
    try:
        result_state = await rollback_graph_execution(
            thread_id=request.thread_id,
            checkpoint_id=request.checkpoint_id,
        )
    except ValueError as exc:
        logger.error(f"合同审核回滚失败: {exc}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"检查点不存在或无法回滚: {exc}",
        )
    except Exception as exc:
        logger.error(f"合同审核回滚异常: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"审核回滚失败: {exc}",
        )

    # 更新数据库会话状态
    conn = await get_db_connection()
    new_status = result_state.get("status", "active")
    risk_level = result_state.get("risk_level", "low")
    risk_score = result_state.get("risk_score", 0.0)
    await conn.execute(
        """
        UPDATE contract_sessions
        SET status = $1, risk_level = $2, risk_score = $3, updated_at = NOW()
        WHERE metadata->>'thread_id' = $4
        """,
        new_status, risk_level, risk_score, request.thread_id,
    )

    return ContractReviewStatusResponse(
        thread_id=request.thread_id,
        status=new_status,
        current_node=result_state.get("current_node", ""),
        risk_level=risk_level,
        risk_score=risk_score,
    )
