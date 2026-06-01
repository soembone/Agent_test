from typing import  List
from sqlalchemy.orm import Session

from app.db.base_class import CRUDBase
from app.db.models.conversation import Conversation, ChatMessage, MessageSenderType 
from app.db.models.review_session import ReviewSession 
from app.schemas.sch_conversation import ConversationCreate, ConversationUpdate
from app.ai_components.customPrompts import CustomPrompt
from app.core.config import get_logger, settings

logger = get_logger(__name__)

class CRUDConversation(CRUDBase[Conversation, ConversationCreate, ConversationUpdate]):
    def get_multi_by_review_session_id(self, db: Session, *, review_session_id: int) -> List[Conversation]:
        """
        获取审查会话下所有对话
        """
        return db.query(Conversation).filter(Conversation.review_session_id == review_session_id).all()

    def create(self, db: Session, *, obj_in: ConversationCreate, tools_desc: str) -> Conversation:
        """
        创建新的对话，需要额外传入工具描述。
        根据关联 ReviewSession 信息，自动创建系统提示词。
        """
        # 1. 查询关联 ReviewSession TODO:提示词模板设置优化
        review_session = db.query(ReviewSession).filter(ReviewSession.id == obj_in.review_session_id).one()
        
        topic = review_session.review_topic
        rules_description = review_session.regulations_summary_for_prompt
        schema_info = review_session.datasets_schema_for_prompt
        supplementary_info = review_session.supplementary_infos
        try:
            if settings.ENABLE_OPENAI_TOOLCALLS:
                # 使用 OpenAI 工具调用的系统提示词模板，无需传入 tools_desc
                system_prompt_template = CustomPrompt.AUDIT_MASTER_OPENAI_TOOLCALL.value
                formatted_system_prompt = system_prompt_template.format(
                    topic=topic,
                    schema_info=schema_info,
                    rules_description=rules_description, 
                    supplementory_info=supplementary_info,           
                )
            else:
                # 使用自定义的系统提示词模板，需要传入 tools_desc
                system_prompt_template = CustomPrompt.AUDIT_MASTER_CUSTOM_TOOLCALL.value
                formatted_system_prompt = system_prompt_template.format(
                    topic=topic,
                    schema_info=schema_info,
                    rules_description=rules_description, 
                    supplementory_info=supplementary_info,
                    tools_description=tools_desc
                )
        except KeyError as e:
            logger.error(f"缺少系统提示词模板中的占位符: {e}，使用默认提示词")
            formatted_system_prompt = CustomPrompt.DEFAULT.value

        # 2. 创建 Conversation 实例
        # conversation_id 会由 default=uuid.uuid4 自动生成
        db_conversation = Conversation(
            title=obj_in.title,
            review_session_id=obj_in.review_session_id,
            additional_data=obj_in.additional_data
        )
        
        # 3. 注入系统提示词
        # chat_message_id 会由 default=uuid.uuid4 自动生成
        # conversation_id 将通过 SQLAlchemy 的 relationship 自动填充
        system_message = ChatMessage(
            conversation=db_conversation, 
            sequence_number=1,# 系统提示词的序列号为 1
            sender_type=MessageSenderType.SYSTEM,
            content=formatted_system_prompt
        )
        
        # 4. 将新创建的对象添加到数据库会话中
        db.add(db_conversation)
        db.add(system_message) 

        # 5. 保存到数据库
        try:
            db.commit()
        except Exception as e:
            db.rollback() 
            logger.error(f"提交会话和初始系统消息时出错: {e}")
            raise e 

        # 6. 刷新实例
        db.refresh(db_conversation)
        db.refresh(system_message) 

        return db_conversation

conversation_manager = CRUDConversation(Conversation)