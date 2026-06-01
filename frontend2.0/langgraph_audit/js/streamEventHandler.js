/**
 * 流事件处理器模块
 * 负责处理SSE流事件并更新UI
 */

import { StreamEventType, workflowApiClient } from './workflowApiClient.js';
import { messageRenderer } from './messageRenderer.js';
import { workflowStateManager } from './workflowStateManager.js';

/**
 * 流事件处理器类
 */
class StreamEventHandler {
    constructor() {
        this.currentAIMessageDiv = null;
        this.isAIStreaming = false;
    }

    /**
     * 处理流事件
     * @param {Object} event - SSE事件对象
     */
    handleStreamEvent(event) {
        const { type: event_type, data, timestamp } = event;
        
        console.log('收到流事件:', event_type, data);
        
        switch (event_type) {
            case StreamEventType.STEP_START:
                this.handleStepStart(data);
                break;
                
            case StreamEventType.STEP_PROGRESS:
                // this.handleStepProgress(data);
                break;
                
            case StreamEventType.STEP_COMPLETE:
                this.handleStepComplete(data);
                break;
                
            case StreamEventType.AI_THINKING:
                this.handleAIThinking(data);
                break;
                
            case StreamEventType.AI_CONTENT:
                this.handleAIContent(data);
                break;
                
            case StreamEventType.TOOL_CALL_START:
                this.handleToolCallStart(data);
                break;
                
            case StreamEventType.TOOL_CALL_RESULT:
                this.handleToolCallResult(data);
                break;
                
            case StreamEventType.ERROR:
                this.handleError(data);
                break;
                
            case StreamEventType.WORKFLOW_COMPLETE:
                this.handleWorkflowComplete(data);
                break;
                
            default:
                console.warn('未知流事件类型:', event_type, data);
                messageRenderer.addSystemMessage(`收到未知事件: ${event_type}`, 'warning');
        }
    }

    /**
     * 处理步骤开始事件
     */
    handleStepStart(data) {
        // 解析后端发送的 step_name 格式: "步骤1: 标题" 或 "工作流启动"
        const stepName = data.step_name || data.title || '未知步骤';
        let stepNumber = null;
        let stepTitle = stepName;
        
        // 尝试从 step_name 中提取步骤号和标题
        const stepMatch = stepName.match(/^步骤(\d+):\s*(.+)$/);
        if (stepMatch) {
            stepNumber = parseInt(stepMatch[1]);
            stepTitle = stepMatch[2];
        }
        
        const stepData = {
            step_number: stepNumber,
            title: stepTitle,
            description: data.description || '',
            status: 'running'
        };
        
        messageRenderer.addStepMessage(stepData);
        workflowStateManager.setWorkflowRunning(true);
        
        // 在步骤开始时自动刷新状态
        // 在步骤完成时自动刷新状态，获取最新的步骤状态和进度
        setTimeout(() => {
            this.refreshWorkflowState();
        }, 500);
    }

    /**
     * 处理步骤进度事件
     */
    handleStepProgress(data) {
        
        // 如果有进度百分比，更新进度条
        if (data.progress_percentage !== undefined) {
            const currentState = workflowStateManager.getCurrentState();
            if (currentState) {
                currentState.progress_percentage = data.progress_percentage;
                workflowStateManager.updateWorkflowState(currentState);
            }
        }
        
        // 检查是否是重要的进度节点，如果是则刷新完整状态
        if (data.step_name && data.step_name.includes('计划生成') || 
            data.message && data.message.includes('审查计划')) {
            setTimeout(() => {
                this.refreshWorkflowState();
            }, 800);
        }
    }

    /**
     * 处理步骤完成事件
     */
    handleStepComplete(data) {
        // 解析步骤名称
        const stepName = data.step_name || '未知步骤';
        let completionMessage;
        
        // 尝试从 step_name 中提取步骤号
        const stepMatch = stepName.match(/^步骤(\d+):/);
        if (stepMatch) {
            const stepNumber = stepMatch[1];
            completionMessage = `步骤 ${stepNumber} 已完成`;
        } else {
            completionMessage = `${stepName} 已完成`;
        }
        
        messageRenderer.addSystemMessage(completionMessage, 'success');
        
        // 如果有总结信息，显示
        if (data.summary) {
            messageRenderer.addSystemMessage(`${data.summary}`, 'info');
        }
        
        // 在步骤完成时自动刷新状态，获取最新的步骤状态和进度
        setTimeout(() => {
            this.refreshWorkflowState();
        }, 500);
    }

    /**
     * 处理AI思考事件
     */
    handleAIThinking(data) {
        const thinkingContent = data.content || data.message || 'AI正在思考...';
        messageRenderer.addAIThinkingMessage(thinkingContent);
    }

