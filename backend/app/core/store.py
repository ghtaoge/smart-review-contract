"""
合同智能审核系统 — PostgresStore 单例模块

本模块为 LangGraph 提供跨会话的长期记忆存储能力，基于 PostgreSQL 实现。

LangGraph 提供两种持久化机制：
1. Checkpoint（检查点）— 短期状态持久化（单次图执行）
2. Store（长期记忆）— 跨会话数据持久化（永久保存）

Store 在合同审核场景中的应用：
- 供应商历史审核记录（supplier_profile 命名空间）
- 用户偏好设置（user_preference 命名空间）
- 黑名单（blacklist 命名空间）
- 合规规则库（compliance_rules 命名空间）

版权声明：开源项目，MIT License
"""

from contextlib import AbstractContextManager
from typing import Optional

from langgraph.store.postgres import PostgresStore

from app.config.settings import get_app_settings


# ============================================================================
# 全局单例变量
# ============================================================================

_store: Optional[PostgresStore] = None
_store_cm: Optional[AbstractContextManager[PostgresStore]] = None


# ============================================================================
# 公共 API
# ============================================================================


def init_store() -> PostgresStore:
    """
    初始化 PostgresStore 单例 — 在应用 lifespan startup 中调用

    执行以下操作：
    1. 从全局配置获取 PostgreSQL 连接字符串
    2. 创建 PostgresStore 上下文管理器
    3. 进入上下文管理器获取实际 Store 实例
    4. 执行 setup() 创建数据库表结构
    5. 将实例保存到全局变量

    Returns:
        PostgresStore: 初始化完成后的单例实例
    """
    global _store, _store_cm

    if _store is not None:
        return _store

    settings = get_app_settings()
    postgres_uri = settings.database.get_dsn()

    _store_cm = PostgresStore.from_conn_string(postgres_uri)
    _store = _store_cm.__enter__()
    _store.setup()

    return _store


def get_store() -> PostgresStore:
    """
    获取 PostgresStore 单例实例

    Returns:
        PostgresStore: 全局单例实例
    """
    global _store

    if _store is None:
        _store = init_store()

    return _store


def close_store() -> None:
    """
    关闭 PostgresStore 连接 — 在应用 lifespan shutdown 中调用
    """
    global _store, _store_cm

    if _store_cm is not None:
        _store_cm.__exit__(None, None, None)

    _store = None
    _store_cm = None
