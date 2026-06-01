/**
 * 工具调用渲染器组件
 * 负责渲染工具调用的显示框和相关UI元素
 */
export class ToolCallRenderer {
    constructor() {
        this.cumulativeToolCallOffset = 0;
        this.sanitize = this.sanitize.bind(this);
    }

    /**
     * 清理文本内容，防止XSS攻击
     * @param {string} text - 要清理的文本
     * @returns {string} 清理后的文本
     */
    sanitize(text) {
        if (!text) return '';
        return text.replace(/<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>/gi, '');
    }

    /**
     * 清理工具调用标记
     * @param {string} content - 要清理的内容
     * @returns {string} 清理后的内容
     */
    cleanToolCallMarkers(content) {
        if (!content) return '';
        return content
            .replace(/<｜tool▁call▁end｜>/g, '')
            .replace(/<｜tool▁calls▁end｜>/g, '')
            .replace(/<｜DSML｜function_calls>[\s\S]*?<\/｜DSML｜function_calls>/g, '')
            .replace(/<｜DSML｜function_calls>[\s\S]*$/g, '');
    }

    /**
     * 处理markdown代码块中的表格
     * @param {string} content - 内容字符串
     * @returns {string} 处理后的内容
     */
    processMarkdownTables(content) {
        if (!content) return '';
        
        // 匹配 ```markdown 代码块
        const markdownCodeBlockRegex = /```markdown\s*([\s\S]*?)\s*```/g;
        
        return content.replace(markdownCodeBlockRegex, (match, markdownContent) => {
            // 检查是否包含表格语法
            const tableRegex = /\|.*\|/;
            if (tableRegex.test(markdownContent)) {
                // 如果包含表格，直接返回表格内容（不带代码块包装）
                return markdownContent.trim();
            }
            // 如果不是表格，保持原样
            return match;
        });
    }

    /**
     * 渲染Markdown内容
     * @param {string} content - Markdown内容
     * @returns {string} 渲染后的HTML
     */
    renderMarkdown(content) {
        const processedContent = this.processMarkdownTables(content);
        const sanitizedContent = this.sanitize(processedContent);
        
        if (typeof marked !== 'undefined') {
            try {
                return marked.parse(sanitizedContent);
            } catch (e) {
                return sanitizedContent;
            }
        }
        return sanitizedContent;
    }

    /**
     * 创建工具调用显示框
     * @param {Object} toolCall - 工具调用数据
     * @param {number} toolCallIndex - 工具调用索引
     * @param {string} aiMessageId - AI消息ID
     * @param {Function} onDetailsClick - 详情按钮点击回调
     * @returns {HTMLElement} 工具调用显示框元素
     */
    createToolCallDisplay(toolCall, toolCallIndex, aiMessageId, onDetailsClick) {
        const toolCallDisplay = document.createElement('div');
        toolCallDisplay.className = 'tool-call-display';
        toolCallDisplay.dataset.toolCallIndex = toolCallIndex;
        toolCallDisplay.dataset.aiMessageId = aiMessageId;

        // 创建思考文本
        const thoughtsSpan = document.createElement('span');
        thoughtsSpan.className = 'tool-call-thoughts';
        thoughtsSpan.textContent = this.getThoughtsText(toolCall);
        toolCallDisplay.appendChild(thoughtsSpan);

        // 创建详情按钮
        const detailsButton = document.createElement('button');
        detailsButton.textContent = '详情';
        detailsButton.className = 'tool-call-details-btn';

        // 如果 aiMessageId 是临时的 (例如, 'streaming'，由 app.js 在流式处理时传入), 初始禁用按钮
        if (aiMessageId === 'streaming') {
            detailsButton.disabled = true;
        }

        detailsButton.addEventListener('click', (e) => {
            e.stopPropagation();
            // 从元素的 dataset 中动态获取最新的 aiMessageId 和 toolCallIndex
            const currentAiMessageId = toolCallDisplay.dataset.aiMessageId;
            const currentToolCallIndex = parseInt(toolCallDisplay.dataset.toolCallIndex, 10);
            if (onDetailsClick) {
                onDetailsClick(currentAiMessageId, currentToolCallIndex);
            }
        });
        toolCallDisplay.appendChild(detailsButton);

        return toolCallDisplay;
    }

    /**
     * 创建加载中的工具调用占位符
     * @param {boolean} disabled - 是否禁用详情按钮
     * @returns {HTMLElement} 加载占位符元素
     */
    createLoadingToolCallPlaceholder(disabled = true) {
        const placeholder = document.createElement('div');
        placeholder.className = 'tool-call-display tool-call-loading';
        
        const thoughtsSpan = document.createElement('span');
        thoughtsSpan.className = 'tool-call-thoughts';
        thoughtsSpan.textContent = "正在执行工具...";
        placeholder.appendChild(thoughtsSpan);

        const detailsButton = document.createElement('button');
        detailsButton.textContent = '详情';
        detailsButton.className = 'tool-call-details-btn';
        detailsButton.disabled = disabled;
        placeholder.appendChild(detailsButton);

        return placeholder;
    }

