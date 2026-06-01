"""
核心模块

本模块包含智能审查应用程序的核心功能，
提供基础服务和实用工具，包括：

核心服务：
- 配置管理和环境变量支持
- 安全工具，用于认证和授权
- 日志设置和管理
- 应用程序设置和常量

安全功能：
- 使用bcrypt的密码哈希和验证
- JWT令牌创建和验证
- 访问令牌管理和过期处理
- 安全配置加载

配置管理：
- 数据库连接设置
- 文件存储路径
- AI模型配置
- MCP服务器设置
- 安全参数
"""

from .config import settings, get_logger
from .security import (
    verify_password,
    get_password_hash,
    create_access_token,
    decode_access_token
)

__version__ = "2.0.0"
__author__ = "采油二厂 + 试油试采"

__all__ = [
    # 配置管理
    "settings",
    "get_logger",
    
    # 安全工具
    "verify_password",
    "get_password_hash",
    "create_access_token",
    "decode_access_token"
]

# 核心模块元数据
CORE_INFO = {
    "configuration": {
        "source": "环境变量 + .env文件",
        "validation": "Pydantic BaseSettings",
        "hot_reload": False,
        "description": "应用程序配置管理"
    },
    "security": {
        "password_hashing": "bcrypt",
        "token_type": "JWT",
        "algorithm": "HS256",
        "description": "认证和安全管理"
    },
    "logging": {
        "format": "timestamp - name - level - message",
        "default_level": "INFO",
        "description": "日志记录和管理"
    }
}