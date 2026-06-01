import uuid
import json
from typing import List, AsyncGenerator, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Body
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db import crud
from app.db.models.user import User
from app.schemas.sch_conversation import(
    ChatMessageSchema, 
    ConversationCreate, 
    ConversationUpdate,
    ConversationSchema,
    ConversationMenuItem,
    UserQuery
)
from app.api.v1 import deps
from app.db.db_session import get_db
from app.services.mcp_client_service import MCPClientService 
from app.core.config import get_logger
from app.schemas.sch_base_response import BaseResponse

logger = get_logger(__name__)

router = APIRouter()

@router.post(
    "/", 
    response_model=BaseResponse[ConversationSchema], 
    status_code=status.HTTP_201_CREATED)
async def create_conversation(
    *,
    db: Session = Depends(get_db),
    conversation_in: ConversationCreate,
    current_user: User = Depends(deps.get_current_active_user),
    mcp_service: MCPClientService = Depends(deps.get_mcp_service) 
):
    """
    创建一个新的对话，与审查会话关联。系统提示词将在创建时从审查会话中获取。
        请求头：Authorization: Bearer <access_token>
        请求体：
            {
                "review_session_id": 1,
                "title": "新对话",
                "additional_data": {}
            }
        响应体：{
            "code": 0,
            "msg": "对话创建成功",
            "data": {
                "id": "uuid-string",
                "title": "新对话",
                "additional_data": {},
                "review_session_id": 1,
                "created_at": "2025-05-25T10:00:00",
                "updated_at": "2025-05-25T10:00:00",
                "chat_messages": []
            }
        }
    """
    review_session = crud.review_session_manager.get(db, id=conversation_in.review_session_id)
    if not review_session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到审查会话")
    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限访问此审查会话")
    if not mcp_service or not mcp_service._initialized:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="MCP服务不可用")

    tools_description = mcp_service.get_mcp_tools_description()
    
    try:
        db_conversation = crud.conversation_manager.create(db=db, obj_in=conversation_in, tools_desc=tools_description)
        logger.info(f"已为审查会话 {conversation_in.review_session_id} 创建对话 {db_conversation.id}")
        return BaseResponse(code=0, msg="对话创建成功", data=db_conversation)
    except Exception as e:
        logger.error(f"为审查会话 {conversation_in.review_session_id} 创建对话失败: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"创建对话失败: {str(e)}")

@router.get(
    "/menu", 
    response_model=BaseResponse[List[ConversationMenuItem]],
)
def get_conversations_menu(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    current_user: User = Depends(deps.get_current_active_user),
):
    """
    获取特定审查会话下的对话列表。用于动态渲染侧边栏对话历史列表。
        请求头：Authorization: Bearer <access_token>
        查询参数：
            review_session_id: int - 审查会话ID
        请求体：无
        响应体：{
            "code": 0,
            "msg": "对话列表获取成功",
            "data": [
                {
                    "id": "uuid-string",
                    "title": "未命名对话"
                }
            ]
        }
    """
    review_session = crud.review_session_manager.get(db, id=review_session_id)
    if not review_session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到审查会话")
    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限访问此审查会话")

    conversations = crud.conversation_manager.get_multi_by_review_session_id(db=db, review_session_id=review_session_id)
    
    # 转换为菜单格式
    menu_items = []
    for conversation in conversations:
        menu_item = ConversationMenuItem(
            id=str(conversation.id),  # 对话ID
            title=conversation.title or "新对话"
        )
        menu_items.append(menu_item)
    
    return BaseResponse(code=0, msg="对话列表获取成功", data=menu_items)

@router.get(
    "/", 
    response_model=BaseResponse[List[ConversationSchema]]
)
def list_conversations_details(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    current_user: User = Depends(deps.get_current_active_user),
):
    """
    列出特定审查会话下的所有对话（完整信息）。
        请求头：Authorization: Bearer <access_token>
        查询参数：
            review_session_id: int - 审查会话ID
        请求体：无
        响应体：{
            "code": 0,
            "msg": "对话列表获取成功",
            "data": [
                {
                    "id": "uuid-string",
                    "title": "未命名对话",
                    "additional_data": {},
                    "review_session_id": 1,
                    "created_at": "2025-05-25T10:00:00",
                    "updated_at": "2025-05-25T10:00:00",
                    "chat_messages": [
                        {
                            "id": "uuid-string",
                            "conversation_id": "uuid-string",
                            "sender_type": "user",
                            "content": "string",
                            "sequence_number": 1,
                            "timestamp": "2025-05-25T10:01:00",
                            "tool_call_id": null,
                            "tool_name": null,
                            "tool_arguments": null,
                            "tool_call_thought": null
                        }
                    ]
                }
            ]
        }
    """
    review_session = crud.review_session_manager.get(db, id=review_session_id)
    if not review_session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到审查会话")
    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限访问此审查会话")

    conversations = crud.conversation_manager.get_multi_by_review_session_id(db=db, review_session_id=review_session_id)
    return BaseResponse(code=0, msg="对话列表获取成功", data=conversations)


@router.get(
    "/{conversation_id}/history/", 
    response_model=BaseResponse[List[ChatMessageSchema]]
)
def get_conversation_history(
    *,
    db: Session = Depends(get_db),
    conversation_id: uuid.UUID,
    current_user: User = Depends(deps.get_current_active_user),
    skip: int = 1,
    limit: int = 100,
):
    """
    获取特定对话的消息历史记录，按时间排序。
    包括用户消息、AI回复、系统消息和工具调用请求。
    工具调用结果可以在sender_type 为 "tool" 的消息中找到。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            conversation_id: uuid - 对话ID
        查询参数：
            skip: int - 跳过的消息数量（可选，默认1，跳过系统提示词）
            limit: int - 返回的消息数量限制（可选，默认100）
        请求体：无
        响应体：{
            "code": 0,
            "msg": "消息历史记录获取成功",
            "data": [
                {
                    "id": "uuid-string",
                    "conversation_id": "uuid-string",
                    "sender_type": "user|assistant|system|tool",
                    "content": "string",
                    "sequence_number": 1,
                    "timestamp": "2025-05-25T10:01:00",
                    "tool_call_id": "string",  // 工具调用时有值
                    "tool_name": "string",     // 工具调用时有值
                    "tool_arguments": "string", // 工具调用时有值
                    "tool_call_thought": "string" // AI对工具调用的推理
                }
            ]
        }
    """
    conversation = crud.conversation_manager.get(db, id=conversation_id)
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到对话")
    
    review_session = crud.review_session_manager.get(db, id=conversation.review_session_id)
    if not review_session or (review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限访问此对话")

    messages = crud.chat_message_manager.get_history_by_conversation(
        db=db, conversation_id=conversation_id, skip=skip, limit=limit, chronological=True
    )
    return BaseResponse(code=0, msg="消息历史记录获取成功", data=messages)

@router.put(
    "/{conversation_id}/",
    response_model=BaseResponse[ConversationSchema]
)
def update_conversation(
    *,
    db: Session = Depends(get_db),
    conversation_id: uuid.UUID,
    conversation_in: ConversationUpdate,
    current_user: User = Depends(deps.get_current_active_user),
):
    """
    更新对话信息（如标题）
    """
    conversation = crud.conversation_manager.get(db, id=conversation_id)
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到对话")
    
    review_session = crud.review_session_manager.get(db, id=conversation.review_session_id)
    if not review_session or (review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限更新此对话")
    
    conversation = crud.conversation_manager.update(db, db_obj=conversation, obj_in=conversation_in)
    return BaseResponse(code=0, msg="更新成功", data=conversation)

@router.delete(
    "/{conversation_id}/",
    response_model=BaseResponse[dict]
)
def delete_conversation(
    *,
    db: Session = Depends(get_db),
    conversation_id: uuid.UUID,
    current_user: User = Depends(deps.get_current_active_user),
):
    """
    删除指定的对话及其所有消息。
        请求头：Authorization: Bearer <access_token>
        路径参数：
            conversation_id: uuid - 对话ID
        请求体：无
        响应体：{
            "code": 0,
            "msg": "对话删除成功",
            "data": {
                "deleted_id": "uuid-string"
            }
        }
    """
    conversation = crud.conversation_manager.get(db, id=conversation_id)
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到对话")

    review_session = crud.review_session_manager.get(db, id=conversation.review_session_id)
    if not review_session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到关联的审查会话")

    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限删除此对话")

    deleted_conversation = crud.conversation_manager.remove(db=db, id=conversation_id)
    if not deleted_conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="删除对话失败，未找到对话")
    
    logger.debug(f"用户ID： {current_user.id} 删除对话： {conversation_id}")
    return BaseResponse(code=0, msg="对话删除成功", data={"deleted_id": str(conversation_id)})


@router.post("/{conversation_id}/query/", response_class=StreamingResponse)
async def stream_conversation_response(
    *,
    db: Session = Depends(get_db),
    conversation_id: uuid.UUID,
    user_query: UserQuery, 
    current_user: User = Depends(deps.get_current_active_user),
    mcp_service: MCPClientService = Depends(deps.get_mcp_service) 
):
    """
    向对话发送用户查询，并通过服务器发送事件（SSE）流式传输响应。
    该流将包括LLM内容块、工具调用请求、工具执行结果和信息。
        
    查看AI工具调用结果：
    1. {"type":"tool_call_request_parsed","data":…} 和 {"type":"tool_result","data":…}
    2. 调用"获取对话历史记录"端点。带有sender_type=="tool"的消息将包含结果。
    存储了"tool_call_id"、"tool_name"、"tool_arguments"（已发送）和"tool_call_thought"（AI对该调用的推理）。
    
        请求头：
            Authorization: Bearer <access_token>
            Content-Type: application/json
        路径参数：
            conversation_id: uuid - 对话ID
        请求体：{
            "query": "string"  // 用户查询内容
        }
        响应体：Server-Sent Events流，媒体类型为text/event-stream
            每个事件格式：data: {"type": "event_type", "data": {...}}
            
            事件类型包括：
            - content
            - tool_call_request_parsed: 工具调用请求
            - tool_result: 工具执行结果
            - error: 错误信息
    """
    logger.info(conversation_id)
    conversation = crud.conversation_manager.get(db, id=conversation_id)
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到对话")

    review_session = crud.review_session_manager.get(db, id=conversation.review_session_id)
    if not review_session or (review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有权限访问此对话")

    if not mcp_service or not mcp_service._initialized:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="MCP服务不可用")

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            async for event_data in mcp_service.stream_response(
                db=db, user_query=user_query.query, conversation_id=conversation_id
            ):
                yield f"data: {json.dumps(event_data)}\n\n"
        except Exception as e:
            logger.error(f"对话 {conversation_id} 的 SSE 流式传输期间出错: {e}", exc_info=True)
            error_event = {"type": "error", "data": {"message": f"Streaming failed: {str(e)}"}}
            yield f"data: {json.dumps(error_event)}\n\n"
        finally:
            logger.info(f"对话 {conversation_id} 流结束")

    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",  # 禁用Nginx缓冲
    }

    return StreamingResponse(event_generator(), media_type="text/event-stream", headers=headers)

# SSE终止主要由客户端关闭连接来处理。
# 客户端可以通过调用EventSource.close()来停止监听SSE流。
