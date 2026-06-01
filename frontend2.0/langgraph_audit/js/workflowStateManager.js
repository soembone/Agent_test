/**
 * 工作流状态管理模块
 * 负责管理工作流的状态、进度和步骤信息
 */

import { DOM } from './domElements.js';
import { messageRenderer } from './messageRenderer.js';
import { workflowApiClient } from './workflowApiClient.js';

/**
 * 工作流状态管理器
 */
class WorkflowStateManager {
    constructor() {
        this.currentWorkflowState = null;
        this.selectedStepIndex = null;
        this.isWorkflowRunning = false;
        this.reviewSessionId = 99; // 固定使用会话ID 99
    }

    /**
     * 更新工作流状态
     * @param {Object} workflowState - 工作流状态数据
     */
    updateWorkflowState(workflowState) {
        this.currentWorkflowState = workflowState;
        this.updatePlanDisplay();
        this.updateStepsList(workflowState?.audit_plan?.steps || []);
        this.updateStatusIndicator();
    }

    /**
     * 更新计划显示
     */
    updatePlanDisplay() {
        if (!this.currentWorkflowState) {
            // 完全没有状态时的显示
            DOM.planTitle.textContent = '智能审查工作流';
            const contentDiv = DOM.planOverview.querySelector('.plan-overview-content');
            if (contentDiv) {
                contentDiv.textContent = '请先启动工作流以生成审查计划...';
            }
            // 确保初始状态为收起
            DOM.planOverview.classList.add('collapsed');
            DOM.progressFill.style.width = '0%';
            DOM.progressText.textContent = '0% 完成';
            return;
        }

        // 更新标题，突出显示主题
        const topic = this.currentWorkflowState.topic || '未指定主题';
        DOM.planTitle.textContent = `${topic}审查计划`;
        
        // 根据审查计划的存在情况显示不同内容
        const contentDiv = DOM.planOverview.querySelector('.plan-overview-content');
        if (contentDiv) {
            if (this.currentWorkflowState.audit_plan) {
                // 有审查计划时
                contentDiv.textContent = 
                    this.currentWorkflowState.audit_plan.overview || '审查计划已生成，请查看下方步骤详情';
            } else {
                // 没有审查计划时的空状态显示
                if (this.currentWorkflowState.current_step === 1 && this.currentWorkflowState.completed_steps.length === 0) {
                    contentDiv.textContent = '尚未生成审查计划，请点击"开始智能审查"来启动工作流';
                } else {
                    contentDiv.textContent = '正在生成审查计划，请稍候...';
                }
            }
        }

        // 更新进度
        const progress = this.currentWorkflowState.progress_percentage || 0;
        DOM.progressFill.style.width = progress + '%';
        DOM.progressText.textContent = `${Math.round(progress)}% 完成`;
    }

    /**
     * 更新步骤列表
     * @param {Array} steps - 步骤数组
     */
    updateStepsList(steps) {
        DOM.stepsList.innerHTML = '';

        // 如果没有步骤，显示空状态
        if (!steps || steps.length === 0) {
            const emptyStateElement = document.createElement('div');
            emptyStateElement.className = 'empty-state';
            emptyStateElement.innerHTML = `
                <div class="empty-state-content">
                    <div class="empty-state-icon">📝</div>
                    <div class="empty-state-title">暂无审查步骤</div>
                    <div class="empty-state-description">
                        ${this.getEmptyStepsMessage()}
                    </div>
                </div>
            `;
            DOM.stepsList.appendChild(emptyStateElement);
            return;
        }

        // 渲染步骤列表
        steps.forEach((step, index) => {
            const stepElement = document.createElement('div');
            const stepStatus = step.completed ? 'completed' : 'pending';
            stepElement.className = `step-item ${stepStatus}`;
            if (index === this.selectedStepIndex) {
                stepElement.classList.add('active');
            }
            
            stepElement.onclick = () => this.selectStep(index);
            
            stepElement.innerHTML = `
                <div class="step-header">
                    <div class="step-number">${step.step_number}</div>
                    <div class="step-title">${step.title}</div>
                    <div class="step-status">${this.getStatusText(stepStatus)}</div>
                </div>
                <div class="step-description">${step.description}</div>
                <div class="step-queries">
                    ${this.formatAuditDirections(step.audit_directions)}
                </div>
            `;
            
            DOM.stepsList.appendChild(stepElement);
        });
    }

    /**
     * 获取空步骤状态的提示消息
     * @returns {string} 提示消息
     */
    getEmptyStepsMessage() {
        if (!this.currentWorkflowState) {
            return '请先启动工作流来生成审查步骤';
        }
        
        if (this.currentWorkflowState.current_step === 1 && this.currentWorkflowState.completed_steps.length === 0) {
            return '审查步骤将在工作流启动后自动生成';
        }
        
        return '正在生成审查步骤，请稍候...';
    }

