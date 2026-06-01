import * as config from './config.js';
import ApiClient from './api.js';
import LoadingBar from './loadingBar.js';

const api = ApiClient;
const {
    API_BASE_URL = '',
    getHeaders = () => { },
    formatServerTime = (serverTime) => { },
    succeed = (res) => res,
    fail = (err) => console.error(err),
} = config || {};

class SemanticTabler {
    constructor() {
        this.currentQuery = '';
        this.tableInstance = null;
        this.isLoading = false;
    }

    render(elem, templet, tableFilter, isHide, limit = 10, height = 480, callback) {
        const self = this;

        layui.use(function () {
            var $ = layui.$,
                table = layui.table;

            LoadingBar.start();

            // 渲染表格
            self.tableInstance = table.render({
                elem: elem,
                data: [], // 初始为空数据
                rowStyle: 'height: 80px;', // 设置行高度为80px
                cols: [[
                    { type: 'checkbox', hide: isHide },
                    { type: 'numbers', title: '序号', width: '1%' },
                    { field: 'knowledge_id', title: 'ID', width: '1%', hide: true },
                    {
                        field: 'file_name',
                        title: '文件名',
                        width: '35%',
                        templet: function (d) {
                            const fileName = d.file_name || '';
                            const extension = fileName.includes('.') ? fileName.split('.').pop().toLowerCase() : 'other';
                            return `<div style="display:flex;align-items:center">
                                    <img src="../../../../assets/images/file_types/file_type_${extension}.png" 
                                        onerror="this.src='../../../../assets/images/file_types/file_type_other.png'" 
                                        style="width:20px;height:20px;margin-right:8px;"
                                        alt="${extension}文件图标">
                                    ${fileName}
                                </div>`;
                        }
                    },
                    {
                        field: 'best_similarity',
                        title: '相似度',
                        width: '10%',
                        templet: function (d) {
                            if (d.best_similarity !== undefined) {
                                const similarity = (d.best_similarity * 100).toFixed(1);
                                const color = similarity > 80 ? '#52c41a' :
                                    similarity > 60 ? '#faad14' : '#ff4d4f';
                                return `<span style="color: ${color}; font-weight: bold;">${similarity}%</span>`;
                            }
                            return '-';
                        }
                    },
                    {
                        field: 'best_chunk_content',
                        title: '相关内容片段',
                        width: '25%',
                        templet: function (d) {
                            if (d.best_chunk_content) {
                                const content = d.best_chunk_content.length > 50 ?
                                    d.best_chunk_content.substring(0, 50) + '...' :
                                    d.best_chunk_content;

                                // 显示匹配块数量信息
                                let matchInfo = '';
                                if (d.matched_chunk_indices && d.matched_chunk_indices.length > 1) {
                                    matchInfo = `<div style="font-size: 11px; color: #1890ff; margin-top: 2px;">
                                            <i class="layui-icon layui-icon-file"></i> 共找到 ${d.matched_chunk_indices.length} 个相关片段
                                        </div>`;
                                }

                                return `<div style="font-size: 12px; color: #666; line-height: 1.4;" title="${d.best_chunk_content}">
                                        ${content}${matchInfo}
                                    </div>`;
                            }
                            return '-';
                        }
                    },
                    {
                        field: 'upload_at',
                        title: '上传时间',
                        width: '12%',
                        templet: function (d) {
                            return d.upload_at ? formatServerTime(d.upload_at) : '';
                        }
                    },
                    {
                        title: '操作',
                        templet: templet,
                        // width: '12%', 
                    }
                ]],
                height: height,
                even: true,
                page: false,
                limit: limit,
                parseData: function (res) {
                    // 处理语义搜索返回的数据结构
                    if (res.data && Array.isArray(res.data)) {
                        res.data.forEach(item => {
                            // 使用knowledge_id作为唯一标识
                            item.id = item.knowledge_id;
                        });
                    }
                    return res;
                },
                done: function (res, curr, count, origin) {
                    LoadingBar.finish();
                    if (callback && typeof callback === 'function') {
                        callback(res, curr, count);
                    }
                },
                error: function (e, msg) {
                    fail(msg || '表格加载失败');
                    LoadingBar.finish();
                }
            });

            // 绑定表格工具栏事件
            table.on(`tool(${tableFilter})`, function (obj) {
                self.handleTableEvent(obj);
            });
        });
    }

