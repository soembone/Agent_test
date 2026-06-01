from contextlib import contextmanager
import logging
from sqlalchemy import QueuePool, create_engine
from sqlalchemy.orm import sessionmaker, scoped_session, Session
from typing import Generator

from app.core.config import settings

logger = logging.getLogger(__name__)

# 创建 应用数据库引擎，配置连接池
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,  # 检查连接是否有效
    pool_size=10,  # 连接池大小
    max_overflow=20,  # 最大溢出连接数
    pool_timeout=30,  # 获取连接超时时间
    pool_recycle=3600,  # 连接回收时间（1小时）
    poolclass=QueuePool,
    echo=False,  # 生产环境设为False
)

# 创建SessionLocal类
SessionLocal = sessionmaker(
    autocommit=False, 
    autoflush=False, 
    bind=engine
)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI 依赖项，用于获取数据库会话。
    """
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        logger.error(f"数据库会话出错: {e}")
        db.rollback()
        raise
    finally:
        db.close()

@contextmanager
def get_db_context():
    """
    事务管理器，用于API外的数据库服务。
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception as e:
        logger.error(f"数据库上下文出错: {e}")
        db.rollback()
        raise
    finally:
        db.close()

# 创建数据集数据库引擎
datasets_engine = create_engine(
    settings.DATABASE_URL_FOR_DATASETS,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=3600,
    poolclass=QueuePool,
    echo=False,
)

# 创建数据集SessionLocal类
DatasetsSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=datasets_engine
)

def get_datasets_db() -> Generator[Session, None, None]:
    """
    FastAPI 依赖项，用于获取数据集数据库会话。
    """
    db = DatasetsSessionLocal()
    try:
        yield db
    except Exception as e:
        logger.error(f"数据集数据库会话出错: {e}")
        db.rollback()
        raise
    finally:
        db.close()