from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.db import crud
from app.db.models.user import User
from app.db.db_session import get_db
from app.schemas.sch_JWT import TokenData
from app.core import security
from app.services.mcp_client_service import MCPClientService

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login" # 根据您的 API 路径调整
)

def get_current_user(
    db: Session = Depends(get_db), token: str = Depends(oauth2_scheme)
) -> User:
    """
    解码JWT token，验证用户是否存在且处于活动状态。
    """
    try:
        payload = security.decode_access_token(token)
        if payload is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="身份验证失败",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token_data = TokenData(**payload)
        if token_data.user_id is None: 
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="身份验证失败",
                headers={"WWW-Authenticate": "Bearer"},
            )
    except (jwt.JWTError, ValidationError) as e:
        print(f"Token validation error: {e}") # 调试信息
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"身份验证失败, error: {e}",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user = crud.user_manager.get(db, id=token_data.user_id) 
    if not user:
        raise HTTPException(status_code=404, detail="未找到用户")
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    检查当前用户是否处于活动状态。
    """
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="非活动用户")
    return current_user


def get_current_active_superuser(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """
    检查当前用户是否是超级用户。
    """
    if not crud.user_manager.is_superuser(current_user):
        raise HTTPException(
            status_code=403, detail="用户未拥有权限"
        )
    return current_user

async def get_mcp_service(request: Request) -> MCPClientService: 
    """
    获取MCPClientService应用实例，确保其已初始化。
    """
    mcp_service = getattr(request.app.state, "mcp_service", None)
    if mcp_service is None or not mcp_service._initialized:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MCP服务不可用，请稍后再试",
        )
    return mcp_service
