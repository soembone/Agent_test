export function handleRouteChange(conversations, activateConversationCallback, getStoredCurrentConversationId) {
    const hash = window.location.hash;
    console.log("路由变化:", hash);

    const activate = (id) => {
        if (activateConversationCallback) activateConversationCallback(id);
    };

    if (hash.startsWith('#chat/')) {
        const conversationIdFromHash = hash.substring('#chat/'.length);
        if (Object.keys(conversations).length > 0) { 
            if (conversations[conversationIdFromHash]) {
                activate(conversationIdFromHash);
            } else {
                console.warn(`路由中的对话ID ${conversationIdFromHash} 未在对话列表中找到。`);
                const lastConversationId = getStoredCurrentConversationId ? getStoredCurrentConversationId() : null;
                if (lastConversationId && lastConversationId !== "null" && conversations[lastConversationId]) {
                    window.location.hash = `#chat/${lastConversationId}`;
                } else if (Object.keys(conversations).length > 0) {
                    const firstConversationId = Object.keys(conversations)[0];
                    window.location.hash = `#chat/${firstConversationId}`;
                } else {
                    activate(null); 
                }
            }
        } else if (!conversationIdFromHash) { // 没有指定对话ID
             activate(null);
        }
    } else if (hash === '') { 
        // 当hash为空时进行默认路由处理
        const lastConversationId = getStoredCurrentConversationId ? getStoredCurrentConversationId() : null;
        if (lastConversationId && lastConversationId !== "null" && conversations[lastConversationId]) {
            window.location.hash = `#chat/${lastConversationId}`;
        } else if (Object.keys(conversations).length > 0) {
            const firstConversationId = Object.keys(conversations)[0];
            window.location.hash = `#chat/${firstConversationId}`;
        } else {
            activate(null); 
        }
    }
}