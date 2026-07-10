"""
@fileoverview 文件上传路由模块
@description 智能合同审核系统的文件上传接口，用于接收用户上传的合同文件。
  上传流程：
  1. 接收上传文件（支持 pdf/jpg/jpeg/png/doc/docx 格式）
  2. 校验文件大小（不超过配置的最大文件大小，默认 20MB）
  3. 校验文件扩展名（仅允许配置中指定的扩展名）
  4. 生成唯一文件名（时间戳前缀 + UUID，防止文件名冲突）
  5. 保存文件到配置的上传目录
  6. 在数据库中创建文件记录，初始 OCR 状态为 pending
  7. 返回文件标识和基本信息

@author smart-review-contract 开源社区
@license MIT
"""

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from app.config.settings import settings
from app.core.auth import get_current_user_from_request
from app.core.database import get_db_connection
from app.core.file_storage import save_upload_file

# =============================================================================
# 日志记录器
# =============================================================================
logger = logging.getLogger(__name__)

# =============================================================================
# 路由器实例
# =============================================================================
# 合同文件上传路由前缀为 /contract/files
files_router = APIRouter(prefix="/contract/files", tags=["合同文件上传"])

# =============================================================================
# 文件类型映射
# =============================================================================
# 根据文件扩展名自动判定文件类型类别
FILE_TYPE_MAPPING = {
    "jpg": "image",
    "jpeg": "image",
    "png": "image",
    "pdf": "document",
    "doc": "document",
    "docx": "document",
}


# =============================================================================
# Pydantic 响应模型
# =============================================================================

class FileUploadResponse(BaseModel):
    """合同文件上传响应模型"""
    file_id: str = Field(..., description="文件唯一标识，审核请求时必须携带")
    filename: str = Field(..., description="服务器存储文件名")
    original_name: str = Field(..., description="用户上传时的原始文件名")
    file_type: str = Field(..., description="文件类型：image/document")
    file_size: int = Field(..., description="文件大小（字节）")
    ocr_status: str = Field(default="pending", description="OCR 处理状态")


# =============================================================================
# 文件上传端点
# =============================================================================

@files_router.post(
    "/upload",
    response_model=FileUploadResponse,
    summary="上传合同文件",
    description="上传合同文件，支持 pdf/jpg/jpeg/png/doc/docx 格式",
    status_code=status.HTTP_201_CREATED,
)
async def upload_file(file: UploadFile) -> FileUploadResponse:
    """合同文件上传端点

    上传流程：
    1. 校验文件扩展名是否在允许列表中
    2. 校验文件大小是否超过最大限制
    3. 生成唯一文件名
    4. 保存文件到磁盘
    5. 在数据库中创建文件记录
    6. 返回文件标识和基本信息

    安全措施：
    - 文件名特殊字符替换，防止路径遍历攻击
    - 扩展名白名单防止上传可执行文件
    """
    # 获取原始文件名和扩展名
    original_name = file.filename or "unknown_file"
    file_ext = os.path.splitext(original_name)[1].lstrip(".").lower()

    # 校验文件扩展名
    allowed_extensions = settings.FILE_ALLOWED_EXTENSIONS
    if file_ext not in allowed_extensions:
        allowed_list = ", ".join(allowed_extensions)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件格式 '{file_ext}'，仅允许: {allowed_list}",
        )

    # 读取文件内容并校验大小
    file_content = await file.read()
    file_size = len(file_content)
    max_size_bytes = settings.FILE_MAX_SIZE_MB * 1024 * 1024
    if file_size > max_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文件大小 {file_size / 1024 / 1024:.2f}MB 超过限制 {settings.FILE_MAX_SIZE_MB}MB",
        )

    # 判定文件类型类别
    file_type = FILE_TYPE_MAPPING.get(file_ext, "document")

    # 生成唯一文件名
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    uuid_short = uuid.uuid4().hex[:8]
    safe_base_name = os.path.splitext(original_name)[0].replace("/", "_").replace("\\", "_").replace("..", "_")
    filename = f"{timestamp}_{uuid_short}_{safe_base_name}.{file_ext}"

    # 保存文件到磁盘
    file_path = await save_upload_file(filename=filename, content=file_content)
    logger.info(f"合同文件上传成功: filename={filename}, size={file_size}, type={file_type}")

    # 在数据库中创建文件记录
    conn = await get_db_connection()

    # 创建临时审核会话用于关联文件
    session_row = await conn.fetchrow(
        """
        INSERT INTO contract_sessions (user_id, title, status, metadata)
        VALUES ($1, $2, 'active', $3)
        RETURNING id
        """,
        0,
        f"合同文件上传 - {original_name}",
        '{"file_upload_pending": true}',
    )
    session_id = session_row["id"]

    # 创建文件记录（使用 contract_files 表）
    await conn.execute(
        """
        INSERT INTO contract_files (session_id, filename, original_name, file_type, file_size, ocr_status)
        VALUES ($1, $2, $3, $4, $5, $6)
        """,
        session_id, filename, original_name, file_type, file_size, "pending",
    )

    return FileUploadResponse(
        file_id=filename,
        filename=filename,
        original_name=original_name,
        file_type=file_type,
        file_size=file_size,
        ocr_status="pending",
    )
