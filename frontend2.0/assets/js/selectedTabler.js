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

class SelectedTabler {
    constructor() {
        this.selectedDocuments = [];
        this.tableInstance = null;
        this.countElementId = '#selected-count';
        this.clearBtnId = '#clear-all-btn';
        this.batchRemoveBtnId = '#batch-remove-btn';
    }

    /**
     * 渲染已选择文档表格
     * @param {string} elem - 表格容器选择器
     * @param {string} templet - 操作按钮模板
     * @param {string} tableFilter - 表格事件过滤器
     * @param {number} height - 表格高度
     * @param {function} callback - 渲染完成回调
     */
    render(elem, templet, tableFilter, height = 200, callback) {
        const self = this;
        
        layui.use(function () {
            var $ = layui.$,
                table = layui.table;
            
            // 统一处理文档数据的ID字段
            const processedDocuments = self.selectedDocuments.map(doc => {
                const processedDoc = { ...doc };
                // 确保有knowledge_id字段用于表格显示和操作
                if (!processedDoc.knowledge_id && processedDoc.id) {
                    processedDoc.knowledge_id = processedDoc.id;
                }
                return processedDoc;
            });
            
            // 渲染表格
            self.tableInstance = table.render({
                elem: elem,
                data: processedDocuments,
                cols: [[
                    { type: 'checkbox', width: '6%' },
                    { type: 'numbers', title: '序号', width: '8%' },
                    { field: 'knowledge_id', title: 'ID', width: '1%', hide: true },
                    self._getFileNameColumn(),
                    self._getUploadTimeColumn(),
                    { title: '操作', templet: templet, width: '12%' }
                ]],
                height: height,
                even: true,
                page: false,
                done: function (res, curr, count, origin) {
                    self.updateSelectedCount();
                    if (callback && typeof callback === 'function') {
                        callback(res, curr, count, origin);
                    }
                }
            });

            // 绑定表格工具栏事件
            self._bindTableEvents(table, tableFilter);
        });
    }

    /**
     * 获取文件名列配置
     */
    _getFileNameColumn() {
        return {
            field: 'file_name',
            title: '文件名',
            width: '50%',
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
        };
    }

    /**
     * 获取上传时间列配置
     */
    _getUploadTimeColumn() {
        return {
            field: 'upload_at', 
            title: '上传时间', 
            width: '22%',
            templet: function (d) {
                return d.upload_at ? formatServerTime(d.upload_at) : '';
            }
        };
    }

    /**
     * 绑定表格工具栏事件
     */
    _bindTableEvents(table, tableFilter) {
        const self = this;
        
        table.on(`tool(${tableFilter})`, function (obj) {
            self.handleTableEvent(obj);
        });
    }

    /**
     * 处理表格事件
     */
    handleTableEvent(obj) {
        var data = obj.data;
        
        if (obj.event === 'preview') {
            this._handlePreview(data);
        }
        
        if (obj.event === 'remove') {
            this._handleRemove(data);
        }
    }

    /**
     * 处理预览事件
     */
    _handlePreview(data) {
        LoadingBar.start();
        
        // 获取文档ID，兼容不同数据源的字段名
        const documentId = data.knowledge_id || data.id;
        
        if (!documentId) {
            fail('预览失败: 无效的知识库文档ID');
            LoadingBar.finish();
            return;
        }
        
        api.previewKnowledgeDocument(documentId)
            .then(res => {
                this._showPreviewModal(res, '文档预览');
            })
            .catch(error => {
                fail('预览失败: ' + error.message);
            })
            .finally(() => {
                LoadingBar.finish();
            });
    }

    /**
     * 处理移除事件
     */
    _handleRemove(data) {
        // 获取文档ID，兼容不同数据源的字段名
        const documentId = data.knowledge_id || data.id;
        
        if (!documentId) {
            fail('移除失败: 无效的知识库文档ID');
            return;
        }
        
        layer.confirm('确定要移除该文档吗？', {
            icon: 3,
            title: '移除确认'
        }, (index) => {
            this.removeFromSelected(documentId);
            succeed('移除成功');
            layer.close(index);
        });
    }