    /**
     * 选择步骤
     * @param {number} index - 步骤索引
     */
    selectStep(index) {
        this.selectedStepIndex = index;
        
        // 更新视觉效果
        document.querySelectorAll('.step-item').forEach((item, i) => {
            if (i === index) {
                item.classList.add('active');
            } else {
                item.classList.remove('active');
            }
        });

        // 显示步骤执行结果
        this.showStepExecutionResult(index);
    }

    /**
     * 显示步骤执行结果
     * @param {number} index - 步骤索引
     */
    showStepExecutionResult(index) {
        if (!this.currentWorkflowState?.audit_plan?.steps) return;

        const step = this.currentWorkflowState.audit_plan.steps[index];
        const summaryText = this.currentWorkflowState.step_summaries?.[step.step_number] || '暂无执行结果';
        
        // 在消息面板中显示步骤详情
        messageRenderer.addSystemMessage(`查看步骤 ${step.step_number}: ${step.title}`, 'info');
        messageRenderer.addSystemMessage(summaryText, 'info');
    }

    /**
     * 更新状态指示器
     */
    updateStatusIndicator() {
        if (!this.currentWorkflowState) {
            // 完全没有状态时
            DOM.statusDot.className = 'status-dot';
            DOM.statusText.textContent = '未初始化';
            DOM.startBtn.className = 'btn btn-primary';
            DOM.startBtnText.textContent = '开始审查';
            DOM.startBtn.disabled = false;
            return;
        }

        if (this.currentWorkflowState.is_completed) {
            // 工作流已完成
            DOM.statusDot.className = 'status-dot completed';
            DOM.statusText.textContent = '审查完成';
            DOM.startBtn.className = 'btn btn-success';
            DOM.startBtnText.textContent = '✅ 审查已完成';
            DOM.startBtn.disabled = true;
        } else if (this.isWorkflowRunning) {
            // 工作流正在运行
            DOM.statusDot.className = 'status-dot running';
            DOM.statusText.textContent = '执行中';
            DOM.startBtn.className = 'btn btn-warning';
            DOM.startBtnText.textContent = '⏳ 工作流运行中';
            DOM.startBtn.disabled = true;
        } else if (this.currentWorkflowState.current_step > 1 || this.currentWorkflowState.completed_steps.length > 0) {
            // 有历史进度，可以恢复
            DOM.statusDot.className = 'status-dot warning';
            DOM.statusText.textContent = '可恢复';
            DOM.startBtn.className = 'btn btn-info';
            DOM.startBtnText.textContent = '🔄 继续审查';
            DOM.startBtn.disabled = false;
        } else {
            // 初始状态，准备开始
            DOM.statusDot.className = 'status-dot ready';
            DOM.statusText.textContent = '准备就绪';
            DOM.startBtn.className = 'btn btn-primary';
            DOM.startBtnText.textContent = '开始审查';
            DOM.startBtn.disabled = false;
        }
    }

    /**
     * 设置工作流运行状态
     * @param {boolean} isRunning - 是否正在运行
     */
    setWorkflowRunning(isRunning) {
        this.isWorkflowRunning = isRunning;
        this.updateStatusIndicator();
    }

    /**
     * 获取状态文本
     * @param {string} status - 状态代码
     * @returns {string} 状态文本
     */
    getStatusText(status) {
        const statusMap = {
            'pending': '待执行',
            'running': '执行中',
            'completed': '已完成',
            'error': '出错'
        };
        return statusMap[status] || '未知';
    }

    /**
     * 获取当前工作流状态
     * @returns {Object} 当前工作流状态
     */
    getCurrentState() {
        return this.currentWorkflowState;
    }

    /**
     * 获取审查会话ID
     * @returns {number} 审查会话ID
     */
    getReviewSessionId() {
        return this.reviewSessionId;
    }

    /**
     * 重置工作流状态
     */
    resetWorkflowState() {
        this.currentWorkflowState = null;
        this.selectedStepIndex = null;
        this.isWorkflowRunning = false;
        
        // 清空UI
        DOM.planTitle.textContent = '审查计划';
        const contentDiv = DOM.planOverview.querySelector('.plan-overview-content');
        if (contentDiv) {
            contentDiv.textContent = '等待加载审查计划...';
        }
        // 确保初始状态为收起
        DOM.planOverview.classList.add('collapsed');
        DOM.progressFill.style.width = '0%';
        DOM.progressText.textContent = '0% 完成';
        DOM.stepsList.innerHTML = '';
        
        this.updateStatusIndicator();
        messageRenderer.clearMessages();
    }

    /**
     * 获取工作流检查点历史
     * @returns {Promise<Array>} 检查点历史列表
     */
    async getWorkflowHistory() {
        try {
            const response = await workflowApiClient.getWorkflowHistory(this.reviewSessionId);
            return response.data?.checkpoints || [];
        } catch (error) {
            console.error('获取工作流历史失败:', error);
            messageRenderer.addErrorMessage(`获取工作流历史失败: ${error.message}`);
            return [];
        }
    }