    // 表格加载状态显示方法
    showTableLoading() {
        if (!this.tableInstance) return;

        const tableId = this.tableInstance.config.id.replace('#', '');
        const tableBox = document.querySelector(`#${tableId}`).closest('.layui-table-box') || document.querySelector(`#${tableId}`).parentNode;

        // 移除可能存在的旧加载层
        const existingLoading = tableBox.querySelector('.semantic-table-loading');
        if (existingLoading) {
            tableBox.removeChild(existingLoading);
        }

        const loadingOverlay = document.createElement('div');
        loadingOverlay.className = 'semantic-table-loading';
        loadingOverlay.innerHTML = `
            <div class="semantic-loading-content">
                <div class="semantic-loading-spinner">
                    <div class="layui-icon layui-icon-loading layui-anim layui-anim-rotate layui-anim-loop"></div>
                </div>
                <div class="semantic-loading-text">正在进行语义搜索，请稍候...</div>
            </div>
        `;

        // 确保样式只添加一次
        if (!document.querySelector('#semantic-loading-style')) {
            const style = document.createElement('style');
            style.id = 'semantic-loading-style';
            style.textContent = `
                .semantic-table-loading {
                    position: absolute;
                    top: 0;
                    left: 0;
                    right: 0;
                    bottom: 0;
                    background: rgba(255, 255, 255, 0.9);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    z-index: 9999;
                    backdrop-filter: blur(2px);
                    min-height: 200px;
                }
                .semantic-loading-content {
                    text-align: center;
                    padding: 30px;
                    background: #fff;
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
                    border: 1px solid #e6e6e6;
                    min-width: 200px;
                }
                .semantic-loading-spinner {
                    font-size: 28px;
                    color: #1890ff;
                    margin-bottom: 15px;
                }
                .semantic-loading-text {
                    font-size: 14px;
                    color: #666;
                    margin-top: 8px;
                    font-weight: 500;
                }
            `;
            document.head.appendChild(style);
        }

        // 确保表格容器有正确的定位
        if (tableBox.style.position !== 'relative') {
            tableBox.style.position = 'relative';
        }
        tableBox.appendChild(loadingOverlay);
        this.isLoading = true;

        // 强制重绘
        loadingOverlay.offsetHeight;
    }

    // 隐藏表格加载状态
    hideTableLoading() {
        if (!this.tableInstance) return;

        try {
            const tableId = this.tableInstance.config.id.replace('#', '');
            const tableBox = document.querySelector(`#${tableId}`).closest('.layui-table-box') || document.querySelector(`#${tableId}`).parentNode;
            const loadingOverlay = tableBox.querySelector('.semantic-table-loading');

            if (loadingOverlay) {
                // 添加淡出效果
                loadingOverlay.style.opacity = '0';
                loadingOverlay.style.transition = 'opacity 0.2s ease-out';

                setTimeout(() => {
                    if (loadingOverlay.parentNode) {
                        loadingOverlay.parentNode.removeChild(loadingOverlay);
                    }
                }, 200);
            }
        } catch (error) {
            console.warn('隐藏加载状态时出错:', error);
        }

        this.isLoading = false;
    }

