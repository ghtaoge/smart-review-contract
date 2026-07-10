"""
合同智能审核系统 — AsyncPostgresSaver 单例模块
============================================================

本模块实现 LangGraph 的 AsyncPostgresSaver 单例管理模式，
提供状态持久化（checkpoint）功能，支持审核流程的中断恢复。

LangGraph Checkpoint 机制说明：
    1. 状态持久化：每个图执行步骤的状态存储在 PostgreSQL 中
    2. 中断恢复：审核流程因异常中断时可从最近的检查点恢复
    3. 状态回溯：管理员可查看审核流程的每一步状态变化

合同审核场景的 Interrupt 使用：
    - risk_assessment 判定 medium 风险 → legal_review 节点（interrupt）
    - risk_assessment 判定 high 风险 → legal_director 节点（interrupt）
    - legal_review 拒绝后回环 → clause_extraction 重新提取

版权声明：开源项目，MIT License
"""

import logging
from typing import Optional

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.config.settings import get_app_settings

# ============================================================================
# 日志记录器
# ============================================================================
logger = logging.getLogger("smart-review-contract.checkpoint")


# ============================================================================
# 全局 Checkpointer 单例变量
# ============================================================================
_checkpointer: Optional[AsyncPostgresSaver] = None


# ============================================================================
# Checkpointer 管理函数
# ============================================================================


async def init_checkpointer() -> AsyncPostgresSaver:
    """
    初始化 LangGraph AsyncPostgresSaver 单例

    在应用启动时调用，创建 AsyncPostgresSaver 实例并完成数据库迁移。

    Returns:
        AsyncPostgresSaver: 初始化完成的检查点存储实例
    """
    global _checkpointer
    settings = get_app_settings()

    dsn = settings.database.get_dsn()

    logger.info(
        "初始化 LangGraph AsyncPostgresSaver: host=%s, port=%s, database=%s",
        settings.database.host,
        settings.database.port,
        settings.database.database,
    )

    _checkpointer = AsyncPostgresSaver.from_conn_string(conn_string=dsn)

    # 执行数据库迁移（创建 checkpoints 相关表结构）
    await _checkpointer.setup()

    logger.info("LangGraph AsyncPostgresSaver 初始化完成")

    return _checkpointer


async def close_checkpointer() -> None:
    """
    关闭 LangGraph AsyncPostgresSaver 连接

    在应用关闭时调用。
    """
    global _checkpointer

    if _checkpointer is not None:
        logger.info("关闭 LangGraph AsyncPostgresSaver 连接...")
        if hasattr(_checkpointer, 'close'):
            await _checkpointer.close()
        _checkpointer = None
        logger.info("LangGraph AsyncPostgresSaver 连接已关闭")


def get_checkpointer() -> Optional[AsyncPostgresSaver]:
    """
    获取 LangGraph AsyncPostgresSaver 全局单例

    Returns:
        Optional[AsyncPostgresSaver]: 检查点存储实例，未初始化时为 None
    """
    return _checkpointer