    /**
     * 显示检查点选择对话框
     */
    async showCheckpointDialog() {
        try {
            const checkpoints = await this.getWorkflowHistory();
            
            if (checkpoints.length === 0) {
                messageRenderer.addSystemMessage('没有找到可用的检查点', 'warning');
                return;
            }

            // 创建检查点选择对话框
            const dialog = document.createElement('div');
            dialog.className = 'checkpoint-dialog';
            dialog.innerHTML = `
                <div class="checkpoint-dialog-content">
                    <h3>选择检查点恢复</h3>
                    <div class="checkpoint-list">
                        ${checkpoints.map((checkpoint, index) => `
                            <div class="checkpoint-item" data-checkpoint-id="${checkpoint.checkpoint_id}">
                                <div class="checkpoint-info">
                                    <div class="checkpoint-time">${new Date(checkpoint.created_at).toLocaleString()}</div>
                                    <div class="checkpoint-summary">${checkpoint.state_summary || '检查点 ' + (index + 1)}</div>
                                </div>
                                <button class="btn-restore" data-checkpoint-id="${checkpoint.checkpoint_id}">恢复</button>
                            </div>
                        `).join('')}
                    </div>
                    <div class="checkpoint-dialog-actions">
                        <button class="btn-cancel">取消</button>
                    </div>
                </div>
            `;

            // 添加样式
            const style = document.createElement('style');
            style.textContent = `
                .checkpoint-dialog {
                    position: fixed;
                    top: 0;
                    left: 0;
                    width: 100%;
                    height: 100%;
                    background: rgba(0, 0, 0, 0.5);
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    z-index: 1000;
                }
                .checkpoint-dialog-content {
                    background: white;
                    padding: 20px;
                    border-radius: 8px;
                    max-width: 600px;
                    max-height: 500px;
                    overflow-y: auto;
                }
                .checkpoint-list {
                    margin: 15px 0;
                }
                .checkpoint-item {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    padding: 10px;
                    border: 1px solid #ddd;
                    margin-bottom: 5px;
                    border-radius: 4px;
                }
                .checkpoint-info {
                    flex: 1;
                }
                .checkpoint-time {
                    font-size: 12px;
                    color: #666;
                }
                .checkpoint-summary {
                    font-weight: bold;
                }
                .btn-restore, .btn-cancel {
                    padding: 5px 15px;
                    border: none;
                    border-radius: 4px;
                    cursor: pointer;
                }
                .btn-restore {
                    background: #007bff;
                    color: white;
                }
                .btn-cancel {
                    background: #6c757d;
                    color: white;
                    margin-left: 10px;
                }
            `;

            document.head.appendChild(style);
            document.body.appendChild(dialog);

            // 绑定事件
            dialog.addEventListener('click', (e) => {
                if (e.target.classList.contains('btn-restore')) {
                    const checkpointId = e.target.dataset.checkpointId;
                    document.body.removeChild(dialog);
                    document.head.removeChild(style);
                    this.resumeFromSpecificCheckpoint(checkpointId);
                } else if (e.target.classList.contains('btn-cancel') || e.target === dialog) {
                    document.body.removeChild(dialog);
                    document.head.removeChild(style);
                }
            });

        } catch (error) {
            console.error('显示检查点对话框失败:', error);
            messageRenderer.addErrorMessage(`显示检查点对话框失败: ${error.message}`);
        }
    }

    /**
     * 从特定检查点恢复工作流
     * @param {string} checkpointId - 检查点ID
     */
    async resumeFromSpecificCheckpoint(checkpointId) {
        if (this.isWorkflowRunning) {
            messageRenderer.addSystemMessage('工作流正在运行中，请先停止', 'warning');
            return;
        }

        try {
            this.setWorkflowRunning(true);
            messageRenderer.addSystemMessage(`从检查点 ${checkpointId} 恢复工作流...`, 'info');
            
            // 触发从检查点恢复的事件
            if (window.resumeFromCheckpoint) {
                window.resumeFromCheckpoint(checkpointId);
            } else {
                throw new Error('恢复函数未找到');
            }
            
        } catch (error) {
            messageRenderer.addErrorMessage(`从检查点恢复失败: ${error.message}`);
            this.setWorkflowRunning(false);
        }
    }

    /**
     * 格式化检查要点显示
     * @param {Array} auditDirections - 检查要点数组
     * @returns {string} 格式化的检查要点HTML
     */
    formatAuditDirections(auditDirections) {
        if (!auditDirections || auditDirections.length === 0) {
            return '检查要点: 暂无';
        }

        if (auditDirections.length <= 3) {
            // 如果要点数量较少，直接显示所有要点
            const points = auditDirections.map(direction => `• ${direction}`).join('<br>');
            return `检查要点:<br><div class="audit-directions-list">${points}</div>`;
        } else {
            // 如果要点数量较多，显示前2个，并提示总数
            const firstTwo = auditDirections.slice(0, 2);
            const points = firstTwo.map(direction => `• ${direction}`).join('<br>');
            const remaining = auditDirections.length - 2;
            return `检查要点:<br><div class="audit-directions-list">${points}<br>• ... 等${remaining}项</div>`;
        }
    }
}

// 创建全局工作流状态管理器实例
const workflowStateManager = new WorkflowStateManager();

export { workflowStateManager };
