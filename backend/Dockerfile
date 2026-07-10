# =============================================================================
# 合同智能审核系统 - 多阶段构建 Dockerfile
# =============================================================================
# 构建策略：使用多阶段构建，最终镜像仅包含运行时依赖
# 阶段1 (builder): 安装依赖，编译原生扩展
# 阶段2 (runtime): 仅复制安装结果和应用代码，镜像体积最小化
# =============================================================================

# ------------------------------
# 阶段1：依赖构建
# ------------------------------
FROM python:3.11-slim AS builder

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# 安装构建所需的系统依赖（asyncpg 需要 libpq 编译支持）
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# 创建虚拟环境
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# 复制依赖清单并安装（利用 Docker 层缓存机制）
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# ------------------------------
# 阶段2：运行时镜像
# ------------------------------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# 安装运行时系统依赖
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 创建非 root 用户运行应用，提升容器安全性
RUN groupadd -r appgroup && \
    useradd -r -g appgroup -d /app -s /sbin/nologin appuser

WORKDIR /app

# 从构建阶段复制虚拟环境
COPY --from=builder /opt/venv /opt/venv

# 复制应用代码
COPY app/ /app/app/

# 创建文件上传目录并设置权限
RUN mkdir -p /app/uploads && \
    chown -R appuser:appgroup /app/uploads

# 切换到非 root 用户
USER appuser

# 声明容器暴露端口
EXPOSE 8000

# 声明健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 容器启动命令
CMD ["uvicorn", "app.app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "2", \
     "--loop", "uvloop"]
