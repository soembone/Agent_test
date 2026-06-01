import os
from pydantic_settings import BaseSettings
from typing import Optional
from dotenv import load_dotenv

# 加载 .env 文件中的环境变量
load_dotenv()

class Settings(BaseSettings):
    PROJECT_NAME: str = "Smart Review"
    PROJECT_VERSION: str = "0.8.0"

    # PostgreSQL 配置
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "postgres")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "MyPassword")
    POSTGRES_SERVER: str = os.getenv("POSTGRES_SERVER", "localhost") 
    POSTGRES_PORT: str = os.getenv("POSTGRES_PORT", "5432")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "smart_review")
    POSTGRES_DB_FOR_DATASETS: str = os.getenv("POSTGRES_DB_FOR_DATASETS", "smart_review_datasets")
    DATABASE_URL: str = f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_SERVER}:{POSTGRES_PORT}/{POSTGRES_DB}"
    DATABASE_URL_FOR_DATASETS: str = f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_SERVER}:{POSTGRES_PORT}/{POSTGRES_DB_FOR_DATASETS}"

    # JWT 配置
    SECRET_KEY: str = os.getenv("SECRET_KEY", "Mykey") # 强烈建议替换
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440 # token 有效期，单位分钟
    
    # 文件存储路径
    DATA_STORAGE_PATH: str = os.getenv("DATA_STORAGE_PATH", "data_storage")
    REGULATIONS_DIR: str = os.path.join(DATA_STORAGE_PATH, "regulations")
    DATASETS_DIR: str = os.path.join(DATA_STORAGE_PATH, "datasets")
    KNOWLEDGE_DIR: str = os.path.join(DATA_STORAGE_PATH, "knowledge")

    # MCP 配置
    MCP_SERVER_URLS: str = os.getenv("MCP_SERVER_URLS", "http://localhost:18080/sse")
    LLM_MODEL_NAME: str = os.getenv("LLM_MODEL_NAME", "Pro/deepseek-ai/DeepSeek-V3.2") 
    LLM_MODEL_NAME_FOR_EXRACTOR: str = os.getenv("LLM_MODEL_NAME_FOR_EXTRACTOR", "Pro/deepseek-ai/DeepSeek-V3")
    LLM_MODEL_NAME_FOR_PLANNER: str = os.getenv("LLM_MODEL_NAME_FOR_PLANNER", "Pro/deepseek-ai/DeepSeek-V3")
    LLM_MODEL_NAME_FOR_REPORTER: str = os.getenv("LLM_MODEL_NAME_FOR_REPORTER", "Pro/deepseek-ai/DeepSeek-V3")
    MAX_TOOL_ITERATIONS: int = os.getenv("MAX_TOOL_ITERATIONS", 10) # 最大迭代次数
    ENABLE_OPENAI_TOOLCALLS: bool = os.getenv("ENABLE_OPENAI_TOOLCALLS", "false").lower() in ("true", "1", "yes") # 是否启用 OpenAI 工具调用
    
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO") 

    # LLM API KEY
    KUNLUN_APPCODE: Optional[str] = os.getenv("KUNLUN_APPCODE")
    SILICONFLOW_API_KEY: Optional[str] = os.getenv("SILICONFLOW_API_KEY")

    # 嵌入模型
    EMBEDDING_MODEL_NAME: str = os.getenv("EMBEDDING_MODEL_NAME", "Pro/BAAI/bge-m3")

    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")

    # LangGraph 检查点存储配置
    LANGGRAPH_CHECKPOINT_DB: str = os.getenv("LANGGRAPH_CHECKPOINT_DB", "smart_review_checkpoints")
    LANGGRAPH_CHECKPOINT_URL: str = f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_SERVER}:{POSTGRES_PORT}/{LANGGRAPH_CHECKPOINT_DB}"
    
    # LangGraph 配置
    LANGGRAPH_CHECKPOINT_THREAD_TTL: int = int(os.getenv("LANGGRAPH_CHECKPOINT_THREAD_TTL", "86400"))  # 24小时

    class Config:
        case_sensitive = True
        env_file = ".env" 
        env_file_encoding = 'utf-8'

settings = Settings()

# --- 配置与日志 
import logging

class ColoredFormatter(logging.Formatter):
    """彩色日志格式化器"""
    
    # ANSI 颜色代码
    COLORS = {
        'DEBUG': '\033[36m',      # 青色
        'INFO': '\033[32m',       # 绿色
        'WARNING': '\033[33m',    # 黄色
        'ERROR': '\033[31m',      # 红色
        'CRITICAL': '\033[35m',   # 紫色
        'RESET': '\033[0m'        # 重置颜色
    }
    
    def format(self, record):
        # 保存原始的 levelname
        original_levelname = record.levelname
        
        # 给 levelname 添加颜色
        if original_levelname in self.COLORS:
            record.levelname = f"{self.COLORS[original_levelname]}{original_levelname}{self.COLORS['RESET']}"
            
        # 格式化消息
        log_message = super().format(record)
        
        # 恢复原始的 levelname
        record.levelname = original_levelname
        
        return log_message

# 创建彩色格式化器
formatter = ColoredFormatter(
    fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# 配置根日志记录器
root_logger = logging.getLogger()
root_logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

# 清除现有的处理器
for handler in root_logger.handlers[:]:
    root_logger.removeHandler(handler)

# 创建控制台处理器并设置彩色格式化器
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
root_logger.addHandler(console_handler)

logger = logging.getLogger("MCP_App")
logger.info(f"配置已加载: MCP 服务器='{settings.MCP_SERVER_URLS}', LLM 模型='{settings.LLM_MODEL_NAME}'")

def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)

