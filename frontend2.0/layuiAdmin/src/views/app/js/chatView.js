import * as DOM from './domElements.js';
import { toolCallRenderer } from './ToolCallRenderer.js';

function createDeleteButton(conversationId, deleteCallback) {
    const deleteBtn = document.createElement('img');
    deleteBtn.src = '../../../../assets/images/x.png';
    deleteBtn.alt = '删除对话';
    deleteBtn.classList.add('delete-conversation-btn');
    deleteBtn.dataset.conversationId = conversationId;
    deleteBtn.addEventListener('click', async (e) => {
        e.stopPropagation();
        // TODO: 确认删除对话
        if (deleteCallback) {
            await deleteCallback(conversationId);
        }
    });
    return deleteBtn;
}

function createEditButton(conversationId, editCallback) {
    const editBtn = document.createElement('img');
    editBtn.src = '../../../../assets/images/edit.png';
    editBtn.alt = '编辑标题';
    editBtn.classList.add('edit-conversation-btn');
    editBtn.dataset.conversationId = conversationId;
    editBtn.addEventListener('click', async (e) => {
        e.stopPropagation();
        if (editCallback) {
            await editCallback(conversationId);
        }
    });
    return editBtn;
}

export function renderConversationHistoryList(conversationsData, currentConversationId, deleteConversationCallback, editConversationCallback) {
    DOM.conversationList.innerHTML = '';
    Object.keys(conversationsData).forEach(convId => {
        const conversation = conversationsData[convId];
        const listItem = document.createElement('li');
        listItem.style.position = 'relative';

        const link = document.createElement('a');
        link.href = `#chat/${convId}`;
        link.textContent = conversation.title || "新对话";
        link.dataset.conversationId = convId;

        if (convId === currentConversationId) {
            listItem.classList.add('active');
        }

        listItem.addEventListener('click', (e) => {
            if (e.target.classList.contains('delete-conversation-btn') || e.target.parentElement.classList.contains('delete-conversation-btn') ||
                e.target.classList.contains('edit-conversation-btn') || e.target.parentElement.classList.contains('edit-conversation-btn')) {
                return;
            }
            e.preventDefault();
            window.location.hash = `#chat/${convId}`;
        });

        const editBtn = createEditButton(convId, editConversationCallback);
        const deleteBtn = createDeleteButton(convId, deleteConversationCallback);
        listItem.appendChild(link);
        listItem.appendChild(editBtn);
        listItem.appendChild(deleteBtn);
        DOM.conversationList.appendChild(listItem);
    });
}

export function updateDisplayedConversationTitle(currentConversationId, conversationsData) {
    if (currentConversationId && conversationsData[currentConversationId]) {
        DOM.conversationTitle.textContent = conversationsData[currentConversationId].title || "新对话";
    } else {
        DOM.conversationTitle.textContent = "";
    }
}

// 统一的消息渲染函数
function renderMessage(message, onDetailsClick) {
    if (message.sender_type === 'user') {
        return renderUserMessage(message);
    } else if (message.sender_type === 'ai') {
        return renderAIMessage(message, onDetailsClick);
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

function renderAIMessage(message, onDetailsClick) {
    const messageDiv = document.createElement('div');
    messageDiv.classList.add('message', 'ai-message');
    messageDiv.id = message.id;
    
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    messageDiv.appendChild(contentDiv);
    
    // 使用工具调用渲染器处理AI消息内容
    toolCallRenderer.renderStaticToolCall(
        contentDiv, 
        message.content, 
        message.id, 
        onDetailsClick
    );
    
    return messageDiv;
}

export function renderMessagesArea(currentConversationId, conversationsData, reviewSessionId, onDetailsClick) {
    DOM.chatArea.innerHTML = '';
    if (currentConversationId && conversationsData[currentConversationId] && conversationsData[currentConversationId].messages) {
        conversationsData[currentConversationId].messages.forEach(message => {
            const messageElement = renderMessage(message, onDetailsClick);
            if (messageElement) {
                DOM.chatArea.appendChild(messageElement);
            }
        });
        
        // 滚动到底部
        setTimeout(() => {
            DOM.chatContainer.scrollTop = DOM.chatContainer.scrollHeight;
        }, 100);
        
        DOM.messageInput.disabled = false;
        DOM.sendButton.disabled = false;
    } else {
        // TODO:更好看的默认欢迎界面
        const welcomeMessageDiv = document.createElement('div');
        welcomeMessageDiv.innerHTML = `
            <div style="
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                text-align: center;
                color: #777;
                padding: 2rem;
                width: 80%;
                max-width: 500px;
            ">
                <h1>欢迎使用大庆油田智慧审查</h1>
                <p>请上传依据文件后在侧边栏创建新对话</p>
                <p>当前审查会话ID: ${reviewSessionId}</p>
            </div>
        `;
        DOM.chatArea.appendChild(welcomeMessageDiv);
        DOM.messageInput.disabled = true;
        DOM.sendButton.disabled = true;
    }
}

export function highlightActiveConversation(conversationId) {
    document.querySelectorAll('#conversation-list li').forEach(li => {
        const link = li.querySelector('a');
        if (link && link.dataset.conversationId === conversationId) {
            li.classList.add('active');
        } else {
            li.classList.remove('active');
        }
    });
     if (!conversationId) { 
        document.querySelectorAll('#conversation-list li.active').forEach(li => li.classList.remove('active'));
    }
}