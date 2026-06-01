/**
 * 消息渲染模块
 * 用于渲染工作流执行过程中的各种消息类型
 */

import { DOM } from './domElements.js';

/**
 * 消息渲染器类
 */
class MessageRenderer {
    constructor() {
        this.messageContainer = DOM.executionLog;
        this.currentAIContent = '';
        this.isAIContentStarted = false;
        this.renderQueue = [];
        this.isRenderingQueue = false;
        
        // 滚动优化相关
        this.scrollTimer = null;
        this.shouldAutoScroll = true;
        this.lastScrollHeight = 0;
        
        // 绑定滚动监听，检测用户是否手动滚动
        this.bindScrollListener();
    }

    /**
     * 绑定滚动监听器，检测用户手动滚动
     */
    bindScrollListener() {
        if (this.messageContainer) {
            this.messageContainer.addEventListener('scroll', () => {
                // 检查用户是否滚动到底部附近（容忍范围5px）
                const container = this.messageContainer;
                const isNearBottom = container.scrollTop + container.clientHeight >= container.scrollHeight - 5;
                
                // 只有当用户在底部附近时才自动滚动
                this.shouldAutoScroll = isNearBottom;
            });
        }
    }

    /**
     * 防抖滚动到底部
     */
    scrollToBottom() {
        // 如果用户不在底部附近，则不自动滚动
        if (!this.shouldAutoScroll) {
            return;
        }
        
        // 清除之前的滚动定时器
        if (this.scrollTimer) {
            cancelAnimationFrame(this.scrollTimer);
        }
        
        // 使用 requestAnimationFrame 优化滚动时机
        this.scrollTimer = requestAnimationFrame(() => {
            const container = this.messageContainer;
            if (container) {
                // 检查内容高度是否发生变化，避免不必要的滚动
                if (container.scrollHeight !== this.lastScrollHeight) {
                    container.scrollTop = container.scrollHeight;
                    this.lastScrollHeight = container.scrollHeight;
                }
            }
            this.scrollTimer = null;
        });
    }

    /**
     * 强制滚动到底部（用于新消息或重要操作）
     */
    forceScrollToBottom() {
        this.shouldAutoScroll = true;
        this.scrollToBottom();
    }
    /**
     * 添加系统消息
     * @param {string} message - 消息内容
     * @param {string} type - 消息类型 (info, warning, error, success)
     */
    addSystemMessage(message, type = 'info') {
        const messageDiv = this.createMessageElement('system', type);
        messageDiv.innerHTML = `
            <div class="message-content">${this.getSystemIcon(type)} ${message}</div>
        `;
        this.appendMessage(messageDiv, true); // 系统消息强制滚动
    }

    /**
     * 添加步骤消息
     * @param {Object} stepData - 步骤数据
     */
    addStepMessage(stepData) {
        const stepStatus = stepData.completed ? 'completed' : 'pending';
        const messageDiv = this.createMessageElement('step', stepStatus);
        
        // 构造步骤标题，处理可能为 null 的步骤号
        let stepTitle;
        if (stepData.step_number !== null && stepData.step_number !== undefined) {
            stepTitle = `📋 步骤 ${stepData.step_number}: ${stepData.title}`;
        } else {
            stepTitle = `📋 ${stepData.title}`;
        }
        
        messageDiv.innerHTML = `
            <div class="message-content">
                <div class="step-title">${stepTitle}</div>
                <div class="step-description">${stepData.description}</div>
                ${stepData.progress ? `<div class="step-progress">进度: ${stepData.progress}%</div>` : ''}
            </div>
        `;
        this.appendMessage(messageDiv, true); // 步骤消息强制滚动
    }

    /**
     * 添加AI思考消息
     * @param {string} content - 思考内容
     */
    addAIThinkingMessage(content) {
        const messageDiv = this.createMessageElement('ai-thinking');
        messageDiv.innerHTML = `
            <div class="message-content ai-thinking-content">
                🤔 AI 思考中... ${this.formatMarkdown(content)}
            </div>
        `;
        this.appendMessage(messageDiv, true); // AI思考消息强制滚动
    }

