"""
@fileoverview pytest 测试配置和公共 fixtures
@description 智能合同审核系统的 pytest 测试基础设施，定义所有测试共享的 fixtures。

  fixtures 列表：
  - event_loop：异步事件循环，为 pytest-asyncio 提供执行环境
  - db_pool：测试专用的 PostgreSQL 连接池
  - conn：单个数据库连接，用于直接 SQL 操作

  测试数据库说明：
  - 测试使用独立的测试数据库（smart_review_contract_test）
  - 与生产数据库完全隔离

@author smart-review-contract 开源社区
@license MIT
"""

import asyncio
import os

import pytest
import asyncpg

# =============================================================================
# 测试环境配置
# =============================================================================
TEST_DB_HOST = os.getenv("TEST_DB_HOST", "localhost")
TEST_DB_PORT = int(os.getenv("TEST_DB_PORT", "5432"))
TEST_DB_DATABASE = os.getenv("TEST_DB_DATABASE", "smart_review_contract_test")
TEST_DB_USER = os.getenv("TEST_DB_USER", "postgres")
TEST_DB_PASSWORD = os.getenv("TEST_DB_PASSWORD", "test_password")


# =============================================================================
# pytest fixtures
# =============================================================================

@pytest.fixture(scope="session")
def event_loop():
    """异步事件循环 fixture

    为 pytest-asyncio 提供异步测试执行环境。
    scope="session" 表示整个测试会话共享一个事件循环。
    """
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
async def db_pool():
    """测试专用 PostgreSQL 连接池 fixture

    创建测试专用的 asyncpg 连接池，使用合同审核测试数据库。
    测试会话开始时初始化 Schema，结束时清理测试数据。
    """
    pool = await asyncpg.create_pool(
        host=TEST_DB_HOST,
        port=TEST_DB_PORT,
        database=TEST_DB_DATABASE,
        user=TEST_DB_USER,
        password=TEST_DB_PASSWORD,
        min_size=2,
        max_size=5,
    )

    # 初始化数据库 Schema
    async with pool.acquire() as conn:
        init_sql_path = os.path.join(
            os.path.dirname(__file__), "..", "migrations", "init.sql",
        )
        if os.path.exists(init_sql_path):
            with open(init_sql_path, "r", encoding="utf-8") as f:
                init_sql = f.read()
                statements = [
                    stmt.strip()
                    for stmt in init_sql.split(";")
                    if stmt.strip() and not stmt.strip().startswith("--")
                ]
                for stmt in statements:
                    try:
                        await conn.execute(stmt)
                    except asyncpg.PostgresError as exc:
                        if "already exists" not in str(exc):
                            raise

    yield pool

    # 清理测试数据：按合同审核表依赖顺序
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM contract_decisions")
        await conn.execute("DELETE FROM contract_messages")
        await conn.execute("DELETE FROM contract_files")
        await conn.execute("DELETE FROM contract_sessions")
        await conn.execute("DELETE FROM users")

    await pool.close()


@pytest.fixture(scope="function")
async def conn(db_pool):
    """单个数据库连接 fixture

    从连接池获取单个连接，在独立事务中执行。
    测试失败时自动回滚，避免数据残留。
    """
    async with db_pool.acquire() as connection:
        async with connection.transaction():
            yield connection