    /**
     * 创建JSON加载块
     * @returns {HTMLElement} JSON加载块元素
     */
    createJsonLoadingBlock() {
        const loadingDiv = document.createElement('div');
        loadingDiv.className = 'loading-json-block';
        loadingDiv.textContent = '正在加载工具调用...';
        loadingDiv.style.cssText = 'background: #f5f5f5; padding: 8px; border-radius: 4px; font-style: italic; color: #666; margin: 8px 0;';
        return loadingDiv;
    }

    /**
     * 创建文本内容块
     * @param {string} textContent - 文本内容
     * @returns {HTMLElement} markdown处理后的文本内容元素
     */
    createTextBlock(textContent) {
        const textElement = document.createElement('div');
        textElement.className = 'text-content-block';
        
        if (textContent.trim()) {
            textElement.innerHTML = this.renderMarkdown(textContent.trim());
        }
        
        return textElement;
    }

    /**
     * 创建原始JSON显示块
     * @param {string} jsonContent - JSON内容
     * @returns {HTMLElement} JSON显示块
     */
    createRawJsonBlock(jsonContent) {
        const pre = document.createElement('pre');
        pre.className = 'raw-json-block';
        const code = document.createElement('code');
        try {
            code.textContent = JSON.stringify(JSON.parse(jsonContent), null, 2);
        } catch (e) {
            code.textContent = jsonContent;
        }
        pre.appendChild(code);
        return pre;
    }

    /**
     * 获取工具调用的思考文本
     * @param {Object} toolCall - 工具调用数据
     * @param {number} toolCallIndex - 工具调用索引
     * @returns {string} 思考文本
     */
    getThoughtsText(toolCall) {
        if (toolCall.thoughts) {
            return toolCall.thoughts;
        } else if (toolCall.name) {
            return `正在执行工具: ${toolCall.name}`;
        } else {
            return `正在执行工具...`;
        }
    }

    /**
     * 解析JSON块的位置信息
     * @param {string} content - 内容字符串
     * @returns {Object} 解析结果 {jsonStarts: number[], jsonEnds: number[]}
     */
    parseJsonBlocks(content) {
        const jsonBlockStartRegex = /```json/g;
        const jsonBlockEndRegex = /```/g;
        const jsonStarts = [];
        const jsonEnds = [];
        let match;

        // 收集所有```json的开始位置
        while ((match = jsonBlockStartRegex.exec(content)) !== null) {
            jsonStarts.push(match.index);
        }

        // 收集所有```的结束位置
        jsonBlockEndRegex.lastIndex = 0;
        while ((match = jsonBlockEndRegex.exec(content)) !== null) {
            jsonEnds.push(match.index);
        }

        return { jsonStarts, jsonEnds };
    }

    /**
     * 解析工具调用数据并创建显示元素
     * @param {Object} toolCallData - 解析后的工具调用数据
     * @param {string} aiMessageId - AI消息ID
     * @param {Function} onDetailsClick - 详情按钮点击回调
     * @param {number} startIndex - 起始索引（用于流式渲染）
     * @returns {Array<HTMLElement>} 工具调用显示元素数组
     */
    renderToolCallsFromData(toolCallData, aiMessageId, onDetailsClick, startIndex = 0) {
        const elements = [];
        
        if (toolCallData.tool_calls && toolCallData.tool_calls.length > 0) {
            toolCallData.tool_calls.forEach((toolCall, localIndex) => {
                const currentToolCallOverallIndex = startIndex + localIndex;
                console.log(`Rendering tool call ${currentToolCallOverallIndex}:`, toolCall);
                const element = this.createToolCallDisplay(
                    toolCall, 
                    currentToolCallOverallIndex, 
                    aiMessageId, 
                    onDetailsClick
                );
                elements.push(element);
            });
        }
        
        return elements;
    }

    /**
     * 处理不完整的JSON块（流式渲染时）
     * @param {string} incompleteJsonContent - 不完整的JSON内容
     * @returns {HTMLElement} 处理结果元素
     */
    handleIncompleteJsonBlock(incompleteJsonContent) {
        // 尝试检测是否包含工具调用
        if (incompleteJsonContent.includes('"tool_calls"')) {
            return this.createLoadingToolCallPlaceholder();
        } else {
            return this.createJsonLoadingBlock();
        }
    }

    /**
     * 重置累积索引计数器
     */
    resetCumulativeOffset() {
        this.cumulativeToolCallOffset = 0;
    }