    /**
     * 开始AI内容流式输出
     */
    startAIContentStream() {
        // 重置状态
        this.isAIContentStarted = true;
        this.currentAIContent = '';
        
        const messageDiv = this.createMessageElement('ai-content', 'streaming');
        messageDiv.innerHTML = `
            <div class="message-content ai-content-streaming" id="current-ai-content">
                <div class="ai-content-header">🤖 AI 分析结果:</div>
                <div class="ai-content-body">
                    <div class="streaming-indicator">正在生成内容...</div>
                    <div class="ai-content-text" id="ai-content-text"></div>
                </div>
            </div>
        `;
        this.appendMessage(messageDiv, true); // 开始流式输出时强制滚动
        
        return messageDiv;
    }

    /**
     * 追加AI内容到流式输出
     * @param {string} content - 内容片段
     */
    appendAIContent(content) {
        if (!content) return;
        
        console.log('追加AI内容chunk:', content.substring(0, 50) + (content.length > 50 ? '...' : ''));
        
        // 将内容添加到渲染队列
        this.renderQueue.push(content);
        this.processRenderQueue();
    }

    /**
     * 处理渲染队列
     */
    processRenderQueue() {
        if (this.isRenderingQueue || this.renderQueue.length === 0) {
            return;
        }

        this.isRenderingQueue = true;
        
        // 使用 requestAnimationFrame 确保渲染性能
        const renderBatch = () => {
            const batchSize = Math.min(5, this.renderQueue.length); // 增加批次大小以减少滚动次数
            let hasRenderedContent = false;
            
            for (let i = 0; i < batchSize; i++) {
                const content = this.renderQueue.shift();
                if (content) {
                    this.renderContentChunk(content);
                    hasRenderedContent = true;
                }
            }
            
            // 只在渲染了内容后进行一次滚动，而不是每个chunk都滚动
            if (hasRenderedContent) {
                this.scrollToBottom();
            }
            
            if (this.renderQueue.length > 0) {
                // 如果还有内容要渲染，继续下一批
                requestAnimationFrame(renderBatch);
            } else {
                this.isRenderingQueue = false;
                // 最后一次确保滚动到底部
                this.scrollToBottom();
            }
        };
        
        requestAnimationFrame(renderBatch);
    }

    /**
     * 渲染单个内容块
     * @param {string} content - 内容块
     */
    renderContentChunk(content) {
        const aiContentTextDiv = document.getElementById('ai-content-text');
        if (aiContentTextDiv) {
            // 创建文本节点来显示内容，避免HTML解析延迟
            const textNode = document.createTextNode(content);
            aiContentTextDiv.appendChild(textNode);
            // 移除这里的滚动调用，在批次处理中统一滚动
        } else {
            console.warn('找不到ai-content-text元素，内容将缓存');
            // 如果找不到元素，先缓存内容
            this.currentAIContent += content;
        }
    }

    /**
     * 完成AI内容流式输出
     */
    finishAIContentStream() {
        // 等待渲染队列完成
        const waitForQueue = () => {
            if (this.renderQueue.length > 0 || this.isRenderingQueue) {
                setTimeout(waitForQueue, 50);
                return;
            }
            
            const currentContentDiv = document.getElementById('current-ai-content');
            if (currentContentDiv) {
                // 移除流式指示器
                const streamingIndicator = currentContentDiv.querySelector('.streaming-indicator');
                if (streamingIndicator) {
                    streamingIndicator.remove();
                }
                
                // 获取AI内容文本区域
                const aiContentTextDiv = currentContentDiv.querySelector('#ai-content-text');
                if (aiContentTextDiv && this.currentAIContent.trim()) {
                    // 处理缓存的内容（如果有的话）
                    const textNode = document.createTextNode(this.currentAIContent);
                    aiContentTextDiv.appendChild(textNode);
                }
                
                // 现在对整个内容进行Markdown渲染
                if (aiContentTextDiv) {
                    const allText = aiContentTextDiv.textContent || '';
                    if (allText.trim()) {
                        aiContentTextDiv.innerHTML = this.formatMarkdown(allText);
                    }
                }
                
                // 移除streaming类，标记为完成状态
                currentContentDiv.classList.remove('ai-content-streaming');
                currentContentDiv.classList.add('ai-content-completed');
                currentContentDiv.removeAttribute('id');
            }
            
            // 重置状态
            this.isAIContentStarted = false;
            this.currentAIContent = '';
            this.renderQueue = [];
            this.isRenderingQueue = false;
            
            // 完成时强制滚动到底部
            this.forceScrollToBottom();
            
            console.log('AI内容流式输出完成');
        };
        
        waitForQueue();
    }

