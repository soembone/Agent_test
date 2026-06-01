import uuid
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db.base_class import CRUDBase
from app.db.models.conversation import ChatMessage, MessageSenderType
from app.schemas.sch_conversation import ChatMessageCreate, ChatMessageUpdate

class CRUDChatMessage(CRUDBase[ChatMessage, ChatMessageCreate, ChatMessageUpdate]):
    
    def get(self, db: Session, id: uuid.UUID) -> Optional[ChatMessage]:
        return db.query(self.model).filter(self.model.id == id).first()
    
    def _get_next_sequence_number(self, db: Session, conversation_id: uuid.UUID) -> int:
        """
        获取下一个消息序列号。
        """
        max_sequence = db.query(func.max(ChatMessage.sequence_number)).filter(ChatMessage.conversation_id == conversation_id).scalar()
        return (max_sequence or 0) + 1

    def create(self, db: Session, *, obj_in: ChatMessageCreate) -> ChatMessage:
        """
        创建一条新的聊天消息，并自动处理序列号。
        """
        # 1. 获取下一个序列号
        sequence_num = self._get_next_sequence_number(db, obj_in.conversation_id)

        # 2. 准备要存入数据库的数据
        chat_message_data = obj_in.model_dump(exclude={'sender_type'}) # 排除 sender_type 以便手动设置
        chat_message_data["sender_type"] = obj_in.sender_type # 直接使用枚举成员
        chat_message_data["sequence_number"] = sequence_num
        
        # 3. 创建 ChatMessage 模型实例
        db_obj = self.model(**chat_message_data) 
        
        # 4. 存入数据库
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def get_history_by_conversation(
        self, db: Session, *, conversation_id: uuid.UUID, skip: int = 0, limit: int = 100, chronological: bool = True
    ) -> List[ChatMessage]:
        """
        根据会话 ID 获取聊天消息。
        """
        query = db.query(self.model).filter(ChatMessage.conversation_id == conversation_id)
        if chronological:
            query = query.order_by(ChatMessage.sequence_number.asc())
        else:
            query = query.order_by(ChatMessage.sequence_number.desc())
        return query.offset(skip).limit(limit).all()
    

chat_message_manager = CRUDChatMessage(ChatMessage)