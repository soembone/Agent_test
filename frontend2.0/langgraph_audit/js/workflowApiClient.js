/**
 * 工作流API
 */

import ApiClient from '../../assets/js/api.js';

/**
 * 流事件类型枚举
 */
const StreamEventType = {
    STEP_START: 'step_start',
    STEP_PROGRESS: 'step_progress', 
    STEP_COMPLETE: 'step_complete',
    AI_THINKING: 'ai_thinking',
    AI_CONTENT: 'ai_content',
    TOOL_CALL_START: 'tool_call_start',
    TOOL_CALL_RESULT: 'tool_call_result',
    ERROR: 'error',
    WORKFLOW_COMPLETE: 'workflow_complete'
};

/**
 * 工作流API客户端类
 */
class WorkflowApiClient {
    /**
     * 获取工作流状态
     * @param {number} reviewSessionId - 审查会话ID
     * @returns {Promise<Object>} 工作流状态
     */
    async getWorkflowState(reviewSessionId) {
        try {
            return await ApiClient.getWorkflowState(reviewSessionId);
        } catch (error) {
            console.error('获取工作流状态错误:', error);
            throw error;
        }
    }

    /**
     * 启动审查工作流
     * @param {number} reviewSessionId - 审查会话ID
     * @param {Object} options - 启动选项
     * @param {Function} onMessage - 消息处理回调
     * @param {Function} onError - 错误处理回调
     * @param {Function} onEnd - 结束处理回调
     * @returns {Object} 流控制器
     */
    startAuditWorkflow(reviewSessionId, options = {}, onMessage, onError, onEnd) {
        return ApiClient.startAuditWorkflow(
            reviewSessionId,
            options,
            onMessage,
            onError,
            onEnd
        );
    }

    /**
     * 从检查点恢复工作流
     * @param {number} reviewSessionId - 审查会话ID
     * @param {string} checkpointId - 检查点ID
     * @param {Function} onMessage - 消息处理回调
     * @param {Function} onError - 错误处理回调
     * @param {Function} onEnd - 结束处理回调
     * @returns {Object} 流控制器
     */
    resumeFromCheckpoint(reviewSessionId, checkpointId, onMessage, onError, onEnd) {
        return ApiClient.startAuditWorkflow(
            reviewSessionId,
            { 
                resumeFromCheckpoint: true, 
                checkpointId: checkpointId 
            },
            onMessage,
            onError,
            onEnd
        );
    }

    /**
     * 控制工作流（目前仅有重置历史功能）
     * @param {number} reviewSessionId - 审查会话ID
     * @param {string} action - 操作类型 (reset)
     * @returns {Promise<Object>} 操作结果
     */
    async controlWorkflow(reviewSessionId, action) {
        try {
            return await ApiClient.controlWorkflow(reviewSessionId, action);
        } catch (error) {
            console.error('工作流控制错误:', error);
            throw error;
        }
    }

    /**
     * 获取工作流历史
     * @param {number} reviewSessionId - 审查会话ID
     * @param {number} limit - 限制条数
     * @returns {Promise<Object>} 工作流历史数据
     */
    async getWorkflowHistory(reviewSessionId, limit = 10) {
        try {
            return await ApiClient.getWorkflowHistory(reviewSessionId, limit);
        } catch (error) {
            console.error('获取工作流历史错误:', error);
            throw error;
        }
    }
}

// 创建实例
const workflowApiClient = new WorkflowApiClient();

export {
    workflowApiClient,
    StreamEventType
};