    /**
     * 处理AI内容事件
     */
    handleAIContent(data) {
        console.log('处理AI内容事件:', data);
        
        // 检查是否是开始、内容或结束类型
        if (data.type === 'start') {
            // 开始新的AI内容流
            this.currentAIMessageDiv = messageRenderer.startAIContentStream();
            this.isAIStreaming = true;
            console.log('开始AI内容流式输出');
        } else if (data.type === 'content') {
            // 追加内容块
            console.log('收到AI内容chunk:', data.content);
            // 如果还没有开始流式输出，先开始
            if (!this.isAIStreaming) {
                this.currentAIMessageDiv = messageRenderer.startAIContentStream();
                this.isAIStreaming = true;
                console.log('自动开始AI内容流式输出');
            }
            messageRenderer.appendAIContent(data.content || '');
        } else if (data.type === 'end') {
            // 结束流式输出
            if (this.isAIStreaming) {
                messageRenderer.finishAIContentStream();
                this.isAIStreaming = false;
                this.currentAIMessageDiv = null;
                console.log('结束AI内容流式输出');
                
                // AI内容结束时自动刷新状态，可能有新的计划生成
                setTimeout(() => {
                    this.refreshWorkflowState();
                }, 800);
            }
        } else {
            // 处理后端发送的流式内容（没有明确type标识的情况）
            const content = data.content || data.message || '';
            if (content) {
                // 如果还没有开始流式输出，先开始
                if (!this.isAIStreaming) {
                    this.currentAIMessageDiv = messageRenderer.startAIContentStream();
                    this.isAIStreaming = true;
                    console.log('自动开始AI内容流式输出，内容长度:', content.length);
                }
                // 直接追加内容
                messageRenderer.appendAIContent(content);
                console.log('追加AI内容chunk，长度:', content.length);
            }
        }
    }

    /**
     * 处理工具调用开始事件
     */
    handleToolCallStart(data) {
        console.log('处理工具调用开始事件:', data);
        const toolCall = {
            function: {
                name: data.tool_name,
                arguments: data.arguments,
                thoughts: data.thoughts
            }
        };
        
        messageRenderer.addToolCallMessage(toolCall);
    }

    /**
     * 处理工具调用结果事件
     */
    handleToolCallResult(data) {
        const result = {
            success: data.success !== false, // 默认为成功，除非明确指定失败
            result: data.result || data.content,
            error: data.error
        };
        
        messageRenderer.addToolResultMessage(result);
        
        // 工具调用完成后可能会改变工作流状态，延迟刷新
        setTimeout(() => {
            this.refreshWorkflowState();
        }, 300);
    }

    /**
     * 处理错误事件
     */
    handleError(data) {
        const errorMessage = data.message || data.error || '发生未知错误';
        messageRenderer.addErrorMessage(errorMessage);
        
        // 停止AI流式输出
        if (this.isAIStreaming) {
            messageRenderer.finishAIContentStream();
            this.isAIStreaming = false;
            this.currentAIMessageDiv = null;
        }
        
        workflowStateManager.setWorkflowRunning(false);
    }

    /**
     * 处理工作流完成事件
     */
    handleWorkflowComplete(data) {
        // 首先确保AI流式输出完成
        if (this.isAIStreaming) {
            messageRenderer.finishAIContentStream();
            this.isAIStreaming = false;
            this.currentAIMessageDiv = null;
        }
        
        messageRenderer.addSystemMessage('🎉 工作流执行完成！', 'success');
        
        workflowStateManager.setWorkflowRunning(false);
        
        // 延迟刷新状态以获取最终结果
        setTimeout(() => {
            this.refreshWorkflowState();
        }, 1000);
    }

    /**
     * 处理流连接错误
     */
    handleStreamError(error) {
        console.error('流式响应错误:', error);
        messageRenderer.addErrorMessage(`连接错误: ${error.message}`);
        
        // 停止AI流式输出
        if (this.isAIStreaming) {
            messageRenderer.finishAIContentStream();
            this.isAIStreaming = false;
            this.currentAIMessageDiv = null;
        }
        
        workflowStateManager.setWorkflowRunning(false);
    }

    /**
     * 处理流连接结束
     */
    handleStreamEnd() {
        console.log('流式连接已结束');
        messageRenderer.addSystemMessage('🔌 流式连接已结束', 'info');
        
        // 停止AI流式输出
        if (this.isAIStreaming) {
            messageRenderer.finishAIContentStream();
            this.isAIStreaming = false;
            this.currentAIMessageDiv = null;
        }
        
        workflowStateManager.setWorkflowRunning(false);
        
        // 最终刷新状态
        setTimeout(() => {
            this.refreshWorkflowState();
        }, 1000);
    }

    /**
     * 刷新工作流状态
     */
    async refreshWorkflowState() {
        try {
            console.log('正在自动刷新工作流状态...');
            const workflowState = await workflowApiClient.getWorkflowState(
                workflowStateManager.getReviewSessionId()
            );
            workflowStateManager.updateWorkflowState(workflowState);
            console.log('工作流状态已自动更新');
        } catch (error) {
            console.error('自动刷新工作流状态失败:', error);
        }
    }

    /**
     * 重置处理器状态
     */
    reset() {
        this.currentAIMessageDiv = null;
        this.isAIStreaming = false;
    }
}

// 创建全局流事件处理器实例
const streamEventHandler = new StreamEventHandler();

export { streamEventHandler };
