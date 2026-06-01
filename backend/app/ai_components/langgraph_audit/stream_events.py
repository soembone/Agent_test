"""
流式事件定义 - 统一的流式事件类型和数据结构
"""
import time
from typing import Dict, Any, Optional
from enum import Enum
from dataclasses import dataclass


class StreamEventType(Enum):
    """流式事件类型枚举"""
    STEP_START = "step_start"
    STEP_PROGRESS = "step_progress"
    STEP_COMPLETE = "step_complete"
    AI_THINKING = "ai_thinking"
    AI_CONTENT = "ai_content"
    TOOL_CALL_START = "tool_call_start"
    TOOL_CALL_RESULT = "tool_call_result"
    ERROR = "error"
    WORKFLOW_COMPLETE = "workflow_complete"


@dataclass
class StreamEvent:
    """流式事件数据结构"""
    event_type: StreamEventType
    data: Dict[str, Any]
    timestamp: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.event_type.value,
            "data": self.data,
            "timestamp": self.timestamp
        }

def buffered_stream_callback(event: StreamEvent):
    """流式事件回调函数"""
    timestamp = f"[{time.strftime('%H:%M:%S', time.localtime(event.timestamp))}]"
    
    # 使用函数属性来保持状态
    if not hasattr(buffered_stream_callback, 'content_buffer'):
        buffered_stream_callback.content_buffer = ""
        buffered_stream_callback.last_output_time = time.time()
        buffered_stream_callback.ai_output_started = False
        buffered_stream_callback.thinking_buffer = ""
        buffered_stream_callback.thinking_started = False
    
    if event.event_type == StreamEventType.STEP_START:
        # 在步骤开始时，输出任何剩余的缓冲内容
        if buffered_stream_callback.content_buffer.strip():
            print()  # 结束上一段AI输出
            buffered_stream_callback.content_buffer = ""
            buffered_stream_callback.ai_output_started = False
        
        if buffered_stream_callback.thinking_buffer.strip():
            print()  # 结束上一段AI思考
            buffered_stream_callback.thinking_buffer = ""
            buffered_stream_callback.thinking_started = False
            
        print(f"\n{timestamp} 🚀 {event.data.get('step_name', 'Unknown Step')}")
        if 'description' in event.data:
            print(f"    📝 {event.data['description']}")
            
    elif event.event_type == StreamEventType.STEP_PROGRESS:
        print(f"{timestamp} ⏳ {event.data.get('message', '')}")
        
    elif event.event_type == StreamEventType.STEP_COMPLETE:
        if buffered_stream_callback.content_buffer.strip():
            print()  
            buffered_stream_callback.content_buffer = ""
            buffered_stream_callback.ai_output_started = False
        
        if buffered_stream_callback.thinking_buffer.strip():
            print()  
            buffered_stream_callback.thinking_buffer = ""
            buffered_stream_callback.thinking_started = False
            
        print(f"{timestamp} ✅ {event.data.get('step_name', 'Unknown Step')} 完成")
        if 'summary' in event.data:
            print(f"    📋 {event.data['summary']}")
            
    elif event.event_type == StreamEventType.AI_THINKING:
        content = event.data.get('content', '')
        if content:
            if not buffered_stream_callback.thinking_started:
                print(f"{timestamp} 🧠 AI思考: ", end='', flush=True)
                buffered_stream_callback.thinking_started = True
                buffered_stream_callback.last_output_time = time.time()
            
            buffered_stream_callback.thinking_buffer += content
            current_time = time.time()
            
            # 流式输出思考内容
            if (len(buffered_stream_callback.thinking_buffer) >= 10 or 
                current_time - buffered_stream_callback.last_output_time >= 0.1):
                
                if buffered_stream_callback.thinking_buffer.strip():
                    print(buffered_stream_callback.thinking_buffer, end='', flush=True)
                    buffered_stream_callback.thinking_buffer = ""
                    buffered_stream_callback.last_output_time = current_time
        
    elif event.event_type == StreamEventType.AI_CONTENT:
        content = event.data.get('content', '')
        if content:
            if not buffered_stream_callback.ai_output_started:
                print(f"{timestamp} 💭 AI输出: ", end='', flush=True)
                buffered_stream_callback.ai_output_started = True
                buffered_stream_callback.last_output_time = time.time()
            
            buffered_stream_callback.content_buffer += content
            current_time = time.time()
            
            # 流式输出内容
            if (len(buffered_stream_callback.content_buffer) >= 10 or 
                current_time - buffered_stream_callback.last_output_time >= 0.1):
                
                if buffered_stream_callback.content_buffer.strip():
                    print(buffered_stream_callback.content_buffer, end='', flush=True)
                    buffered_stream_callback.content_buffer = ""
                    buffered_stream_callback.last_output_time = current_time
        
    elif event.event_type == StreamEventType.TOOL_CALL_START:
        # 在工具调用开始时，输出任何剩余的缓冲内容并换行
        if buffered_stream_callback.content_buffer.strip():
            print(buffered_stream_callback.content_buffer, end='', flush=True)
            buffered_stream_callback.content_buffer = ""
        if buffered_stream_callback.ai_output_started:
            print()  # 换行结束AI输出
            buffered_stream_callback.ai_output_started = False
        
        if buffered_stream_callback.thinking_buffer.strip():
            print(buffered_stream_callback.thinking_buffer, end='', flush=True)
            buffered_stream_callback.thinking_buffer = ""
        if buffered_stream_callback.thinking_started:
            print()  # 换行结束AI思考
            buffered_stream_callback.thinking_started = False
            
        print(f"{timestamp} 🔧 调用工具: {event.data.get('tool_name', 'Unknown')}")
        if 'thoughts' in event.data and event.data['thoughts']:
            print(f"    💭 意图: {event.data['thoughts']}")
        if 'arguments' in event.data:
            print(f"    📋 参数: {str(event.data['arguments'])}")
        
    elif event.event_type == StreamEventType.TOOL_CALL_RESULT:
        status = event.data.get('status', 'unknown')
        result_preview = str(event.data.get('result', ''))
        print(f"{timestamp} 📊 工具结果: [{status}] {result_preview}")
        
    elif event.event_type == StreamEventType.ERROR:
        if buffered_stream_callback.content_buffer.strip():
            print(buffered_stream_callback.content_buffer, end='', flush=True)
            buffered_stream_callback.content_buffer = ""
        if buffered_stream_callback.ai_output_started:
            print()  
            buffered_stream_callback.ai_output_started = False
        
        if buffered_stream_callback.thinking_buffer.strip():
            print(buffered_stream_callback.thinking_buffer, end='', flush=True)
            buffered_stream_callback.thinking_buffer = ""
        if buffered_stream_callback.thinking_started:
            print()  
            buffered_stream_callback.thinking_started = False
            
        print(f"{timestamp} ❌ 错误: {event.data.get('error', 'Unknown error')}")
        
    elif event.event_type == StreamEventType.WORKFLOW_COMPLETE:
        if buffered_stream_callback.content_buffer.strip():
            print(buffered_stream_callback.content_buffer, end='', flush=True)
            buffered_stream_callback.content_buffer = ""
        if buffered_stream_callback.ai_output_started:
            print()  
            buffered_stream_callback.ai_output_started = False
        
        if buffered_stream_callback.thinking_buffer.strip():
            print(buffered_stream_callback.thinking_buffer, end='', flush=True)
            buffered_stream_callback.thinking_buffer = ""
        if buffered_stream_callback.thinking_started:
            print()  
            buffered_stream_callback.thinking_started = False
            
        print(f"\n{timestamp} 🎉 工作流完成!")
        if 'summary' in event.data:
            print(f"    📋 总结: {event.data['summary']}")