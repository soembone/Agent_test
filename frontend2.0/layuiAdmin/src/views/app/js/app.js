import ApiClient from '../../../../../assets/js/api.js';

import * as DOM from './domElements.js';
import { toggleSidebar, initializeSidebarState } from './sidebar.js';
import { ensureAuthenticated } from './auth.js';
import * as ConversationService from './conversationService.js';
import * as ChatView from './chatView.js';
import { handleRouteChange as routeHandler } from './router.js';
import { initializePanelResizer, getResizerConstants } from './panelResizer.js';
import { autoResizeTextarea } from './utils.js';
import LoadingBar from './loadingBar.js';
import { toolCallRenderer } from './ToolCallRenderer.js';
import fileUploadManager from './FileUploadManager.js'; 

document.addEventListener('DOMContentLoaded', async () => {

    let conversations = {}; // 存储所有对话及其消息
    let currentConversationId = null; // 当前对话ID
    let currentStreamController = null; // 用于跟踪当前的流控制器
    let currentlyDisplayedToolResultId = null; // 用于跟踪当前显示的工具调用结果ID
    let isRecording = false; // 语音录制状态

    // const REVIEW_SESSION_ID = localStorage.getItem('review_session_id'); 
    const REVIEW_SESSION_ID = 99; 

    const resizerConstants = getResizerConstants();

    initializePanelResizer(); // 初始化拖动条

    // 更新发送按钮状态的函数
    function updateSendButtonState(isSending = false) {
        const sendIcon = DOM.sendButton.querySelector('.send-icon');
        const stopIcon = DOM.sendButton.querySelector('.stop-icon');
        
        if (isSending) {
            DOM.sendButton.classList.add('sending');
            sendIcon.style.display = 'none';
            stopIcon.style.display = 'block';
            DOM.sendButton.title = '停止生成';
        } else {
            DOM.sendButton.classList.remove('sending');
            sendIcon.style.display = 'block';
            stopIcon.style.display = 'none';
            DOM.sendButton.title = '发送消息';
        }
    }

    // 语音输入处理
    function handleVoiceInput() {
        const voiceButton = document.getElementById('voice-button');
        
        if (!isRecording) {
            startVoiceRecording();
            voiceButton.classList.add('voice-active');
            isRecording = true;
        } else {
            stopVoiceRecording();
            voiceButton.classList.remove('voice-active');
            isRecording = false;
        }
    }

    function startVoiceRecording() {
        // 检查浏览器是否支持语音识别
        if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
            alert('您的浏览器不支持语音识别功能');
            return;
        }

        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        const recognition = new SpeechRecognition();
        
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = 'zh-CN';

        recognition.onstart = function() {
            console.log('语音识别开始');
        };

        recognition.onresult = function(event) {
            let finalTranscript = '';
            let interimTranscript = '';

            for (let i = event.resultIndex; i < event.results.length; i++) {
                const transcript = event.results[i][0].transcript;
                if (event.results[i].isFinal) {
                    finalTranscript += transcript;
                } else {
                    interimTranscript += transcript;
                }
            }

            DOM.messageInput.value = finalTranscript + interimTranscript;
            autoResizeTextarea(DOM.messageInput);
        };

        recognition.onerror = function(event) {
            console.error('语音识别错误:', event.error);
            const voiceButton = document.getElementById('voice-button');
            voiceButton.classList.remove('voice-active');
            isRecording = false;
        };

        recognition.onend = function() {
            const voiceButton = document.getElementById('voice-button');
            voiceButton.classList.remove('voice-active');
            isRecording = false;
        };

        recognition.start();
        window.currentRecognition = recognition;
    }

    function stopVoiceRecording() {
        if (window.currentRecognition) {
            window.currentRecognition.stop();
        }
    }

    // 显示聊天主界面函数
    function showChatInterfaceView() {
        if (DOM.mainHorizontalWrapper) DOM.mainHorizontalWrapper.style.display = 'flex';

        // 恢复聊天相关的UI状态，例如标题
        ChatView.updateDisplayedConversationTitle(currentConversationId, conversations);
        if (currentConversationId && DOM.messageInput) {
            DOM.messageInput.focus();
        }
        // 数据视图和拖动条的状态
        if (!currentConversationId || !conversations[currentConversationId]) {
            if (DOM.dataViewContainer) {
                DOM.dataViewContainer.style.width = '0px';
                DOM.dataViewContainer.style.minWidth = '0px';
                const placeholder = DOM.dataViewContainer.querySelector('.placeholder-content');
                if (placeholder) placeholder.style.display = 'block';
            }
            if (DOM.resizer) DOM.resizer.style.display = 'none';
            if (DOM.chatInterfaceWrapper) DOM.chatInterfaceWrapper.style.width = '100%';
        }
    }

    // 统一的消息渲染函数
    function renderMessage(message) {
        if (message.sender_type === 'user') {
            return renderUserMessage(message);
        } else if (message.sender_type === 'ai') {
            return renderAIMessage(message);
        }
        // tool 消息不直接显示在聊天区域
        return null;
    }

    function renderUserMessage(message) {
        const messageDiv = document.createElement('div');
        messageDiv.classList.add('message', 'user-message');
        messageDiv.id = message.id;
        messageDiv.textContent = message.content;
        return messageDiv;
    }

    function renderAIMessage(message) {
        const messageDiv = document.createElement('div');
        messageDiv.classList.add('message', 'ai-message');
        messageDiv.id = message.id;
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        messageDiv.appendChild(contentDiv);
        
        // 静态渲染AI回复
        toolCallRenderer.renderStaticToolCall(
            contentDiv, 
            message.content, 
            message.id, 
            displayDataView
        );
        
        return messageDiv;
    }

    // 显示数据视窗
    function displayDataView(aiMessageId, toolCallOrderIndex) {
        if (!currentConversationId || !conversations[currentConversationId]) return;

        const messages = conversations[currentConversationId].messages;
        // 确保找到的是AI类型的消息
        const aiMessage = messages.find(msg => msg.id === aiMessageId && msg.sender_type === 'ai');

        const placeholderContent = DOM.dataViewContainer.querySelector('.placeholder-content');
        const isDataViewVisible = parseFloat(DOM.dataViewContainer.style.width) > 0;

        const displayIdentifier = `${aiMessageId}:${toolCallOrderIndex}`;

        if (currentlyDisplayedToolResultId === displayIdentifier && isDataViewVisible) {
            DOM.dataViewContainer.style.width = '0px';
            DOM.dataViewContainer.style.minWidth = '0px';
            DOM.chatInterfaceWrapper.style.width = '100%';
            DOM.resizer.style.display = 'none';
            currentlyDisplayedToolResultId = null;
            if (placeholderContent) placeholderContent.style.display = 'block';
            return;
        }

        Array.from(DOM.dataViewContainer.children).forEach(child => {
            if (child !== placeholderContent) child.remove();
        });
        if (placeholderContent) placeholderContent.style.display = 'none';

        const showErrorInPanel = (titleText, messageText) => {
            if (placeholderContent) {
                placeholderContent.style.display = 'block';
                const titleEl = placeholderContent.querySelector('h5') || placeholderContent.querySelector('h3');
                if (titleEl) titleEl.textContent = titleText;
                const pEl = placeholderContent.querySelector('p');
                if (pEl) pEl.textContent = messageText;
                else {
                    const newP = document.createElement('p');
                    newP.textContent = messageText;
                    placeholderContent.appendChild(newP);
                }
            }

            if (DOM.resizer) DOM.resizer.style.display = 'block';

            requestAnimationFrame(() => {
                DOM.dataViewContainer.style.width = '30%';
                if (DOM.chatInterfaceWrapper) DOM.chatInterfaceWrapper.style.width = `calc(100% - 30% - ${resizerConstants.RESIZER_WIDTH}px)`;
            });
        };

        if (!aiMessage) { 
            console.warn("Could not find AI message for ID:", aiMessageId);
            showErrorInPanel('错误', '未能找到原始AI消息。');
            currentlyDisplayedToolResultId = displayIdentifier;
            return;
        }

        let targetToolCallId = null;
        if (aiMessage.additional_kwargs && aiMessage.additional_kwargs.tool_calls && aiMessage.additional_kwargs.tool_calls.length > toolCallOrderIndex) {
            const toolCallInfo = aiMessage.additional_kwargs.tool_calls[toolCallOrderIndex];
            if (toolCallInfo && toolCallInfo.id) {
                targetToolCallId = toolCallInfo.id;
            }
        }

        if (!targetToolCallId) {
            console.warn(`Could not find tool_call_id for AI message ID: ${aiMessageId} and tool call index: ${toolCallOrderIndex}`, aiMessage);
            showErrorInPanel('错误', `未能从AI消息中找到工具调用ID (索引 ${toolCallOrderIndex + 1})。`);
            currentlyDisplayedToolResultId = displayIdentifier;
            return;
        }

        // 在当前对话的所有消息中查找匹配的 tool 消息
        const toolMessage = messages.find(msg => msg.sender_type === 'tool' && msg.tool_call_id === targetToolCallId);
        if (toolMessage) {
            const toolResultView = document.createElement('div');
            toolResultView.className = 'tool-result-view';
            const title = document.createElement('h3');
            title.textContent = `查询结果 (工具调用 ${toolCallOrderIndex + 1}): `;
            toolResultView.appendChild(title);

            const contentDiv = document.createElement('div');
            contentDiv.className = 'markdown-body';
            
            if (typeof marked !== 'undefined' && marked.parse) {
                contentDiv.innerHTML = marked.parse(toolMessage.content);
            } else if (window.marked && window.marked.parse) {
                contentDiv.innerHTML = window.marked.parse(toolMessage.content);
            } else {
                const contentPre = document.createElement('pre');
                contentPre.textContent = toolMessage.content;
                contentDiv.appendChild(contentPre);
            }
            toolResultView.appendChild(contentDiv);

            DOM.dataViewContainer.appendChild(toolResultView);
            if (DOM.resizer) DOM.resizer.style.display = 'block';

            requestAnimationFrame(() => {
                DOM.dataViewContainer.style.width = '30%';
                if (DOM.chatInterfaceWrapper) {
                    DOM.chatInterfaceWrapper.style.width = `calc(100% - 30% - ${resizerConstants.RESIZER_WIDTH}px)`;
                }
            });
            currentlyDisplayedToolResultId = displayIdentifier;
        } else {
            console.warn(`Could not find tool result message for AI message ID: ${aiMessageId}, tool_call_id: ${targetToolCallId} (derived from index: ${toolCallOrderIndex})`, messages);
            showErrorInPanel('无结果', `未找到此工具调用 (索引 ${toolCallOrderIndex + 1}) 的结果消息。可能结果仍在加载中或未成功返回。`);
            currentlyDisplayedToolResultId = displayIdentifier;
        }
    }

    // --- 应用主逻辑 ---
    async function handleNewConversation() {
        LoadingBar.start();
        showChatInterfaceView();
        try {
            const newConversation = await ConversationService.createNewConversationAPI(REVIEW_SESSION_ID);
            if (newConversation && newConversation.id) {
                // 更新对话列表
                conversations = await ConversationService.loadConversationsFromAPI(REVIEW_SESSION_ID);
                ChatView.renderConversationHistoryList(conversations, currentConversationId, handleDeleteConversation, handleEditConversation);
                window.location.hash = `#chat/${newConversation.id}`;
            } else {
                console.error('新创建的对话缺少ID:', newConversation);
                alert('创建对话后未能获取对话ID，请刷新列表。');
                LoadingBar.finish();
            }
        } catch (error) {
            console.error('处理新对话创建失败:', error);
            LoadingBar.finish();
        }
    }

    async function handleDeleteConversation(conversationIdToDelete) {
        if (!conversationIdToDelete) return;
        showChatInterfaceView();
        try {
            await ConversationService.deleteConversationAPI(conversationIdToDelete);
            delete conversations[conversationIdToDelete];
            ChatView.renderConversationHistoryList(conversations, currentConversationId, handleDeleteConversation, handleEditConversation);

            if (currentConversationId === conversationIdToDelete) {
                currentConversationId = null;
                localStorage.removeItem('currentConversationId');
                const remainingConversationIds = Object.keys(conversations);
                if (remainingConversationIds.length > 0) {
                    window.location.hash = `#chat/${remainingConversationIds[0]}`;
                } else {
                    window.location.hash = ''; // 显示欢迎页面
                }
            }
        } catch (error) {
            console.error(`处理删除对话 ${conversationIdToDelete} 失败:`, error);
        }
    }

    async function handleEditConversation(conversationId) {
        const currentTitle = conversations[conversationId]?.title || "新对话";
        const newTitle = prompt("请输入新的对话标题:", currentTitle);
        
        if (newTitle !== null && newTitle.trim() !== "" && newTitle !== currentTitle) {
            try {
                await ConversationService.updateConversationTitleAPI(conversationId, newTitle);
                conversations[conversationId].title = newTitle;
                ChatView.renderConversationHistoryList(conversations, currentConversationId, handleDeleteConversation, handleEditConversation);
                ChatView.updateDisplayedConversationTitle(currentConversationId, conversations);
            } catch (error) {
                console.error('更新标题失败:', error);
            }
        }
    }

    async function activateConversation(conversationId) {
        // 只在切换到不同的对话时显示加载条
        if (conversationId !== currentConversationId) {
            LoadingBar.start();
        }
        
        showChatInterfaceView();
        if (currentStreamController) {
            currentStreamController.abort();
            currentStreamController = null;
        }

        if (conversationId && !conversations[conversationId]) {
            console.warn(`不存在的对话 ID: ${conversationId}.`);
            localStorage.removeItem('currentConversationId');
            const availableIds = Object.keys(conversations);
            // 显示欢迎页面或第一个可用对话
            if (availableIds.length > 0) window.location.hash = `#chat/${availableIds[0]}`;
            else window.location.hash = '';
            LoadingBar.finish();
            return;
        }

        currentConversationId = conversationId;
        if (conversationId) {
            localStorage.setItem('currentConversationId', conversationId);
            if (!conversations[conversationId].messages || conversations[conversationId].messages.length === 0) {
                const history = await ConversationService.loadConversationHistoryAPI(conversationId);
                conversations[conversationId].messages = history;
            }
        } else {
            localStorage.removeItem('currentConversationId');
        }

        ChatView.highlightActiveConversation(currentConversationId);
        ChatView.updateDisplayedConversationTitle(currentConversationId, conversations);
        ChatView.renderMessagesArea(currentConversationId, conversations, REVIEW_SESSION_ID, displayDataView); 

        if (currentConversationId) {
            DOM.messageInput.focus();
        }

        // 确保数据视窗在切换对话时隐藏，并重置聊天界面宽度
        if (DOM.dataViewContainer) {
            DOM.dataViewContainer.style.width = '0px';
            DOM.dataViewContainer.style.minWidth = '0px';
            const placeholder = DOM.dataViewContainer.querySelector('.placeholder-content');
            if (placeholder) placeholder.style.display = 'block';
            currentlyDisplayedToolResultId = null;
        }
        if (DOM.chatInterfaceWrapper) {
            DOM.chatInterfaceWrapper.style.width = '100%';
        }
        if (DOM.resizer) {
            DOM.resizer.style.display = 'none';
        }

        // 等待DOM更新后滚动到底部并完成加载
        requestAnimationFrame(() => {
            if (DOM.chatContainer) {
                DOM.chatContainer.scrollTop = DOM.chatContainer.scrollHeight;
            }
            LoadingBar.finish();
        });
    }

    // 发送消息
    async function sendMessage(conversationId, query) {
        if (currentStreamController) {
            currentStreamController.abort();
            currentStreamController = null;
        }

        updateSendButtonState(true);
        const uploadedFiles = fileUploadManager.getUploadedFiles();

        DOM.messageInput.value = '';

        // 创建AI消息容器，等待后端返回真实ID
        const aiMessageDiv = document.createElement('div');
        aiMessageDiv.classList.add('message', 'ai-message');
        
        // 创建内容容器
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        aiMessageDiv.appendChild(contentDiv);
        
        DOM.chatArea.appendChild(aiMessageDiv);
        DOM.chatContainer.scrollTop = DOM.chatContainer.scrollHeight;

        // 修改：为每个AI消息分别管理状态
        const aiMessageStates = new Map(); // messageId -> { contentDiv, botResponseText }
        let currentAiMessageId = null;
        let currentMessageState = {
            contentDiv: contentDiv,
            botResponseText: ''
        };

        // 思考状态跟踪
        let isInReasoningPhase = false;
        let reasoningCount = 0;
        let currentThinkingDiv = null;
        
        // 渲染节流状态
        let isRenderPending = false;

        // 重置工具调用索引计数器
        toolCallRenderer.resetCumulativeOffset();

        // 创建思考指示器
        const createThinkingDiv = () => {
            const thinkingDiv = document.createElement('div');
            thinkingDiv.className = 'thinking-indicator';
            thinkingDiv.innerHTML = `
                <img src="../../../../assets/images/thinking.png" alt="加载中" class="thinking-icon">
                <span>正在思考...</span>
            `;
            return thinkingDiv;
        };

        // 显示思考指示器的函数
        const showThinkingIndicator = () => {
            if (!currentThinkingDiv) {
                currentThinkingDiv = createThinkingDiv();
                // 根据reasoning次数决定插入位置
                if (reasoningCount === 1) {
                    // 第一次在消息开头
                    const activeMessageDiv = currentMessageState.contentDiv.parentElement;
                    activeMessageDiv.insertBefore(currentThinkingDiv, currentMessageState.contentDiv);
                } else {
                    // 后续次数在内容后面
                    const activeMessageDiv = currentMessageState.contentDiv.parentElement;
                    activeMessageDiv.appendChild(currentThinkingDiv);
                }
                DOM.chatContainer.scrollTop = DOM.chatContainer.scrollHeight;
            }
        };

        // 隐藏思考指示器的函数
        const hideThinkingIndicator = () => {
            if (currentThinkingDiv && currentThinkingDiv.parentNode) {
                currentThinkingDiv.remove();
                currentThinkingDiv = null;
            }
        };

        try {
            currentStreamController = ApiClient.streamConversationResponse(conversationId, query, {
                onOpen: () => console.log('Stream opened'),
                onMessage: (event) => {
                    const { type, data } = event;
                    
                    if (type === 'reasoning') {
                        // 开始新的reasoning阶段
                        if (!isInReasoningPhase) {
                            isInReasoningPhase = true;
                            reasoningCount++;
                            console.log(`开始第${reasoningCount}次推理阶段`);
                            showThinkingIndicator();
                        }
                        console.log('推理中:', data);
                    } else {
                        // 收到非reasoning事件，结束当前reasoning阶段
                        if (isInReasoningPhase) {
                            isInReasoningPhase = false;
                            console.log(`结束第${reasoningCount}次推理阶段`);
                            hideThinkingIndicator();
                        }
                    }
                    switch (type) {
                        case 'content':
                            // 修改：将内容累积到当前消息状态中
                            currentMessageState.botResponseText += data;
                            
                            if (!isRenderPending) {
                                isRenderPending = true;
                                requestAnimationFrame(() => {
                                    // 使用流式渲染，只渲染当前AI消息的内容
                                    toolCallRenderer.renderStreamingToolCall(
                                        currentMessageState.contentDiv, 
                                        currentMessageState.botResponseText, 
                                        currentAiMessageId || 'streaming',
                                        displayDataView
                                    );
                                    DOM.chatContainer.scrollTop = DOM.chatContainer.scrollHeight;
                                    isRenderPending = false;
                                });
                            }
                            break;
                            
                        case 'message_saved':
                            const processSingleSavedMessage = (savedMessage) => {
                                if (!savedMessage || !savedMessage.sender_type) {
                                    console.warn('Invalid message structure in message_saved:', savedMessage);
                                    return; 
                                }

                                if (savedMessage.sender_type === 'user') {
                                    const userMessageDiv = renderUserMessage(savedMessage);
                                    // 将用户消息插入到最新的AI消息之前
                                    const lastAiMessage = DOM.chatArea.querySelector('.ai-message:last-child');
                                    if (lastAiMessage && lastAiMessage.parentNode === DOM.chatArea) { 
                                        DOM.chatArea.insertBefore(userMessageDiv, lastAiMessage);
                                    } else {
                                        DOM.chatArea.appendChild(userMessageDiv);
                                    }
                                    
                                    if (conversations[conversationId]) {
                                        if (!conversations[conversationId].messages.find(m => m.id === savedMessage.id)) {
                                            conversations[conversationId].messages.push(savedMessage);
                                        }
                                    }
                                } else if (savedMessage.sender_type === 'ai') {
                                    // 修改：检测到新的AI消息时的处理
                                    if (currentAiMessageId && currentAiMessageId !== savedMessage.id) {
                                        console.log('检测到新的AI消息，创建新的消息容器');
                                        
                                        // 为新的AI消息创建独立的容器
                                        const newAiMessageDiv = document.createElement('div');
                                        newAiMessageDiv.classList.add('message', 'ai-message');
                                        newAiMessageDiv.id = savedMessage.id;
                                        
                                        const newContentDiv = document.createElement('div');
                                        newContentDiv.className = 'message-content';
                                        newAiMessageDiv.appendChild(newContentDiv);
                                        
                                        DOM.chatArea.appendChild(newAiMessageDiv);
                                        
                                        // 创建新的消息状态
                                        const newMessageState = {
                                            contentDiv: newContentDiv,
                                            botResponseText: ''
                                        };
                                        
                                        // 保存前一个消息状态
                                        if (currentAiMessageId) {
                                            aiMessageStates.set(currentAiMessageId, currentMessageState);
                                        }
                                        
                                        // 切换到新消息状态
                                        currentMessageState = newMessageState;
                                        aiMessageStates.set(savedMessage.id, newMessageState);
                                        
                                        // 重置工具调用索引计数器（每个新AI消息都从0开始）
                                        toolCallRenderer.resetCumulativeOffset();
                                    } else if (!currentAiMessageId) {
                                        // 第一个AI消息
                                        aiMessageDiv.id = savedMessage.id;
                                        aiMessageStates.set(savedMessage.id, currentMessageState);
                                    }

                                    currentAiMessageId = savedMessage.id;
                                    
                                    // 更新当前消息容器中的工具调用框的aiMessageId，并启用按钮
                                    const toolCallDisplays = currentMessageState.contentDiv.querySelectorAll('.tool-call-display');
                                    toolCallDisplays.forEach(display => {
                                        const button = display.querySelector('.tool-call-details-btn');
                                        if (display.dataset.aiMessageId === 'streaming' && button) {
                                            button.disabled = false;
                                        }
                                        display.dataset.aiMessageId = savedMessage.id; 
                                    });
                                    
                                    // 将AI消息（包含additional_kwargs）存入本地
                                    if (conversations[conversationId]) {
                                        const existingAiMsgIndex = conversations[conversationId].messages.findIndex(m => m.id === savedMessage.id);
                                        if (existingAiMsgIndex !== -1) {
                                            conversations[conversationId].messages[existingAiMsgIndex] = savedMessage;
                                        } else {
                                            conversations[conversationId].messages.push(savedMessage);
                                        }
                                    }
                                } else if (savedMessage.sender_type === 'tool') {
                                    if (conversations[conversationId]) {
                                        const existingToolMsgIndex = conversations[conversationId].messages.findIndex(m => m.id === savedMessage.id || (m.tool_call_id === savedMessage.tool_call_id && m.sender_type === 'tool'));
                                        if (existingToolMsgIndex !== -1) {
                                            conversations[conversationId].messages[existingToolMsgIndex] = savedMessage;
                                        } else {
                                            conversations[conversationId].messages.push(savedMessage);
                                        }
                                    }
                                }
                            };
                            processSingleSavedMessage(data);
                            break;
                            
                        case 'info':
                            break;
                            
                        default: 
                            console.warn('未知流消息类型:', type, data);
                    }
                },
                onError: (error) => {
                    console.error('流式响应错误:', error);
                    hideThinkingIndicator();
                    currentMessageState.contentDiv.innerHTML = `<div class="error-message" style="color: #f44336; background: #ffebee; padding: 8px; border-radius: 4px;">❌ 发送消息失败: ${error.message}</div>`;
                    updateSendButtonState(false);
                },
                onEnd: () => {
                    console.log('流式响应完成');
                    
                    hideThinkingIndicator();
                    
                    // 消息发送完成后，清空已上传的文件
                    if (uploadedFiles.length > 0) {
                        fileUploadManager.clearUploadedFiles();
                    }
                    
                    currentStreamController = null;
                    updateSendButtonState(false);
                    
                    DOM.chatContainer.scrollTop = DOM.chatContainer.scrollHeight;
                }
            });
        } catch (error) {
            console.error('发送消息API调用失败:', error);
            hideThinkingIndicator();
            currentMessageState.contentDiv.innerHTML = `<div class="error-message" style="color: #f44336; background: #ffebee; padding: 8px; border-radius: 4px;">❌ 发送消息失败: ${error.message}</div>`;
            currentStreamController = null;
            updateSendButtonState(false);
        }
    }

    function handleSendMessage() {
        const text = DOM.messageInput.value.trim();
        if (text === '') return;
        if (!currentConversationId || !conversations[currentConversationId]) {
            alert("请先选择或创建一个对话！");
            return;
        }
        if (DOM.sendButton.disabled && DOM.sendButton.textContent !== '停止') return;

        sendMessage(currentConversationId, text);
    }

    function handleStopResponse() {
        if (currentStreamController) {
            console.log('用户手动停止响应');
            const lastBotMessage = DOM.chatArea.querySelector('.ai-message:last-child');
            if (lastBotMessage) {
                // 清理各种指示器
                lastBotMessage.querySelectorAll('.thinking-indicator, .tool-call-indicator, .error-message, .error-stream-message, .info-message, .tool-result').forEach(el => el.remove());
                
                // 添加停止指示器
                let stopIndicator = lastBotMessage.querySelector('.stop-indicator');
                if (!stopIndicator) {
                    stopIndicator = document.createElement('div');
                    stopIndicator.className = 'stop-indicator';
                    const contentArea = lastBotMessage.querySelector('.message-content') || lastBotMessage;
                    contentArea.insertBefore(stopIndicator, contentArea.firstChild);
                }
                stopIndicator.innerHTML = '🛑 响应已手动停止';
                stopIndicator.style.cssText = `background: #fff3e0; border-left: 4px solid #ff9800; padding: 8px 12px; margin: 4px 0; border-radius: 4px; font-size: 0.9em; color: #f57c00;`;
            }
            currentStreamController.abort();
        }
    }

    // --- 事件监听器 ---
    DOM.newChatButton.addEventListener('click', handleNewConversation);
    DOM.sidebarToggle.addEventListener('click', () => {
        toggleSidebar();

        requestAnimationFrame(() => {
            if (DOM.mainHorizontalWrapper && DOM.mainHorizontalWrapper.style.display !== 'none') {
                const dataViewIsOpen = DOM.dataViewContainer &&
                    DOM.dataViewContainer.offsetWidth > 0 &&
                    DOM.dataViewContainer.style.width !== '0px';

                if (dataViewIsOpen) {
                    if (DOM.chatInterfaceWrapper && DOM.dataViewContainer && DOM.resizer && DOM.dataViewContainer.style.width.includes('%')) {
                        const currentDataViewPct = DOM.dataViewContainer.style.width;
                        DOM.chatInterfaceWrapper.style.width = `calc(100% - ${currentDataViewPct} - ${resizerConstants.RESIZER_WIDTH}px)`;
                    }

                } else {
                    if (DOM.chatInterfaceWrapper) {
                        DOM.chatInterfaceWrapper.style.width = '100%';
                    }
                }
            }
        });
    });

    DOM.sendButton.addEventListener('click', () => {
        if (DOM.sendButton.textContent === '停止') {
            handleStopResponse();
        } else {
            handleSendMessage();
        }
    });

    DOM.messageInput.addEventListener('keypress', (event) => {
        if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault();
            if (DOM.sendButton.textContent === '停止') {
                handleStopResponse();
            } else {
                handleSendMessage();
            }
        }
    });

    // 动态调整textarea大小
    DOM.messageInput.addEventListener('input', () => {
        autoResizeTextarea(DOM.messageInput);
    });

    window.addEventListener('hashchange', () => {
        routeHandler(conversations, activateConversation, () => localStorage.getItem('currentConversationId'));
    });
    
    window.addEventListener('beforeunload', () => {
        if (currentStreamController) {
            currentStreamController.abort();
        }
    });

    // --- 初始化 ---
    async function initializeApp() {
        LoadingBar.start();
        DOM.messageInput.disabled = true;
        DOM.sendButton.disabled = true;
        initializeSidebarState();

        if (DOM.messageInput.tagName.toLowerCase() === 'textarea') {
            DOM.messageInput.rows = 1;
            autoResizeTextarea(DOM.messageInput);
        }

        try {
            const isAuthenticated = await ensureAuthenticated();
            if (!isAuthenticated) {
                DOM.chatArea.innerHTML = '<p style="color:red; text-align:center; padding: 20px;">认证失败，无法加载应用。</p>';
                if (DOM.messageInput.tagName.toLowerCase() === 'textarea') {
                    DOM.messageInput.style.height = 'auto';
                    DOM.messageInput.style.overflowY = 'hidden';
                }
                LoadingBar.finish(); 
                return;
            }

            conversations = await ConversationService.loadConversationsFromAPI(REVIEW_SESSION_ID);
            ChatView.renderConversationHistoryList(conversations, currentConversationId, handleDeleteConversation, handleEditConversation);

            
            routeHandler(conversations, activateConversation, () => localStorage.getItem('currentConversationId'));

            DOM.messageInput.disabled = false;
            DOM.sendButton.disabled = false;

            // 输入框启用后，再次调用以正确设置高度
            if (DOM.messageInput.tagName.toLowerCase() === 'textarea') {
                autoResizeTextarea(DOM.messageInput);
            }

            if (currentConversationId) {
                DOM.messageInput.focus();
            }

            console.log('应用初始化完成');

            LoadingBar.finish();
        } catch (error) {
            console.error('应用初始化失败:', error);
            alert('应用初始化失败: ' + error.message);
            DOM.chatArea.innerHTML = `<p style="color:red; text-align:center; padding: 20px;">应用初始化失败: ${error.message}</p>`;
            if (DOM.messageInput.tagName.toLowerCase() === 'textarea') {
                DOM.messageInput.style.height = 'auto';
                DOM.messageInput.style.overflowY = 'hidden';
            }
            LoadingBar.finish();
        }
    }

    initializeApp();
});