    /**
     * 添加工具调用消息
     * @param {Object} toolCall - 工具调用数据
     */
    addToolCallMessage(toolCall) {
        const messageDiv = this.createMessageElement('tool-call');
        
        // 如果已经是对象就直接使用，如果是字符串就解析
        let argumentsStr = '';
        if (toolCall.function?.arguments) {
            try {
                const args = typeof toolCall.function.arguments === 'string' 
                    ? JSON.parse(toolCall.function.arguments)
                    : toolCall.function.arguments;
                argumentsStr = JSON.stringify(args, null, 2);
            } catch (error) {
                console.warn('工具参数解析失败:', error);
                argumentsStr = String(toolCall.function.arguments);
            }
        }
        
        // 构建工具调用描述，优先使用thoughts，回退到默认文案
        let toolDescription;
        const toolName = toolCall.function?.name || '未知工具';
        const thoughts = toolCall.function?.thoughts;
        
        if (thoughts && thoughts.trim()) {
            // 使用AI的意图思考作为描述
            toolDescription = `🔧 ${this.formatMarkdown(thoughts.trim())}`;
        } else {
            // 回退到默认文案
            toolDescription = `🔧 正在调用工具: ${toolName}`;
        }
        
        messageDiv.innerHTML = `
            <div class="message-content">
                <div class="tool-call-description">
                    ${toolDescription}
                </div>
                <div class="tool-call-name">
                    工具: <code>${toolName}</code>
                </div>
                ${argumentsStr ? `
                    <details class="tool-arguments">
                        <summary>调用参数</summary>
                        <pre><code>${argumentsStr}</code></pre>
                    </details>
                ` : ''}
            </div>
        `;
        this.appendMessage(messageDiv, true); // 工具调用强制滚动
    }

    /**
     * 添加工具结果消息
     * @param {Object} result - 工具执行结果
     */
    addToolResultMessage(result) {
        const messageDiv = this.createMessageElement('tool-result', result.success ? 'success' : 'error');
        const content = result.success ? result.result : result.error;
        
        messageDiv.innerHTML = `
            <div class="message-content">
                <div class="tool-result-header">
                    ${result.success ? '✅' : '❌'} ${result.success ? '执行成功' : '执行失败'}
                </div>
                <div class="tool-result-content">
                    ${this.formatToolResult(content, result.success)}
                </div>
            </div>
        `;
        this.appendMessage(messageDiv, true); // 工具结果强制滚动
    }

    /**
     * 添加错误消息
     * @param {string} error - 错误信息
     */
    addErrorMessage(error) {
        const messageDiv = this.createMessageElement('error');
        messageDiv.innerHTML = `
            <div class="message-content error-content">
                ❌ 错误: ${error}
            </div>
        `;
        this.appendMessage(messageDiv, true); // 错误消息强制滚动
    }

    /**
     * 清空所有消息
     */
    clearMessages() {
        this.messageContainer.innerHTML = '';
        // 重置流式渲染状态
        this.renderQueue = [];
        this.isRenderingQueue = false;
        this.currentAIContent = '';
        this.isAIContentStarted = false;
    }

    // --- 私有方法 ---

    /**
     * 创建消息元素
     */
    createMessageElement(type, status = '') {
        const messageDiv = document.createElement('div');
        messageDiv.className = `workflow-message ${type} ${status}`;
        return messageDiv;
    }

    /**
     * 获取系统图标
     */
    getSystemIcon(type) {
        const iconMap = {
            info: 'ℹ️',
            warning: '⚠️', 
            error: '❌',
            success: '✅'
        };
        return iconMap[type] || 'ℹ️';
    }

    /**
     * 格式化Markdown内容
     */
    formatMarkdown(content) {
        if (!content) return '';
        
        // 清理文本内容，防止XSS攻击
        const sanitize = (text) => {
            if (!text) return '';
            return text.replace(/<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>/gi, '');
        };
        
        const sanitizedContent = sanitize(content);
        
        // 使用marked.js进行markdown渲染
        if (typeof marked !== 'undefined') {
            try {
                return marked.parse(sanitizedContent);
            } catch (e) {
                console.warn('Markdown渲染失败，使用原始内容:', e);
                return sanitizedContent;
            }
        }
        
        // 如果marked.js不可用，使用简单的替换逻辑
        return sanitizedContent
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            .replace(/`(.*?)`/g, '<code>$1</code>')
            .replace(/\n/g, '<br>');
    }

