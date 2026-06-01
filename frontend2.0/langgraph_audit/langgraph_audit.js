/**
 * LangGraph智慧审查工作流主脚本
 */

import { DOM } from './js/domElements.js';
import { messageRenderer } from './js/messageRenderer.js';
import { workflowStateManager } from './js/workflowStateManager.js';
import { streamEventHandler } from './js/streamEventHandler.js';
import { workflowApiClient } from './js/workflowApiClient.js';

// 全局变量
let currentStreamController = null;

// 页面加载时初始化
document.addEventListener('DOMContentLoaded', function() {
    try {
        // 显示欢迎信息
        messageRenderer.addSystemMessage('欢迎使用AI智能审查自动模式，请点击“开始智能审查”', 'info');
        
        // 初始加载状态
        refreshState();
        
        // 绑定事件监听器
        bindEventListeners();
        
    } catch (error) {
        console.error('页面初始化失败:', error);
        messageRenderer.addErrorMessage(`页面初始化失败: ${error.message}`);
    }
});

/**
 * 绑定事件监听器
 */
function bindEventListeners() {
    // 开始审查按钮
    DOM.startBtn.addEventListener('click', startFullAudit);
    
    // 刷新状态按钮
    DOM.refreshBtn.addEventListener('click', refreshState);
    
    // 检查点历史按钮
    DOM.checkpointBtn.addEventListener('click', () => {
        workflowStateManager.showCheckpointDialog();
    });
    
    // 停止/重置按钮
    DOM.stopBtn.addEventListener('click', stopWorkflow);
    
    // 计划概览展开/收起功能
    DOM.planOverview.addEventListener('click', function() {
        this.classList.toggle('collapsed');
    });
    
    // 页面卸载时清理资源
    window.addEventListener('beforeunload', function() {
        if (currentStreamController) {
            currentStreamController.stop();
        }
    });
}

/**
 * 刷新工作流状态
 */
async function refreshState() {
    try {
        const workflowState = await workflowApiClient.getWorkflowState(
            workflowStateManager.getReviewSessionId()
        );
        
        workflowStateManager.updateWorkflowState(workflowState);
        
        // 根据状态提供不同的反馈消息
        // if (workflowState && workflowState.audit_plan) {
        //     messageRenderer.addSystemMessage('工作流状态已更新，审查计划已加载', 'success');
        // } else if (workflowState && workflowState.current_step > 1) {
        //     messageRenderer.addSystemMessage('工作流状态已更新，检测到历史进度', 'info');
        // } else {
        //     messageRenderer.addSystemMessage('工作流状态已更新，等待启动审查', 'info');
        // }
        
    } catch (error) {
        messageRenderer.addErrorMessage(`刷新状态失败: ${error.message}`);
        console.error('刷新状态错误:', error);
        
        // 在错误时也要确保UI状态正确
        workflowStateManager.updateWorkflowState(null);
    }
}

/**
 * 开始完整审查工作流
 */
async function startFullAudit() {
    // 如果正在运行，则不允许重复启动
    if (workflowStateManager.isWorkflowRunning) {
        messageRenderer.addSystemMessage('工作流正在运行中，请勿重复启动', 'warning');
        return;
    }

    const currentState = workflowStateManager.getCurrentState();
    if (currentState?.is_completed) {
        messageRenderer.addSystemMessage('工作流已完成，请先重置后再启动', 'info');
        return;
    }

    try {
        workflowStateManager.setWorkflowRunning(true);
        
        // 检查是否有现有状态，决定是否从检查点恢复
        const shouldResume = currentState && currentState.current_step > 1;
        
        if (shouldResume) {
            messageRenderer.addSystemMessage('检测到工作流进度，从检查点恢复...', 'info');
        } else {
            messageRenderer.addSystemMessage('正在启动工作流...', 'info');
        }
        
        // 使用API客户端启动工作流
        currentStreamController = workflowApiClient.startAuditWorkflow(
            workflowStateManager.getReviewSessionId(),
            { 
                resumeFromCheckpoint: shouldResume,
                checkpointId: null // 让后端自动选择最新检查点
            },
            (event) => streamEventHandler.handleStreamEvent(event),
            (error) => streamEventHandler.handleStreamError(error),
            () => streamEventHandler.handleStreamEnd()
        );
        
        messageRenderer.addSystemMessage('工作流启动成功，开始流式处理...', 'success');
        
    } catch (error) {
        messageRenderer.addErrorMessage(`启动工作流时出错: ${error.message}`);
        messageRenderer.addSystemMessage('请检查后端服务是否正常运行', 'warning');
        workflowStateManager.setWorkflowRunning(false);
    }
}

/**
 * 从检查点恢复工作流
 */
async function resumeFromCheckpoint(checkpointId) {
    try {
        workflowStateManager.setWorkflowRunning(true);
        messageRenderer.addSystemMessage(`从检查点恢复工作流: ${checkpointId}`, 'info');
        
        // 使用API客户端从检查点恢复
        currentStreamController = workflowApiClient.resumeFromCheckpoint(
            workflowStateManager.getReviewSessionId(),
            checkpointId,
            (event) => streamEventHandler.handleStreamEvent(event),
            (error) => streamEventHandler.handleStreamError(error),
            () => streamEventHandler.handleStreamEnd()
        );
        
        messageRenderer.addSystemMessage('从检查点恢复成功，开始流式处理...', 'success');
        
    } catch (error) {
        messageRenderer.addErrorMessage(`从检查点恢复失败: ${error.message}`);
        workflowStateManager.setWorkflowRunning(false);
    }
}

// 将函数设为全局可访问
window.resumeFromCheckpoint = resumeFromCheckpoint;

/**
 * 重置工作流
 */
async function stopWorkflow() {
    try {
        messageRenderer.addSystemMessage('正在重置工作流...', 'info');
        
        // 先停止当前的流式连接
        if (currentStreamController) {
            currentStreamController.stop();
            currentStreamController = null;
        }
        
        // 重置工作流
        await workflowApiClient.controlWorkflow(
            workflowStateManager.getReviewSessionId(), 
            'reset'
        );
        
        // 重置状态管理器
        workflowStateManager.resetWorkflowState();
        streamEventHandler.reset();
        
        messageRenderer.addSystemMessage('工作流已重置', 'success');
        
    } catch (error) {
        messageRenderer.addErrorMessage(`重置工作流失败: ${error.message}`);
        console.error('重置工作流错误:', error);
    }
}
