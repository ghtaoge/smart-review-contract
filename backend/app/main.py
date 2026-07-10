"""
@fileoverview FastAPI 应用主入口
@description 智能合同审核系统的 FastAPI 应用主入口，负责应用生命周期管理和组件初始化。

  应用启动流程（lifespan 上下文管理器）：
  1. 初始化 PostgreSQL 连接池 — asyncpg 连接池，支持异步非阻塞数据库访问
  2. 执行数据库 Schema 初始化 — 创建业务表和索引（contract_sessions, contract_messages 等）
  3. 初始化 LangGraph Checkpointer — AsyncPostgresSaver，用于审核流程状态持久化
  4. 初始化 LangGraph Store — PostgresStore，用于跨会话长期记忆数据存储
  5. 编译合同审核流程图 — 将 LangGraph StateGraph 编译为可执行图，绑定 Checkpointer
  6. 注册 API 路由 — 认证、合同审核流、文件上传、历史查询、拓扑可视化

@author smart-review-contract 开源社区
@license MIT
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import auth_router
from app.api.routes.files import files_router
from app.api.routes.history import history_router
from app.api.routes.review import review_router
from app.api.routes.topology import topology_router
from app.config.settings import settings
from app.core.database import close_db_pool, init_db_pool, init_db_schema
from app.core.checkpoint import init_checkpointer
from app.core.store import init_store
from app.modules.contract.graph import build_contract_review_graph

# =============================================================================
# 日志记录器
# =============================================================================
logger = logging.getLogger(__name__)


# =============================================================================
# 应用生命周期管理
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """应用生命周期管理器

    启动流程：
    步骤 1：初始化 PostgreSQL 连接池
    步骤 2：执行数据库 Schema 初始化
    步骤 3：初始化 LangGraph Checkpointer
    步骤 4：初始化 LangGraph Store
    步骤 5：编译合同审核流程图（build_contract_review_graph）

    关闭流程：关闭连接池，释放资源
    """
    # 步骤 1：初始化 PostgreSQL 连接池
    logger.info("开始初始化 PostgreSQL 连接池...")
    await init_db_pool()
    logger.info(
        f"PostgreSQL 连接池初始化完成: "
        f"host={settings.DB_HOST}, port={settings.DB_PORT}, "
        f"database={settings.DB_DATABASE}"
    )

    # 步骤 2：执行数据库 Schema 初始化
    logger.info("开始初始化数据库 Schema...")
    await init_db_schema()
    logger.info("数据库 Schema 初始化完成，业务表和索引已就绪")

    # 步骤 3：初始化 LangGraph Checkpointer
    logger.info("开始初始化 LangGraph Checkpointer...")
    checkpointer = await init_checkpointer()
    logger.info("LangGraph Checkpointer 初始化完成")

    # 步骤 4：初始化 LangGraph Store
    logger.info("开始初始化 LangGraph Store...")
    store = await init_store()
    logger.info("LangGraph Store 初始化完成")

    # 步骤 5：编译合同审核流程图
    # build_contract_review_graph 构建合同审核专用 LangGraph StateGraph
    logger.info("开始编译合同审核流程图...")
    contract_graph_builder = build_contract_review_graph(
        checkpointer=checkpointer,
        store=store,
    )
    compiled_graph = contract_graph_builder.compile(
        checkpointer=checkpointer,
        interrupt_before=["legal_review_decision", "escalate"],  # 在法律审核决策和上报节点前中断
    )
    app.state.contract_review_graph = compiled_graph
    app.state.checkpointer = checkpointer
    app.state.store = store
    logger.info("合同审核流程图编译完成，图实例已绑定 Checkpointer 和 Store")

    # 应用启动完成
    logger.info(
        f"智能合同审核系统启动完成: "
        f"app_name={settings.APP_NAME}, "
        f"env={settings.APP_ENV}, "
        f"port={settings.APP_PORT}"
    )

    yield

    # 关闭流程：清理资源
    logger.info("开始关闭数据库连接池...")
    await close_db_pool()
    logger.info("数据库连接池已关闭，应用资源清理完成")


# =============================================================================
# FastAPI 应用实例
# =============================================================================
app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "智能合同审核系统 API — 基于 LangGraph 的多步骤合同审核流程引擎，"
        "支持合同 OCR 识别、条款提取、合规性检查、风险评估、法律审核决策等完整审核链路。"
        "通过 SSE 实时推送审核进度，支持 interrupt 中断恢复和检查点回滚。"
    ),
    version="1.0.0",
    lifespan=lifespan,
)


# =============================================================================
# CORS 中间件配置
# =============================================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


# =============================================================================
# 注册 API 路由
# =============================================================================
# 认证路由：/api/auth
app.include_router(auth_router, prefix="/api")

# 合同审核流路由：/api/contract/review
app.include_router(review_router, prefix="/api")

# 合同文件上传路由：/api/contract/files
app.include_router(files_router, prefix="/api")

# 合同审核历史路由：/api/contract/history
app.include_router(history_router, prefix="/api")

# 合同图结构可视化路由：/api/contract/topology
app.include_router(topology_router, prefix="/api")


# =============================================================================
# 健康检查端点
# =============================================================================
@app.get(
    "/health",
    summary="健康检查",
    description="检查服务是否正常运行",
    tags=["运维"],
)
async def health_check() -> dict:
    """健康检查端点

    返回服务运行状态和基本信息。
    """
    from app.core.database import get_db_connection
    db_connected = False
    try:
        conn = await get_db_connection()
        await conn.fetchval("SELECT 1")
        db_connected = True
    except Exception:
        db_connected = False

    # 检查合同审核图编译状态
    graph_ready = hasattr(app.state, "contract_review_graph") and app.state.contract_review_graph is not None

    return {
        "status": "healthy" if db_connected and graph_ready else "degraded",
        "app_name": settings.APP_NAME,
        "version": "1.0.0",
        "environment": settings.APP_ENV,
        "db_connected": db_connected,
        "graph_ready": graph_ready,
    }