    // 处理表格事件
    handleTableEvent(obj) {
        var data = obj.data;

        if (obj.event === 'preview') {
            LoadingBar.start();

            // 使用多块高亮预览功能
            if (data.matched_chunk_indices && Array.isArray(data.matched_chunk_indices) && data.matched_chunk_indices.length > 0) {
                const bestChunkIndex = data.best_chunk_index;

                api.previewKnowledgeWithHighlightedChunk(data.knowledge_id, data.matched_chunk_indices, bestChunkIndex)
                    .then(res => {
                        const title = data.matched_chunk_indices.length > 1 ?
                            `多片段高亮预览 (${data.matched_chunk_indices.length}个片段) - ${data.file_name}` :
                            `高亮预览 - ${data.file_name}`;
                        this.showPreviewModal(res, title);
                    })
                    .catch(error => {
                        fail('预览失败: ' + error.message);
                    })
                    .finally(() => {
                        LoadingBar.finish();
                    });
            } else {
                // 普通文档预览
                api.previewKnowledgeDocument(data.knowledge_id)
                    .then(res => {
                        this.showPreviewModal(res, '文档预览 - ' + data.file_name);
                    })
                    .catch(error => {
                        fail('预览失败: ' + error.message);
                    })
                    .finally(() => {
                        LoadingBar.finish();
                    });
            }
        }

        if (obj.event === 'download') {
            this.handleDownload(data);
        }
    }

    // 显示预览模态框
    showPreviewModal(content, title) {
        layer.open({
            type: 1,
            title: title,
            area: ['900px', '700px'],
            maxmin: true,
            shade: 0.3,
            shadeClose: true,
            content: content
        });
    }

    // 处理下载操作
    handleDownload(data) {
        LoadingBar.start();
        api.downloadKnowledgeDocument(data.knowledge_id)
            .then(res => {
                return res.blob();
            })
            .then(blobData => {
                const blob = new Blob([blobData], { type: 'application/octet-stream' });
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = data.file_name || 'download';
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                window.URL.revokeObjectURL(url);
                succeed('文件开始下载');
            })
            .catch(function (error) {
                fail('下载失败: ' + error.message);
            })
            .finally(function () {
                LoadingBar.finish();
            });
    }

    // 执行语义搜索
    searchSemantic(query) {
        if (!query || query.trim() === '') {
            layer.msg('请输入搜索关键词', { icon: 5 });
            return;
        }

        // 防止重复搜索
        if (this.isLoading) {
            return;
        }

        this.currentQuery = query.trim();

        // 先显示加载状态，再开始搜索
        this.showTableLoading();
        LoadingBar.start();

        // 使用 setTimeout 确保加载状态先显示
        setTimeout(() => {
            api.searchKnowledgeBySemantic(this.currentQuery)
                .then(res => {
                    if (res && Array.isArray(res)) {
                        // 重新加载表格数据
                        layui.table.reload(this.tableInstance.config.id, {
                            data: res,
                            parseData: function (res) {
                                return {
                                    code: 0,
                                    msg: '',
                                    count: res.length,
                                    data: res
                                };
                            }
                        });

                        if (res.length === 0) {
                            layer.msg('未找到相关文档', { icon: 2 });
                        } else {
                            const message = `找到 ${res.length} 个相关文档`;
                            layer.msg(message, { icon: 1, time: 2000 });
                            console.log(message);
                        }
                    } else {
                        layer.msg('搜索结果格式错误', { icon: 5 });
                    }
                })
                .catch(error => {
                    console.error('语义搜索失败:', error);
                    layer.msg('语义搜索失败: ' + error.message, { icon: 5 });
                })
                .finally(() => {
                    // 确保加载状态被隐藏
                    this.hideTableLoading();
                    LoadingBar.finish();
                });
        }, 100);
    }

    // 清空搜索结果，清空搜索框并且清空列表
    clearSearch() {
        this.currentQuery = '';

        // 清空表格数据
        if (this.tableInstance) {
            layui.table.reload(this.tableInstance.config.id, {
                data: [],
                parseData: function (res) {
                    return {
                        code: 0,
                        msg: '',
                        count: 0,
                        data: []
                    };
                }
            });
        }

        succeed('已清空搜索结果');
    }

    // 获取当前搜索关键词
    getCurrentQuery() {
        return this.currentQuery;
    }

    // 获取当前加载状态
    getLoadingStatus() {
        return this.isLoading;
    }
}

export default SemanticTabler;