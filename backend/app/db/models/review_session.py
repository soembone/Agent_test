import enum
from sqlalchemy import JSON, Column, Integer, String, DateTime, ForeignKey, Enum as SQLAlchemyEnum, Text, text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.base_class import Base

class ReviewStatus(str, enum.Enum):
    IN_PROGRESS = "进行中"
    COMPLETED = "已完成"
    PENDING = "待处理" # 初始状态或等待AI处理
    ERROR = "错误"

class ReviewSession(Base):
    __tablename__ = "review_sessions"
    __table_args__ = {'comment': 'Stores information about review sessions'}

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    created_at = Column(DateTime, server_default=text("date_trunc('second', now())"))
    updated_at = Column(DateTime, onupdate=text("date_trunc('second', now())"))
    status = Column(SQLAlchemyEnum(ReviewStatus), default=ReviewStatus.PENDING)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    review_topic = Column(String, nullable=True) # 审查专项主题

    owner = relationship("User", back_populates="review_sessions")
    regulation_documents = relationship("RegulationDocument", back_populates="review_session", cascade="all, delete-orphan")
    dataset_files = relationship("DatasetFile", back_populates="review_session", cascade="all, delete-orphan")
    risk_items = relationship("RiskItem", back_populates="review_session", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="review_session", cascade="all, delete-orphan")

    # 存储提炼的规章制度
    regulations_summary_for_prompt = Column(Text, nullable=True)
    # 存储待审数据结构
    datasets_schema_for_prompt = Column(Text, nullable=True) 
    # 其他补充信息
    supplementary_infos = Column(Text, nullable=True)

    # 最终审查报告内容或路径
    final_report_content = Column(Text, nullable=True)
    final_report_path = Column(String, nullable=True)

    audit_plan = Column(JSON, nullable=True, comment="AI生成的审查计划JSON数据")
    setting_json = Column(JSON, nullable=True, comment="设置向导内容JSON数据") 

    """setting_json结构
    {
        "project_name": "化学药剂采购管理",
        "date_start": "2023-01-01",
        "date_end": "2024-12-31",
        "selected_files": [],
        "goods": [
            {
            "category": "12",
            "name": "石油专用化工产品"
            }
        ],
        "source": [
            "内部企业采购",
            "外部企业采购"
        ],
        "condition": [
            "重点关注化学药剂采购需求计划编制是否符合实际生产需要",
            "重点关注年际需求量变化较大的化学药剂种类"
        ]
    }
    """ 