    /**
     * 格式化工具结果
     * @param {*} result - 工具执行结果
     * @param {boolean} isSuccess - 是否执行成功
     */
    formatToolResult(result, isSuccess = true) {
        console.log('格式化工具结果:', { result, isSuccess });
        
        // 如果执行失败，直接显示错误信息
        if (!isSuccess) {
            if (typeof result === 'string') {
                return `<pre>${result}</pre>`;
            } else if (typeof result === 'object') {
                return `<pre><code>${JSON.stringify(result, null, 2)}</code></pre>`;
            }
            return result;
        }
        
        // 执行成功时，尝试提取 output 字段
        let outputContent = null;
        
        if (typeof result === 'object' && result !== null) {
            // 尝试从对象中提取 output 字段
            if (result.output !== undefined) {
                outputContent = result.output;
                console.log('从 result.output 提取内容:', outputContent);
            } else if (result.result && result.result.output !== undefined) {
                outputContent = result.result.output;
                console.log('从 result.result.output 提取内容:', outputContent);
            } else {
                // 如果没有 output 字段，显示完整结果
                outputContent = result;
                console.log('未找到 output 字段，使用完整结果:', outputContent);
            }
        } else if (typeof result === 'string') {
            // 如果是字符串，尝试解析为JSON
            try {
                const parsed = JSON.parse(result);
                if (parsed.output !== undefined) {
                    outputContent = parsed.output;
                    console.log('从解析的JSON中提取 output:', outputContent);
                } else {
                    outputContent = result;
                    console.log('JSON中无 output 字段，使用原字符串:', outputContent);
                }
            } catch (e) {
                // 解析失败，直接使用原字符串
                outputContent = result;
                console.log('JSON解析失败，使用原字符串:', outputContent);
            }
        } else {
            outputContent = result;
            console.log('其他类型，直接使用:', outputContent);
        }
        
        // 格式化输出内容
        if (typeof outputContent === 'string') {
            // 检查是否是Markdown表格格式
            if (this.isMarkdownTable(outputContent)) {
                console.log('检测到Markdown表格，使用专门的表格渲染');
                return this.formatMarkdown(outputContent);
            } else {
                // 普通字符串使用 markdown 渲染
                console.log('使用 markdown 渲染字符串内容');
                return this.formatMarkdown(outputContent);
            }
        } else if (typeof outputContent === 'object') {
            // 对象类型先转为 JSON 字符串
            const jsonString = JSON.stringify(outputContent, null, 2);
            console.log('对象转JSON显示:', jsonString);
            return `<pre><code>${jsonString}</code></pre>`;
        }
        
        return outputContent;
    }

    /**
     * 检测字符串是否为Markdown表格格式
     * @param {string} content - 内容字符串
     * @returns {boolean} 是否为Markdown表格
     */
    isMarkdownTable(content) {
        if (!content || typeof content !== 'string') {
            return false;
        }
        
        const lines = content.trim().split('\n');
        if (lines.length < 3) {  // 至少需要表头、分隔线、数据行
            return false;
        }
        
        // 检查标准Markdown表格格式
        // 第一行应该是表头（包含 |）
        // 第二行应该是分隔符行（包含 | 和 ---）
        // 后续行应该是数据行（包含 |）
        
        const hasTableHeader = lines[0].includes('|');
        if (!hasTableHeader) {
            return false;
        }
        
        // 检查第二行是否是标准的Markdown表格分隔符
        const separatorLine = lines[1];
        const isSeparatorLine = separatorLine.includes('|') && 
                              separatorLine.includes('---') &&
                              separatorLine.trim().startsWith('|') &&
                              separatorLine.trim().endsWith('|');
        
        if (isSeparatorLine) {
            return true;
        }
        
        // 备用检测：检查是否有多行都包含 | 符号（兼容旧格式）
        const pipeLines = lines.filter(line => line.includes('|'));
        return pipeLines.length >= 3 && lines.some(line => line.includes('---'));
    }

    /**
     * 添加消息到容器
     * @param {HTMLElement} messageDiv - 消息元素
     * @param {boolean} forceScroll - 是否强制滚动到底部
     */
    appendMessage(messageDiv, forceScroll = false) {
        this.messageContainer.appendChild(messageDiv);
        
        if (forceScroll) {
            this.forceScrollToBottom();
        } else {
            this.scrollToBottom();
        }
    }
}

// 创建全局消息渲染器实例
const messageRenderer = new MessageRenderer();

export { messageRenderer };