    /**
     * 静态渲染完整的工具调用内容
     * @param {HTMLElement} container - 容器元素
     * @param {string} content - 内容字符串
     * @param {string} aiMessageId - AI消息ID
     * @param {Function} onDetailsClick - 详情点击回调
     * @returns {boolean} 是否找到工具调用
     */
    renderStaticToolCall(container, content, aiMessageId, onDetailsClick) {
        // 首先清理工具调用标记
        const cleanedContent = this.cleanToolCallMarkers(content);
        
        const jsonBlockRegex = /```json\s*([\s\S]*?)\s*```/g;
        let match;
        let indexPointer = 0;
        let toolCallFound = false;
        let toolCallIndex = 0; // 本地工具调用索引计数器

        container.innerHTML = '';

        while ((match = jsonBlockRegex.exec(cleanedContent)) !== null) {
            toolCallFound = true;
            
            // 渲染JSON块之前的文本
            const textBeforeToolcall = cleanedContent.substring(indexPointer, match.index);
            if (textBeforeToolcall.trim()) {
                const textElement = this.createTextBlock(textBeforeToolcall);
                container.appendChild(textElement);
            }

            const jsonString = match[1];
            try {
                const toolCallData = JSON.parse(jsonString);
                const toolCallElements = this.renderToolCallsFromData(
                    toolCallData, 
                    aiMessageId, 
                    onDetailsClick,
                    toolCallIndex // 传入当前索引
                );
                
                // 更新索引计数器
                if (toolCallData.tool_calls) {
                    toolCallIndex += toolCallData.tool_calls.length;
                }
                
                toolCallElements.forEach(element => container.appendChild(element));
            } catch (e) {
                console.error("Failed to parse tool_calls JSON:", e, jsonString);
                const rawJsonElement = this.createRawJsonBlock(match[0]);
                container.appendChild(rawJsonElement);
            }
            
            indexPointer = jsonBlockRegex.lastIndex;
        }

        // 渲染剩余文本
        if (toolCallFound) {
            const textAfter = cleanedContent.substring(indexPointer);
            if (textAfter.trim()) {
                const textElement = this.createTextBlock(textAfter);
                container.appendChild(textElement);
            }
        } else {
            // 没有工具调用
            const textElement = this.createTextBlock(cleanedContent);
            container.appendChild(textElement);
        }

        return toolCallFound;
    }

    /**
     * 流式渲染工具调用内容 (优化版)
     * @param {HTMLElement} container - 容器元素
     * @param {string} content - 内容字符串
     * @param {string} aiMessageId - AI消息ID
     * @param {Function} onDetailsClick - 详情点击回调
     */
    renderStreamingToolCall(container, content, aiMessageId, onDetailsClick) {
        const descriptors = this.generateRenderDescriptors(content, aiMessageId, onDetailsClick);
        
        let childIndex = 0;
        
        for (let i = 0; i < descriptors.length; i++) {
            const desc = descriptors[i];
            let child = container.children[childIndex];
            
            if (!child) {
                // Append new
                const newEl = this.createFromDescriptor(desc);
                container.appendChild(newEl);
                childIndex++;
                continue;
            }
            
            // Check if match
            if (this.isMatch(child, desc)) {
                this.updateElement(child, desc);
                childIndex++;
            } else {
                // Mismatch - insert new element before current child
                // This handles cases where a text block splits or a new block appears in middle (unlikely in append-only stream but possible)
                // For append-only stream, usually child is null or matches.
                // If we have a mismatch, it means the structure changed.
                const newEl = this.createFromDescriptor(desc);
                container.insertBefore(newEl, child);
                childIndex++;
            }
        }
        
        // Remove remaining children
        while (container.children.length > childIndex) {
            container.removeChild(container.lastChild);
        }
    }

