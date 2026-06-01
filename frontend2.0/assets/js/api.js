import { API_BASE_URL, FALLBACK_API_BASE_URL, getToken, IS_NGROK, NGROK_SKIP_BROWSER_WARNING } from './config.js';

function buildRequestUrls(endpoint) {
    const urls = [`${API_BASE_URL}${endpoint}`];
    if (FALLBACK_API_BASE_URL && FALLBACK_API_BASE_URL !== API_BASE_URL) {
        urls.push(`${FALLBACK_API_BASE_URL}${endpoint}`);
    }
    return urls;
}

function shouldRetryResponse(response) {
    const contentType = response.headers.get('content-type') || '';
    return response.status === 404 || response.status === 405 || contentType.includes('text/html');
}

/**
 * 通用请求处理函数
 * @param {string} endpoint - API端点路径
 * @param {object} options - fetch API的配置选项
 * @param {boolean} [isFormData=false] - 指示body是否为FormData
 * @param {boolean} [isDownload=false] - 指示是否为文件下载请求
 * @param {boolean} [isStream=false] - 指示是否为SSE流式请求
 * @param {boolean} [needOrigin=false] - 指示是否要返回原始Response对象
 * @returns {Promise<any>} - 返回处理后的数据或原始Response对象
 */
async function _request(endpoint, options = {}, isFormData = false, isDownload = false, isStream = false, needOrigin = false) {
    const token = getToken();
    const headers = { ...options.headers };

    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    if (IS_NGROK) {
        headers['ngrok-skip-browser-warning'] = NGROK_SKIP_BROWSER_WARNING;
    }


    if (isStream) {
        headers['Accept'] = 'text/event-stream';
        headers['Cache-Control'] = 'no-cache';
    }

    if (!isFormData && options.body && typeof options.body === 'object') {
        headers['Content-Type'] = 'application/json';
        options.body = JSON.stringify(options.body);
    }

    const config = {
        ...options,
        headers,
    };

    const requestUrls = buildRequestUrls(endpoint);
    let lastError;

    for (let index = 0; index < requestUrls.length; index += 1) {
        const requestUrl = requestUrls[index];
        const canRetry = index < requestUrls.length - 1;

        try {
            const response = await fetch(requestUrl, config);

            if (isDownload) {
                if (!response.ok) {
                    if (canRetry && shouldRetryResponse(response)) {
                        continue;
                    }
                    let errorData;
                    try {
                        errorData = await response.json();
                    } catch (e) {
                        errorData = { msg: `下载失败: ${response.statusText}` };
                    }
                    const error = new Error(errorData.msg || errorData.detail || `HTTP error! status: ${response.status}`);
                    error.response = response;
                    error.data = errorData;
                    throw error;
                }
                return response;
            }

            if (isStream) {
                if (!response.ok) {
                    if (canRetry && shouldRetryResponse(response)) {
                        continue;
                    }
                    let errorData;
                    try {
                        errorData = await response.json();
                    } catch (e) {
                        errorData = { msg: `流请求失败: ${response.statusText}` };
                    }
                    const error = new Error(errorData.detail || errorData.msg || `HTTP error! status: ${response.status}`);
                    error.response = response;
                    error.data = errorData;
                    throw error;
                }
                return response;
            }

            let responseData;
            try {
                responseData = await response.json();
            } catch (parseError) {
                if (canRetry) {
                    continue;
                }
                throw new Error(`响应解析失败: ${response.status} ${response.statusText}`);
            }

            if (!response.ok) {
                if (canRetry && shouldRetryResponse(response)) {
                    continue;
                }
                const error = new Error(responseData.detail || responseData.msg || `HTTP error! status: ${response.status}`);
                error.response = response;
                error.data = responseData;
                throw error;
            }

            if (responseData.code !== 0 && responseData.code !== undefined) {
                const error = new Error(responseData.msg || 'API业务逻辑错误');
                error.data = responseData;
                throw error;
            }

            if (needOrigin) {
                return responseData;
            }
            return responseData.data;
        } catch (error) {
            lastError = error;
            const isNetworkError = error instanceof TypeError;
            if (canRetry && isNetworkError) {
                console.warn(`API请求失败，正在尝试备用地址: ${requestUrl}`);
                continue;
            }
            break;
        }
    }

    console.error(`API请求错误 [${options.method || 'GET'} ${endpoint}]:`, lastError);
    throw lastError;
}

