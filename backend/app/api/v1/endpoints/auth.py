from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db import crud
from app.schemas.sch_JWT import Token
from app.schemas.sch_user import User, UserCreate, UserPasswordReset
from app.schemas.sch_base_response import BaseResponse
from app.core import security
from app.core.config import settings, get_logger
from app.api.v1 import deps
from app.db.db_session import get_db
from app.db.models.user import User as DBUser 

logger = get_logger(__name__)

router = APIRouter()

@router.post("/login", response_model=BaseResponse[Token])
def login_for_access_token(
    db: Session = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()
):
    """
    OAuth2兼容的token登录，获取access token。
        请求头：Content-Type: application/x-www-form-urlencoded
        请求参数：username=用户名或邮箱&password=密码
        响应体：{
            "code": 0,
            "msg": "登录成功",
            "data": {
                "access_token": "string",
                "token_type": "bearer"
            }
        }
    """
    user = crud.user_manager.get_by_username(db, username=form_data.username)
    if not user:
        user = crud.user_manager.get_by_email(db, email=form_data.username)

    if not user or not security.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码有误，请重试",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="非法用户")
    
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = security.create_access_token(
        data={"sub": user.username, "user_id": user.id}, expires_delta=access_token_expires
    )
    token_data = Token(access_token=access_token, token_type="bearer")
    return BaseResponse(code=0, msg="登录成功", data=token_data)

@router.post("/register", response_model=BaseResponse[User])
def register_user(
    *,
    db: Session = Depends(get_db),
    user_in: UserCreate,
):
    """
    创建新用户。
        请求头：Content-Type: application/json
        请求体：{
            "username": "string", 
            "password": "string", 
            "email": "string",    // 可选
            "is_active": true,    // 可选, 默认为 true
            "is_superuser": false // 可选, 默认为 false
        }
        响应体：{
            "code": 0,
            "msg": "注册成功",
            "data": {
                "id": 1,
                "username": "string",
                "email": "string",
                "is_active": true,
                "is_superuser": false,
                "created_at": "datetime"
        }
    """
    user = crud.user_manager.get_by_username(db, username=user_in.username)
    if user:
        raise HTTPException(
            status_code=400,
            detail="用户名已被注册，请更换其它用户名",
        )
    if user_in.email:
        user_by_email = crud.user_manager.get_by_email(db, email=user_in.email)
        if user_by_email:
            raise HTTPException(
                status_code=400,
                detail="邮箱已被注册，请更换其它邮箱",
            )
    
    db_user_obj = crud.user_manager.create(db, obj_in=user_in)
    
    return BaseResponse(code=0, msg="注册成功", data=db_user_obj)


@router.put("/reset", response_model=BaseResponse[User])
def reset_current_user_password(
    password_data: UserPasswordReset,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(deps.get_current_active_user), 
):
    """
    重置当前用户的密码。
        请求头：Authorization: Bearer <access_token>
        请求体：{ "new_password": "string" }
        响应体：{
            "code": 0,
            "msg": "密码重置成功",
            "data": { ... updated user data ... }
        }
    """
    if not password_data.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="新密码不能为空",
        )

    updated_user = crud.user_manager.update(
        db, 
        db_obj=current_user, 
        obj_in={"password": password_data.new_password} 
    )
    user_response = User.model_validate(updated_user)
    return BaseResponse(code=0, msg="密码重置成功", data=user_response)


@router.get("/me", response_model=BaseResponse[User])
def read_users_me(
    current_user: DBUser = Depends(deps.get_current_active_user), 
):
    """
    获取当前用户信息。
        请求头：Authorization: Bearer <access_token>
        请求体：无
        响应体：{
            "code": 0,
            "msg": "获取用户信息成功",
            "data": {
                "id": 1,
                "username": "string",
                "email": "string",
                "is_active": bool,
                "is_superuser": bool,
                "created_at": "datetime"
        }
    """
    
    user_response = User.model_validate(current_user)
    return BaseResponse(code=0, msg="获取用户信息成功", data=user_response)