    /**
     * 显示预览模态框
     */
    _showPreviewModal(content, title) {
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

    /**
     * 添加文档到已选择列表
     * @param {Array} documents - 要添加的文档数组
     */
    addToSelected(documents) {
        let addedCount = 0;
        let duplicateCount = 0;
        
        documents.forEach(doc => {
            // 获取文档ID，兼容不同数据源的字段名
            const documentId = doc.knowledge_id || doc.id;
            
            if (!documentId) {
                console.warn('文档缺少有效的ID字段:', doc);
                return;
            }
            
            // 确保文档对象有knowledge_id字段以便统一使用
            if (!doc.knowledge_id && doc.id) {
                doc.knowledge_id = doc.id;
            }
            
            // 检查是否已存在（基于knowledge_id）
            const exists = this.selectedDocuments.some(existing => {
                const existingId = existing.knowledge_id || existing.id;
                return existingId == documentId;
            });
            
            if (!exists) {
                this.selectedDocuments.push(doc);
                addedCount++;
            } else {
                duplicateCount++;
            }
        });
        
        // 重新渲染已选择表格
        this._reloadTable();
        this.updateSelectedCount();
        this.updateButtonStates();
        
        // 提示添加结果
        this._showAddResult(addedCount, duplicateCount);
    }

    /**
     * 从已选择列表移除文档
     * @param {string} knowledgeId - 要移除的文档ID
     */
    removeFromSelected(knowledgeId) {
        this.selectedDocuments = this.selectedDocuments.filter(doc => {
            const docId = doc.knowledge_id || doc.id;
            return docId !== knowledgeId;
        });
        this._reloadTable();
        this.updateSelectedCount();
        this.updateButtonStates();
    }

    /**
     * 批量移除选中的文档
     */
    batchRemoveSelected() {
        if (!this.tableInstance) return;
        
        const checkStatus = layui.table.checkStatus(this.tableInstance.config.id);
        if (checkStatus && checkStatus.data && checkStatus.data.length > 0) {
            layer.confirm(`确定要移除选中的 ${checkStatus.data.length} 个文档吗？`, {
                icon: 3,
                title: '批量移除确认'
            }, (index) => {
                const toRemoveIds = checkStatus.data.map(doc => doc.knowledge_id || doc.id);
                this.selectedDocuments = this.selectedDocuments.filter(doc => {
                    const docId = doc.knowledge_id || doc.id;
                    return !toRemoveIds.includes(docId);
                });
                
                this._reloadTable();
                this.updateSelectedCount();
                this.updateButtonStates();
                succeed(`成功移除 ${checkStatus.data.length} 个文档`);
                layer.close(index);
            });
        } else {
            layer.msg('请先选择要移除的文档');
        }
    }

    /**
     * 清空全部已选择文档
     */
    clearAllSelected() {
        if (this.selectedDocuments.length === 0) {
            layer.msg('当前没有已选择的文档');
            return;
        }
        
        layer.confirm(`确定要清空全部 ${this.selectedDocuments.length} 个已选择文档吗？`, {
            icon: 3,
            title: '清空确认'
        }, (index) => {
            this.selectedDocuments = [];
            this._reloadTable();
            this.updateSelectedCount();
            this.updateButtonStates();
            succeed('已清空全部文档');
            layer.close(index);
        });
    }

    /**
     * 更新已选择文档数量显示
     */
    updateSelectedCount() {
        const countElement = document.querySelector(this.countElementId);
        if (countElement) {
            countElement.textContent = this.selectedDocuments.length;
        }
        this.updateButtonStates();
    }

    /**
     * 更新按钮状态
     */
    updateButtonStates() {
        const hasDocuments = this.selectedDocuments.length > 0;
        const clearBtn = document.querySelector(this.clearBtnId);
        const batchBtn = document.querySelector(this.batchRemoveBtnId);
        
        if (clearBtn) {
            if (hasDocuments) {
                clearBtn.classList.remove('layui-btn-disabled');
                clearBtn.removeAttribute('disabled');
            } else {
                clearBtn.classList.add('layui-btn-disabled');
                clearBtn.setAttribute('disabled', 'disabled');
            }
        }
        
        // 批量移除按钮的状态将在表格选择状态改变时更新
    }

    /**
     * 重新加载表格数据
     */
    _reloadTable() {
        if (this.tableInstance) {
            // 统一处理文档数据的ID字段
            const processedDocuments = this.selectedDocuments.map(doc => {
                const processedDoc = { ...doc };
                // 确保有knowledge_id字段用于表格显示和操作
                if (!processedDoc.knowledge_id && processedDoc.id) {
                    processedDoc.knowledge_id = processedDoc.id;
                }
                return processedDoc;
            });
            
            layui.table.reload(this.tableInstance.config.id, {
                data: processedDocuments
            });
        }
    }

    /**
     * 显示添加结果提示
     */
    _showAddResult(addedCount, duplicateCount) {
        let message = '';
        if (addedCount > 0) {
            message = `成功添加 ${addedCount} 个文档`;
        }
        if (duplicateCount > 0) {
            if (message) {
                message += `，${duplicateCount} 个文档已存在`;
            } else {
                message = `${duplicateCount} 个文档已存在，未重复添加`;
            }
        }
        if (message) {
            succeed(message);
        }
    }

    /**
     * 获取已选择的文档数组
     */
    getSelectedDocuments() {
        return this.selectedDocuments;
    }

    /**
     * 设置已选择的文档数组
     */
    setSelectedDocuments(documents) {
        this.selectedDocuments = documents || [];
        this._reloadTable();
        this.updateSelectedCount();
        this.updateButtonStates();
    }

    /**
     * 获取表格选中的数据
     */
    getCheckedData() {
        if (this.tableInstance) {
            return layui.table.checkStatus(this.tableInstance.config.id).data;
        }
        return [];
    }

    /**
     * 设置按钮元素ID（可选配置）
     */
    setButtonIds(countElementId, clearBtnId, batchRemoveBtnId) {
        if (countElementId) this.countElementId = countElementId;
        if (clearBtnId) this.clearBtnId = clearBtnId;
        if (batchRemoveBtnId) this.batchRemoveBtnId = batchRemoveBtnId;
    }
}

export default SelectedTabler;