const ApiClient = {
    // 用户认证
    login: (username, password) => {
        const formData = new FormData();
        formData.append('username', username);
        formData.append('password', password);
        return _request('/auth/login', { method: 'POST', body: formData }, true);
    },
    register: (userData) => _request('/auth/register', { method: 'POST', body: userData }),
    getCurrentUser: () => _request('/auth/me', { method: 'GET' }),
    resetPassword: (newPassword) => _request('/auth/reset', { method: 'PUT', body: { new_password: newPassword } }),

    // 报告生成AI
    /**
     * 生成专项监督工作报告
     * @param {number} reviewSessionId - 审查会话ID
     * @param {string} [additionalContext] - 补充上下文信息
     * @returns {Promise<object>} - 返回报告生成结果，含json与markdown格式
     */
    generateSupervisionReport: (reviewSessionId, additionalContext = "") => 
        _request('/report/generate', { 
            method: 'POST', 
            body: { 
                review_session_id: reviewSessionId, 
                additional_context: additionalContext 
            } 
        }),

    /**
     * 生成多个会话的汇总报告
     */
    generateSummaryReport: (reviewSessionIds, title = "综合监督工作报告") => 
        _request('/report/summary', { 
            method: 'POST', 
            body: { 
                review_session_ids: reviewSessionIds, 
                title: title 
            } 
        }),

    //获取报告模板信息
    getReportTemplate: () => _request('/report/template', { method: 'GET' }),

    
    // 审查计划AI
    /**
     * 通过审查会话ID获取当前的审查计划
     * @param {number} reviewSessionId - 审查会话ID
     * @returns {Promise<object>} - 返回审查计划数据
     */
    getAuditPlan: (reviewSessionId) => 
        _request(`/audit_planner/${reviewSessionId}`, { method: 'GET' }),

    /**
     * 为指定审查会话创建审查计划
     * @param {number} reviewSessionId - 审查会话ID
     * @returns {Promise<object>} - 返回创建的审查计划数据
     */
    createAuditPlan: (reviewSessionId) => 
        _request(`/audit_planner/${reviewSessionId}/create`, { 
            method: 'POST'
        }),

    /**
     * 获取审查进度信息
     * @param {number} reviewSessionId - 审查会话ID
     * @returns {Promise<object>} - 返回审查进度信息
     */
    getAuditProgress: (reviewSessionId) => 
        _request(`/audit_planner/${reviewSessionId}/progress`, { method: 'GET' }),    

    /**
     * 获取指定审查会话的设置向导内容
     * @param {number} reviewSessionId - 审查会话ID
     * @returns {Promise<object>} - 返回设置向导信息
     */
    getReviewSessionSetting: (reviewSessionId) => _request(`/review_sessions/${reviewSessionId}/setting`, { method: 'GET' }),
    
    /**
     * 更新指定审查会话的设置向导
     * @param {number} reviewSessionId - 审查会话ID
     * @param {object} settingsData - 设置向导数据
     * @param {string} [settingsData.project_name] - 项目名称
     * @param {string} [settingsData.date_start] - 开始日期
     * @param {string} [settingsData.date_end] - 结束日期
     * @param {Array<string>} [settingsData.selected_files] - 选中的文件ID列表
     * @param {Array<string>} [settingsData.goods] - 商品类型列表
     * @param {Array<string>} [settingsData.source] - 采购来源列表
     * @param {Array<string>} [settingsData.condition] - 监督条件列表
     * @returns {Promise<object>} - 返回更新结果
     */
    updateReviewSessionSetting: (reviewSessionId, settingsData) => _request(`/review_sessions/${reviewSessionId}/setting`, { method: 'PUT', body: settingsData }),

    // 知识库管理
    /**
     * 上传文档到知识库
     * @param {FileList|Array<File>} files - 要上传的文件列表（支持多文件）
     * @returns {Promise<object>} - 返回上传的知识信息
     */
    uploadKnowledge: (files) => {
        const formData = new FormData();
        // 注意：如果 files 是 FileList 或数组，通常需要遍历添加，或者后端支持同名 key
        // 这里保持原有逻辑，仅修改 URL
        formData.append('files', files);
        return _request('/knowledge/', { method: 'POST', body: formData }, true);
    },

    /**
     * 获取所有知识列表（支持分页）
     * @param {number} [page=1] - 页码，从1开始
     * @param {number} [limit=10] - 每页数量
     * @returns {Promise<object>} - 返回知识列表和分页信息
     */
    getKnowledgeList: (page = 1, limit = 10) => _request(`/knowledge/?page=${page}&limit=${limit}`, { method: 'GET' }, false, false, false, true),

    /**
     * 获取知识详细信息
     * @param {string} knowledgeId - 知识ID
     * @returns {Promise<object>} - 返回知识详情
     */
    getKnowledgeDetail: (knowledgeId) => _request(`/knowledge/${knowledgeId}`, { method: 'GET' }),

    /**
     * 获取知识的所有片段
     * @param {string} knowledgeId - 知识ID
     * @param {number} [skip=0] - 跳过的数量
     * @param {number} [limit=100] - 限制返回的数量
     * @returns {Promise<Array>} - 返回知识片段列表
     */
    getKnowledgeChunks: (knowledgeId, skip = 0, limit = 100) =>
        _request(`/knowledge/${knowledgeId}/chunks?skip=${skip}&limit=${limit}`, { method: 'GET' }),

    /**
     * 基于语义相似度搜索知识片段（支持分页）
     * @param {string} query - 搜索查询（若为空传回整个列表）
     * @param {number} [page=1] - 页码，从1开始
     * @param {number} [limit=10] - 每页数量
     * @returns {Promise<object>} - 返回相似的知识片段和分页信息
     */
    searchChunkBySimilarity: (query = "", page = 1, limit = 10) =>
        _request(`/knowledge/search/similarity?query=${encodeURIComponent(query)}&page=${page}&limit=${limit}`, { method: 'GET' }, false, false, false, true),

    /**
     * 基于文本内容搜索知识（支持分页）
     * @param {string} query - 搜索查询（若为空传回整个列表）
     * @param {number} [page=1] - 页码，从1开始
     * @param {number} [limit=10] - 每页数量
     * @returns {Promise<object>} - 返回匹配的知识列表和分页信息
     */
    searchKnowledgeByContent: (query = "", page = 1, limit = 10) =>
        _request(`/knowledge/search/content?query=${encodeURIComponent(query)}&page=${page}&limit=${limit}`, { method: 'GET' }, false, false, false, true),

    /**
     * 基于语义相似度搜索知识文档，返回匹配度前10的chunk所关联的知识文档信息
     * @param {string} query - 语义搜索查询词
     * @returns {Promise<Array>} - 返回相关知识文档列表，每个文档包含所有匹配chunk_index
     */
    searchKnowledgeBySemantic: (query) => 
        _request(`/knowledge/search/semantic?query=${encodeURIComponent(query)}`, { method: 'GET' }),


    /**
     * 根据文件类型获取知识列表（支持分页）
     * @param {string} type - 文件类型 (pdf, docx, doc, txt, md, xlsx, xls)
     * @param {number} [page=1] - 页码，从1开始
     * @param {number} [limit=10] - 每页数量
     * @returns {Promise<object>} - 返回指定类型的知识列表和分页信息
     */
    getKnowledgeByType: (type, page = 1, limit = 10) =>
        _request(`/knowledge/search/type?type=${type}&page=${page}&limit=${limit}`, { method: 'GET' }, false, false, false, true),

    /**
     * 预览知识文档并高亮指定的文档块
     * @param {string} knowledgeId - 知识库文档ID
     * @param {number|Array<number>} chunkIndices - 要高亮的文档块索引或索引数组
     * @returns {Promise<string>} - 返回HTML格式的文档预览内容，包含高亮的chunk
     */
    previewKnowledgeWithHighlightedChunk: (knowledgeId, chunkIndices, bestChunkIndex = null) => {
        let indicesParam;
        if (Array.isArray(chunkIndices)) {
            indicesParam = chunkIndices.join(',');
        } else {
            indicesParam = String(chunkIndices);
        }
        
        let queryParams = `chunk_indices=${encodeURIComponent(indicesParam)}`;
        if (bestChunkIndex !== null && bestChunkIndex !== undefined) {
            queryParams += `&best_chunk_index=${encodeURIComponent(bestChunkIndex)}`;
        }
        
        return _request(`/knowledge/preview/${knowledgeId}/chunks?${queryParams}`, { method: 'GET' });
    },

    deleteKnowledge: (knowledgeId) => _request(`/knowledge/${knowledgeId}`, { method: 'DELETE' }),
    getKnowledgeStats: () => _request('/knowledge/stats/all', { method: 'GET' }),
    previewKnowledgeDocument: (knowledgeId) => _request(`/knowledge/preview/${knowledgeId}`, { method: 'GET' }),
    downloadKnowledgeDocument: (knowledgeId) => _request(`/knowledge/download/${knowledgeId}`, { method: 'GET' }, false, true),

    // 审查会话
    createReviewSession: (sessionData) => _request('/review_sessions/', { method: 'POST', body: sessionData }),
    getReviewSessions: (page = 1, limit = 10) => _request(`/review_sessions/?page=${page}&limit=${limit}`, { method: 'GET' }),
    getReviewSessionDetails: (sessionId) => _request(`/review_sessions/${sessionId}`, { method: 'GET' }),
    updateReviewSession: (sessionId, sessionData) => _request(`/review_sessions/${sessionId}`, { method: 'PUT', body: sessionData }),
    deleteReviewSession: (sessionId) => _request(`/review_sessions/${sessionId}`, { method: 'DELETE' }),

    // 文件
    uploadRegulationDocument: (reviewSessionId, file) => {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('review_session_id', reviewSessionId);
        return _request('/files/regulations', { method: 'POST', body: formData }, true);
    },
    uploadDatasetFile: (reviewSessionId, file) => {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('review_session_id', reviewSessionId);
        return _request('/files/datasets', { method: 'POST', body: formData }, true);
    },

    // 查询后台任务状态
    getTaskStatus: (taskId) => _request(`/files/tasks/${taskId}/status`, { method: 'GET' }),

    listRegulationDocuments: (reviewSessionId, skip = 0, limit = 100) => _request(`/files/regulations?review_session_id=${reviewSessionId}&skip=${skip}&limit=${limit}`, { method: 'GET' }),
    listDatasetFiles: (reviewSessionId, skip = 0, limit = 100) => _request(`/files/review_sessions/${reviewSessionId}/datasets?skip=${skip}&limit=${limit}`, { method: 'GET' }),

    downloadRegulationDocument: (fileId) => _request(`/files/download/regulations/${fileId}`, { method: 'GET' }, false, true),
    downloadDatasetFile: (fileId) => _request(`/files/download/datasets/${fileId}`, { method: 'GET' }, false, true),

    deleteRegulationDocument: (fileId) => _request(`/files/regulations/${fileId}`, { method: 'DELETE' }),
    deleteDatasetFile: (fileId) => _request(`/files/datasets/${fileId}`, { method: 'DELETE' }),

    previewDatasetFile: (fileId) => _request(`/files/preview/datasets/${fileId}`, { method: 'GET' }),
    previewRegulationDocument: (fileId) => _request(`/files/preview/regulations/${fileId}`, { method: 'GET' }),

    getRegulationDocumentSummary: (fileId) => _request(`/files/summary/regulations/${fileId}`, { method: 'GET' }),
    // 文件处理相关辅助方法
    /**
     * 轮询查询任务状态直到完成
     * @param {string} taskId - 任务ID
     * @param {function} onProgress - 进度回调函数，参数为任务状态对象
     * @param {number} pollInterval - 轮询间隔(毫秒)，默认1000ms
     * @param {number} maxAttempts - 最大轮询次数，默认300次(5分钟)
     * @returns {Promise<object>} - 完成的任务状态
     */
    pollTaskStatus: async function (taskId, onProgress = null, pollInterval = 1000, maxAttempts = 300) {
        let attempts = 0;

        while (attempts < maxAttempts) {
            try {
                const taskStatus = await this.getTaskStatus(taskId);

                if (onProgress) {
                    onProgress(taskStatus);
                }

                if (taskStatus.status === 'completed') {
                    return taskStatus;
                } else if (taskStatus.status === 'failed') {
                    throw new Error(taskStatus.error || '任务处理失败');
                }

                await new Promise(resolve => setTimeout(resolve, pollInterval));
                attempts++;

            } catch (error) {
                console.error('轮询任务状态错误:', error);
                throw error;
            }
        }

        throw new Error('任务处理超时');
    },

    /**
     * 上传文件并等待处理完成
     * @param {string} type - 文件类型 'regulation' 或 'dataset'
     * @param {number} reviewSessionId - 审查会话ID
     * @param {File} file - 文件对象
     * @param {function} onProgress - 进度回调函数
     * @returns {Promise<object>} - 包含上传响应和最终任务状态的对象
     */
    uploadFileAndWaitForCompletion: async function (type, reviewSessionId, file, onProgress = null) {
        // 上传文件
        let uploadResponse;
        if (type === 'regulation') {
            uploadResponse = await this.uploadRegulationDocument(reviewSessionId, file);
        } else if (type === 'dataset') {
            uploadResponse = await this.uploadDatasetFile(reviewSessionId, file);
        } else {
            throw new Error('不支持的文件类型');
        }

        if (!uploadResponse.task_id) {
            throw new Error('上传响应中缺少任务ID');
        }

        // 轮询任务状态
        const finalTaskStatus = await this.pollTaskStatus(
            uploadResponse.task_id,
            onProgress
        );

        return {
            uploadResponse,
            taskStatus: finalTaskStatus
        };
    },

    // 风险
    createRiskItem: (reviewSessionId, riskData) => _request('/risks/', { method: 'POST', body: { ...riskData, review_session_id: reviewSessionId } }),
    getRiskItems: (reviewSessionId, skip = 0, limit = 100) => _request(`/risks/?review_session_id=${reviewSessionId}&skip=${skip}&limit=${limit}`, { method: 'GET' }),
    updateRiskItem: (reviewSessionId, riskItemId, riskData) => _request(`/risks/${riskItemId}`, { method: 'PUT', body: riskData }),
    deleteRiskItem: (reviewSessionId, riskItemId) => _request(`/risks/${riskItemId}`, { method: 'DELETE' }),
    getRiskItemStats: (reviewSessionId) => _request(`/risks/stats?review_session_id=${reviewSessionId}`, { method: 'GET' }),

    // 对话
    createConversation: (reviewSessionId, conversationData) => _request('/conversations/', { method: 'POST', body: { ...conversationData, review_session_id: reviewSessionId } }),
    getConversationsMenu: (reviewSessionId) => _request(`/conversations/menu?review_session_id=${reviewSessionId}`, { method: 'GET' }),
    listConversations: (reviewSessionId) => _request(`/conversations/?review_session_id=${reviewSessionId}`, { method: 'GET' }),
    getConversationHistory: (conversationId, skip = 1, limit = 100) => _request(`/conversations/${conversationId}/history/?skip=${skip}&limit=${limit}`, { method: 'GET' }),
    updateConversation: (conversationId, conversationData) => _request(`/conversations/${conversationId}/`, { method: 'PUT', body: conversationData }),
    deleteConversation: (conversationId) => _request(`/conversations/${conversationId}/`, { method: 'DELETE' }),

    /**
     * 向对话发送用户查询，并通过回调处理服务器发送事件（SSE）流式传输响应。
     * @param {string} conversationId - 对话ID
     * @param {string} query - 用户查询内容
     * @param {object} [callbacks={}] - 回调函数对象
     * @param {function(object): void} [callbacks.onMessage] - 当接收到消息时调用，参数为解析后的JSON事件对象 {type: string, data: any}
     * @param {function(Error): void} [callbacks.onError] - 当发生错误时调用 (包括网络错误和JSON解析错误)
     * @param {function(): void} [callbacks.onOpen] - 当流连接成功打开时调用
     * @param {function(): void} [callbacks.onEnd] - 当流结束时调用（无论成功或失败）
     */
    streamConversationResponse: async function (conversationId, query, callbacks = {}) {
        const { onMessage, onError, onOpen, onEnd } = callbacks;
        const endpoint = `/conversations/${conversationId}/query/`;
        const options = { method: 'POST', body: { query } };
        let reader;
        let buffer = '';
        const decoder = new TextDecoder(); // 默认为UTF-8
        let controller = {
            abort: () => {
                if (reader) {
                    console.log('Aborting stream reader.');
                    reader.cancel().catch(e => console.warn("Error cancelling reader:", e));
                }
            }
        };

        (async () => { // Wrap the streaming logic in an async IIFE
            try {
                const response = await _request(endpoint, options, false, false, true); // isStream = true

                if (onOpen) {
                    try { onOpen(); } catch (e) { console.error("Error in onOpen callback:", e); }
                }

                reader = response.body.getReader();

                while (true) {
                    let readResult;
                    try {
                        readResult = await reader.read();
                    } catch (e) {
                        console.warn("Error reading from stream (possibly due to cancellation):", e);
                        if (onError) {
                            try { onError(e); } catch (e_cb) { console.error("Error in onError callback:", e_cb); }
                        }
                        break;
                    }
                    const { done, value } = readResult;

                    if (done) {
                        if (buffer.trim() !== "") {
                            if (buffer.startsWith('data: ')) {
                                const jsonData = buffer.substring('data: '.length);
                                try {
                                    const eventData = JSON.parse(jsonData);
                                    if (onMessage) {
                                        try { onMessage(eventData); } catch (e) { console.error("Error in onMessage callback:", e); }
                                    }
                                } catch (e) {
                                    console.warn("Could not parse final buffered data as JSON:", jsonData, e);
                                    if (onError) {
                                        try { onError(new Error(`Malformed final data: ${e.message}`)); } catch (e_cb) { console.error("Error in onError callback:", e_cb); }
                                    }
                                }
                            } else if (buffer.trim()) {
                                console.warn("Stream ended with non-empty, non-data buffer:", buffer);
                            }
                        }
                        break;
                    }

                    buffer += decoder.decode(value, { stream: true });
                    let eolIndex;
                    while ((eolIndex = buffer.indexOf('\n\n')) >= 0) {
                        const messageBlock = buffer.substring(0, eolIndex);
                        buffer = buffer.substring(eolIndex + 2);

                        if (messageBlock.startsWith('data: ')) {
                            const jsonData = messageBlock.substring('data: '.length);
                            try {
                                const eventData = JSON.parse(jsonData);
                                if (onMessage) {
                                    try { onMessage(eventData); } catch (e) { console.error("Error in onMessage callback:", e); }
                                }
                            } catch (e) {
                                console.error("Error parsing SSE event JSON:", e, jsonData);
                                if (onError) {
                                    try { onError(new Error(`JSON parse error: ${e.message}`)); } catch (e_cb) { console.error("Error in onError callback:", e_cb); }
                                }
                            }
                        }
                    }
                }
            } catch (error) {
                if (onError) {
                    try { onError(error); } catch (e_cb) { console.error("Error in onError callback:", e_cb); }
                } else {
                    console.error("SSE stream error (no onError handler provided):", error);
                }
            } finally {
                if (onEnd) {
                    try { onEnd(); } catch (e) { console.error("Error in onEnd callback:", e); }
                }
                reader = null;
            }
        })();

        return controller;
    },

    // === LangGraph 审查工作流相关 API ===
    
    /**
     * 启动审查工作流
     * @param {number} reviewSessionId - 审查会话ID
     * @param {Object} options - 启动选项
     * @param {boolean} options.resumeFromCheckpoint - 是否从检查点恢复
     * @param {string} options.checkpointId - 检查点ID（可选）
     * @param {Function} onMessage - 消息回调函数
     * @param {Function} onError - 错误回调函数
     * @param {Function} onEnd - 结束回调函数
     * @returns {Object} 返回包含abort方法的控制器
     */
    startAuditWorkflow: async function (reviewSessionId, options = {}, onMessage, onError, onEnd) {
        const { resumeFromCheckpoint = false, checkpointId = null } = options;
        const endpoint = `/langgraph_audit/start/${reviewSessionId}/`;
        const requestOptions = { 
            method: 'POST', 
            body: {
                resume_from_checkpoint: resumeFromCheckpoint,
                checkpoint_id: checkpointId
            }
        };
        
        let reader;
        let buffer = '';
        const decoder = new TextDecoder(); // 默认为UTF-8
        let controller = {
            abort: () => {
                if (reader) {
                    console.log('Aborting audit workflow stream reader.');
                    reader.cancel().catch(e => console.warn("Error cancelling audit workflow reader:", e));
                }
            }
        };

        (async () => { 
            try {
                const response = await _request(endpoint, requestOptions, false, false, true); // isStream = true

                if (!response || !response.body) {
                    throw new Error('无效的流式响应');
                }

                reader = response.body.getReader();

                while (true) {
                    let readResult;
                    try {
                        readResult = await reader.read();
                    } catch (e) {
                        console.warn("Error reading from audit workflow stream (possibly due to cancellation):", e);
                        if (onError) {
                            try { onError(e); } catch (e_cb) { console.error("Error in onError callback:", e_cb); }
                        }
                        break;
                    }
                    const { done, value } = readResult;

                    if (done) {
                        // 处理结束时的剩余缓冲区内容
                        if (buffer.trim() !== "") {
                            if (buffer.startsWith('data: ')) {
                                const jsonData = buffer.substring('data: '.length);
                                try {
                                    const eventData = JSON.parse(jsonData);
                                    if (onMessage) {
                                        try { onMessage(eventData); } catch (e) { console.error("Error in onMessage callback:", e); }
                                    }
                                } catch (e) {
                                    console.warn("Could not parse final buffered audit workflow data as JSON:", jsonData, e);
                                    if (onError) {
                                        try { onError(new Error(`Malformed final data: ${e.message}`)); } catch (e_cb) { console.error("Error in onError callback:", e_cb); }
                                    }
                                }
                            } else if (buffer.trim()) {
                                console.warn("Audit workflow stream ended with non-empty, non-data buffer:", buffer);
                            }
                        }
                        break;
                    }

                    buffer += decoder.decode(value, { stream: true });
                    let eolIndex;
                    while ((eolIndex = buffer.indexOf('\n\n')) >= 0) {
                        const messageBlock = buffer.substring(0, eolIndex);
                        buffer = buffer.substring(eolIndex + 2);

                        if (messageBlock.startsWith('data: ')) {
                            const jsonData = messageBlock.substring('data: '.length);
                            try {
                                const eventData = JSON.parse(jsonData);
                                if (onMessage) {
                                    try { onMessage(eventData); } catch (e) { console.error("Error in onMessage callback:", e); }
                                }
                            } catch (e) {
                                console.error("Error parsing audit workflow SSE event JSON:", e, jsonData);
                                if (onError) {
                                    try { onError(new Error(`JSON parse error: ${e.message}`)); } catch (e_cb) { console.error("Error in onError callback:", e_cb); }
                                }
                            }
                        } else if (messageBlock.trim() === '') {
                            continue;
                        } else {
                            console.warn("Received non-data SSE message block:", messageBlock);
                        }
                    }
                }
            } catch (error) {
                console.error("Audit workflow SSE stream error:", error);
                if (onError) {
                    try { onError(error); } catch (e_cb) { console.error("Error in onError callback:", e_cb); }
                } else {
                    console.error("Audit workflow SSE stream error (no onError handler provided):", error);
                }
            } finally {
                if (onEnd) {
                    try { onEnd(); } catch (e) { console.error("Error in onEnd callback:", e); }
                }
                reader = null;
            }
        })();

        return controller;
    },

    /**
     * 获取工作流状态
     * @param {number} reviewSessionId - 审查会话ID
     * @returns {Promise} 工作流状态数据
     */
    getWorkflowState: (reviewSessionId) => {
        return _request(`/langgraph_audit/state/${reviewSessionId}/`);
    },

    /**
     * 获取工作流历史
     * @param {number} reviewSessionId - 审查会话ID
     * @param {number} limit - 限制条数
     * @returns {Promise} 工作流历史数据
     */
    getWorkflowHistory: (reviewSessionId, limit = 99) => {
        return _request(`/langgraph_audit/history/${reviewSessionId}/?limit=${limit}`);
    },

    /**
     * 控制工作流
     * @param {number} reviewSessionId - 审查会话ID
     * @param {string} action - 控制动作 ('reset')
     * @returns {Promise} 控制结果
     */
    controlWorkflow: (reviewSessionId, action) => {
        return _request(`/langgraph_audit/control/${reviewSessionId}/`, {
            method: 'POST',
            body: { action }
        });
    },

    /**
     * 智能图表生成
     * @param {number} reviewSessionId - 审查会话ID
     * @param {string} query - 用户查询
     * @returns {Promise} 图表数据
     */
    generateChart: (reviewSessionId, query) => {
        return _request('/smart_analysis/chart', {
            method: 'POST',
            body: { review_session_id: reviewSessionId, query }
        });
    },

    /**
     * 保存智能图表
     * @param {Object} data - 图表数据 {review_session_id, query, sql_query, echarts_option}
     * @returns {Promise} 保存结果
     */
    saveChart: (data) => _request('/smart_analysis/save', { method: 'POST', body: data }),

    /**
     * 获取已保存的智能图表列表
     * @param {number} reviewSessionId - 审查会话ID
     * @param {number} skip - 跳过条数
     * @param {number} limit - 限制条数
     * @returns {Promise} 图表列表
     */
    getSavedCharts: (reviewSessionId, skip = 0, limit = 100) => _request(`/smart_analysis/list?review_session_id=${reviewSessionId}&skip=${skip}&limit=${limit}`, { method: 'GET' }),

    /**
     * 删除已保存的智能图表
     * @param {number} chartId - 图表ID
     * @returns {Promise} 删除结果
     */
    deleteSavedChart: (chartId) => _request(`/smart_analysis/${chartId}`, { method: 'DELETE' }),
    /**
     * 保存报告
     * @param {Object} data - 报告数据
     * @returns {Promise}
     */
    saveReport: (data) => _request('/report/save', { method: 'POST', body: data }),

    /**
     * 获取已保存的报告列表
     * @param {number} reviewSessionId
     * @param {number} skip
     * @param {number} limit
     * @returns {Promise}
     */
    getSavedReports: (reviewSessionId, skip = 0, limit = 100) => _request(`/report/list?review_session_id=${reviewSessionId}&skip=${skip}&limit=${limit}`, { method: 'GET' }),

    /**
     * 删除已保存的报告
     * @param {number} reportId
     * @returns {Promise}
     */
    deleteSavedReport: (reportId) => _request(`/report/${reportId}`, { method: 'DELETE' }),

    /**
     * 获取单个报告
     * @param {number} reportId
     * @returns {Promise}
     */
    getReport: (reportId) => _request(`/report/${reportId}`, { method: 'GET' }),
};

export default ApiClient;