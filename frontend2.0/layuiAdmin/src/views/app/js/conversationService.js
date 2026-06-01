import ApiClient from '../../../../../assets/js/api.js';

export async function loadConversationsFromAPI(reviewSessionId) {
    try {
        const conversationList = await ApiClient.getConversationsMenu(reviewSessionId);
        console.log('获取到的对话列表:', conversationList);
        const newConversationsData = {};
        if (Array.isArray(conversationList)) {
            conversationList.forEach(conv => {
                newConversationsData[conv.id] = {
                    title: conv.title
                };
            });
        } else {
            console.warn('从API获取的对话列表格式不正确:', conversationList);
        }
        return newConversationsData;
    } catch (error) {
        console.error('加载对话列表失败:', error);
        alert('加载对话列表失败: ' + error.message);
        return {}; // 返回空对象表示加载失败
    }
}

export async function loadConversationHistoryAPI(conversationId) {
    try {
        const historyMessages = await ApiClient.getConversationHistory(conversationId);
        console.log(`获取对话 ${conversationId} 的历史:`, historyMessages);
        if (Array.isArray(historyMessages)) {
            return historyMessages.map(msg => ({
                id: msg.id,
                sender_type: msg.sender_type, 
                content: msg.content,
                tool_call_id: msg.tool_call_id,
                tool_name: msg.tool_name,
                tool_arguments: msg.tool_arguments,
                sequence_number: msg.sequence_number,
                timestamp: msg.timestamp,
                additional_kwargs: msg.additional_kwargs
            }));
        }
        console.warn(`对话 ${conversationId} 的历史记录格式不正确:`, historyMessages);
        return [];
    } catch (error) {
        console.error('加载对话历史失败:', error);
        alert('加载对话历史失败: ' + error.message);
        return [];
    }
}

export async function createNewConversationAPI(reviewSessionId, title = "新对话") {
    try {
        const newConversation = await ApiClient.createConversation(reviewSessionId, { title });
        console.log('创建新对话成功:', newConversation);
        return newConversation;
    } catch (error) {
        console.error('创建对话失败:', error);
        alert('创建对话失败: ' + error.message);
        throw error; // 重新抛出错误以便调用者处理
    }
}

export async function updateConversationTitleAPI(conversationId, newTitle) {
    try {
        const updatedConversation = await ApiClient.updateConversation(conversationId, { title: newTitle });
        console.log(`对话 ${conversationId} 标题更新成功:`, updatedConversation);
        return updatedConversation;
    } catch (error) {
        console.error(`更新对话 ${conversationId} 标题失败:`, error);
        alert(`更新对话标题失败: ${error.message || '未知错误'}`);
        throw error;
    }
}

export async function deleteConversationAPI(conversationId) {
    try {
        await ApiClient.deleteConversation(conversationId);
        console.log(`对话 ${conversationId} 已成功删除 (API)`);
    } catch (error) {
        console.error(`删除对话 ${conversationId} 失败:`, error);
        alert(`删除对话失败: ${error.message || '未知错误'}`);
        throw error; // 重新抛出错误以便调用者处理
    }
}