    /**
     * 生成渲染描述符列表
     * @param {string} content - 内容字符串
     * @param {string} aiMessageId - AI消息ID
     * @param {Function} onDetailsClick - 详情点击回调
     * @returns {Array} 描述符数组
     */
    generateRenderDescriptors(content, aiMessageId, onDetailsClick) {
        const descriptors = [];
        // 首先清理工具调用标记
        const cleanedContent = this.cleanToolCallMarkers(content);
        const { jsonStarts, jsonEnds } = this.parseJsonBlocks(cleanedContent);
        
        let lastIndex = 0;
        let toolCallIndex = 0;

        for (let i = 0; i < jsonStarts.length; i++) {
            const jsonStart = jsonStarts[i];
            
            // 渲染json块之前的文本
            const textBefore = cleanedContent.substring(lastIndex, jsonStart);
            if (textBefore.trim()) {
                descriptors.push({ type: 'text', content: textBefore });
            }

            const jsonBlockStartPos = jsonStart + 7; // "```json".length
            let correspondingEndIndex = -1;
            
            // 查找对应的结束位置
            for (let j = 0; j < jsonEnds.length; j++) {
                if (jsonEnds[j] > jsonBlockStartPos) {
                    correspondingEndIndex = j;
                    break;
                }
            }

            if (correspondingEndIndex !== -1) {
                // 完整的json块
                const jsonEnd = jsonEnds[correspondingEndIndex];
                const jsonContent = cleanedContent.substring(jsonBlockStartPos, jsonEnd).trim();
                
                try {
                    const toolCallData = JSON.parse(jsonContent);
                    if (toolCallData.tool_calls) {
                        toolCallData.tool_calls.forEach((toolCall) => {
                             descriptors.push({ 
                                 type: 'tool', 
                                 data: toolCall, 
                                 index: toolCallIndex,
                                 aiMessageId: aiMessageId,
                                 onDetailsClick: onDetailsClick
                             });
                             toolCallIndex++;
                        });
                    }
                } catch (e) {
                    descriptors.push({ type: 'raw-json', content: jsonContent });
                }
                
                lastIndex = jsonEnd + 3; // "```".length
            } else {
                // 不完整的json块
                const incompleteJsonContent = cleanedContent.substring(jsonBlockStartPos);
                descriptors.push({ type: 'incomplete-json', content: incompleteJsonContent });
                lastIndex = cleanedContent.length;
                break;
            }
        }

        // 渲染剩余的文本内容
        if (lastIndex < cleanedContent.length) {
            const remainingText = cleanedContent.substring(lastIndex);
            if (remainingText.trim()) {
                descriptors.push({ type: 'text', content: remainingText });
            }
        }
        
        return descriptors;
    }

    /**
     * 根据描述符创建DOM元素
     * @param {Object} desc - 描述符
     * @returns {HTMLElement} DOM元素
     */
    createFromDescriptor(desc) {
        if (desc.type === 'text') {
            return this.createTextBlock(desc.content);
        } else if (desc.type === 'tool') {
            return this.createToolCallDisplay(desc.data, desc.index, desc.aiMessageId, desc.onDetailsClick);
        } else if (desc.type === 'incomplete-json') {
            return this.handleIncompleteJsonBlock(desc.content);
        } else if (desc.type === 'raw-json') {
            return this.createRawJsonBlock(desc.content);
        }
        return document.createElement('div');
    }

    /**
     * 检查DOM元素是否与描述符匹配
     * @param {HTMLElement} element - DOM元素
     * @param {Object} desc - 描述符
     * @returns {boolean} 是否匹配
     */
    isMatch(element, desc) {
        if (desc.type === 'text') {
            return element.classList.contains('text-content-block');
        } else if (desc.type === 'tool') {
            return element.classList.contains('tool-call-display') && 
                   parseInt(element.dataset.toolCallIndex) === desc.index;
        } else if (desc.type === 'incomplete-json') {
            // 只要是加载状态的块，我们都认为是匹配的，可以更新
            return element.classList.contains('tool-call-loading') || element.classList.contains('loading-json-block');
        } else if (desc.type === 'raw-json') {
            return element.classList.contains('raw-json-block');
        }
        return false;
    }

    /**
     * 更新DOM元素
     * @param {HTMLElement} element - DOM元素
     * @param {Object} desc - 描述符
     */
    updateElement(element, desc) {
        if (desc.type === 'text') {
            const newHtml = this.renderMarkdown(desc.content.trim());
            if (element.innerHTML !== newHtml) {
                element.innerHTML = newHtml;
            }
        } else if (desc.type === 'tool') {
            // 更新思考内容
            const thoughtsSpan = element.querySelector('.tool-call-thoughts');
            const newThoughts = this.getThoughtsText(desc.data);
            if (thoughtsSpan && thoughtsSpan.textContent !== newThoughts) {
                thoughtsSpan.textContent = newThoughts;
            }
            // 更新aiMessageId (如果从streaming变为真实ID)
            if (element.dataset.aiMessageId !== desc.aiMessageId) {
                element.dataset.aiMessageId = desc.aiMessageId;
                const btn = element.querySelector('.tool-call-details-btn');
                if (btn && desc.aiMessageId !== 'streaming') {
                    btn.disabled = false;
                }
            }
        } else if (desc.type === 'incomplete-json') {
            // 不完整JSON块通常不需要更新，或者可以根据内容切换类型
            // 这里简单处理，如果类型变了（比如从json loading变成tool loading），可能需要替换
            // 但 handleIncompleteJsonBlock 返回的是新元素。
            // 我们可以检查是否需要替换
            const newEl = this.handleIncompleteJsonBlock(desc.content);
            if (element.className !== newEl.className) {
                element.className = newEl.className;
                element.innerHTML = newEl.innerHTML;
            }
        }
        // raw-json 一般不更新
    }
}

// 创建单例实例
export const toolCallRenderer = new ToolCallRenderer();