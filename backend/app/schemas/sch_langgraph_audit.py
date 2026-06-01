"""
审查工作流状态相关的Pydantic模式定义
"""
from pydantic import BaseModel, Field
from typing import Dict, List, Any, Optional, Annotated
from datetime import datetime
from enum import Enum
from langgraph.graph.message import AnyMessage, add_messages


class AuditPlanStepSchema(BaseModel):
    """审查计划步骤模式"""
    step_number: int = Field(..., description="步骤编号")
    title: str = Field(..., description="步骤标题")
    description: str = Field(..., description="步骤描述")
    priority: str = Field(..., description="优先级: 高/中/低")
    expected_risks: List[str] = Field(default_factory=list, description="预期风险列表")
    audit_directions: List[str] = Field(default_factory=list, description="审查方向和角度")
    completed: bool = Field(default=False, description="步骤完成状态")


class AuditPlanSchema(BaseModel):
    """审查计划模式"""
    topic: str = Field(..., description="审查主题")
    overview: str = Field(..., description="计划概述")
    steps: List[AuditPlanStepSchema] = Field(..., description="审查步骤列表")
    key_focus_areas: List[str] = Field(default_factory=list, description="关键关注领域")


class AuditWorkflowState(BaseModel):
    """审查工作流状态定义"""
    
    # 基本信息
    topic: str = Field(default="", description="审查主题")
    regulations_summary: str = Field(default="", description="相关规章制度摘要")
    user_requirements: str = Field(default="", description="用户需求和关注点")
    schema_info: str = Field(default="", description="数据库表结构信息")
    additional_context: str = Field(default="", description="额外的上下文信息")
    
    # 审查计划
    audit_plan: Optional[AuditPlanSchema] = Field(default=None, description="审查计划")
    current_step: int = Field(default=1, description="当前步骤编号")
    completed_steps: List[int] = Field(default_factory=list, description="已完成的步骤编号")
    
    # 工作流程状态 - LangGraph消息处理
    messages: Annotated[List[AnyMessage], add_messages] = Field(
        default_factory=list, 
        description="消息历史"
    )
    step_summaries: Dict[int, str] = Field(default_factory=dict, description="各步骤执行情况概括")
    
    # 控制流程
    next_action: str = Field(default="audit_planner", description="下一个操作")
    is_completed: bool = Field(default=False, description="是否完成所有审查")
    
    # 工作流元数据
    progress_percentage: float = Field(default=0.0, description="进度百分比")
    workflow_metadata: Dict[str, Any] = Field(default_factory=dict, description="工作流元数据")
    
    class Config:
        arbitrary_types_allowed = True
    
    def model_dump(self, **kwargs) -> Dict[str, Any]:
        """序列化方法，确保与LangGraph检查点兼容"""
        data = super().model_dump(**kwargs)
        
        # 确保消息正确序列化
        if "messages" in data:
            data["messages"] = [
                msg.dict() if hasattr(msg, 'dict') else msg 
                for msg in data["messages"]
            ]
        
        return data
    
    @classmethod
    def model_validate(cls, data: Dict[str, Any]) -> "AuditWorkflowState":
        """反序列化方法，确保与LangGraph检查点兼容"""
        # 处理消息反序列化
        if "messages" in data:
            from langchain_core.messages import BaseMessage
            processed_messages = []
            for msg in data["messages"]:
                if isinstance(msg, BaseMessage):
                    processed_messages.append(msg)
                elif isinstance(msg, dict):
                    # 从字典重构消息对象
                    msg_type = msg.get("type", "ai")
                    if msg_type == "human":
                        from langchain_core.messages import HumanMessage
                        processed_messages.append(HumanMessage(content=msg.get("content", "")))
                    elif msg_type == "system":
                        from langchain_core.messages import SystemMessage
                        processed_messages.append(SystemMessage(content=msg.get("content", "")))
                    else:
                        from langchain_core.messages import AIMessage
                        processed_messages.append(AIMessage(content=msg.get("content", "")))
                else:
                    processed_messages.append(msg)
            data["messages"] = processed_messages
        
        return cls(**data)
    
    def add_step_summary(self, step_number: int, summary: str) -> None:
        """添加步骤摘要"""
        self.step_summaries[step_number] = summary
    
    def mark_step_completed(self, step_number: int) -> None:
        """标记步骤完成"""
        if step_number not in self.completed_steps:
            self.completed_steps.append(step_number)
    
    def get_progress_percentage(self) -> float:
        """获取进度百分比"""
        if not self.audit_plan or not self.audit_plan.steps:
            return 0.0
        
        total_steps = len(self.audit_plan.steps)
        completed_count = len(self.completed_steps)
        
        return (completed_count / total_steps) * 100 if total_steps > 0 else 0.0
    
    def is_step_completed(self, step_number: int) -> bool:
        """检查步骤是否完成"""
        return step_number in self.completed_steps
    
    def get_current_step_info(self) -> Optional[Dict[str, Any]]:
        """获取当前步骤信息"""
        if not self.audit_plan or not self.audit_plan.steps:
            return None
        
        steps = self.audit_plan.steps
        if self.current_step <= len(steps):
            return steps[self.current_step - 1].dict()
        
        return None


class WorkflowTriggerRequest(BaseModel):
    """工作流触发请求"""
    resume_from_checkpoint: bool = Field(default=False, description="是否从检查点恢复")
    checkpoint_id: Optional[str] = Field(default=None, description="检查点ID")


class CheckpointInfoSchema(BaseModel):
    """检查点信息模式"""
    checkpoint_id: str = Field(..., description="检查点ID")
    thread_id: str = Field(..., description="线程ID")
    created_at: datetime = Field(..., description="创建时间")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")
    state_summary: str = Field(default="", description="状态摘要")


class WorkflowHistorySchema(BaseModel):
    """工作流历史模式"""
    review_session_id: int = Field(..., description="审查会话ID")
    checkpoints: List[CheckpointInfoSchema] = Field(..., description="检查点列表")
    total_count: int = Field(..., description="总数量")


class WorkflowControlRequest(BaseModel):
    """工作流控制请求"""
    action: str = Field(..., description="操作类型: pause, resume, stop, restart")
    checkpoint_id: Optional[str] = Field(default=None, description="检查点ID")
