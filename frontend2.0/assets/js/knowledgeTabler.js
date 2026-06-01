import * as config from './config.js';
import ApiClient from './api.js';
import LoadingBar from './loadingBar.js';

const api = ApiClient;
const {
    API_BASE_URL = '',
    getHeaders = () => { },
    formatServerTime = (serverTime) => { },
    succeed = (res) => res,
    fail = (err) => console.error(err)
} = config || {};

class tabler {
    render(elem, templet, tableFilter, isHide, limit = 10, height = 480, callback) {
        layui.use(() => {
            const $ = layui.$;
            const table = layui.table;
            
            LoadingBar.start();
            
            // 渲染表格配置
            const tableConfig = this._getTableConfig(elem, templet, isHide, limit, height);
            
            table.render(tableConfig);
            
            // 绑定表格工具栏事件
            this._bindTableEvents(table, tableFilter);
        });
    }

    /**
     * 获取表格配置对象
     */
    _getTableConfig(elem, templet, isHide, limit, height) {
        return {
            elem: elem,
            url: `${API_BASE_URL}/knowledge/`,
            headers: getHeaders(),
            cols: [[
                { type: 'checkbox', hide: isHide },
                { type: 'numbers', title: '序号', width: '1%' },
                { field: 'id', title: 'id', width: '1%', hide: true },
                this._getFileNameColumn(),
                { field: 'file_size', title: '文件大小(byte)', width: '12%' },
                this._getUploadTimeColumn(),
                { title: '操作', templet: templet }
            ]],
            initSort: {
                field: 'upload_at',
                type: 'asc'
            },
            height: height,
            even: true,
            page: true,
            limit: limit,
            done: (res, curr, count, origin) => {
                LoadingBar.finish();
            },
            error: (e, msg) => {
                fail(msg);
                LoadingBar.finish();
            }
        };
    }

    /**
     * 获取文件名列配置
     */
    _getFileNameColumn() {
        return {
            field: 'file_name',
            title: '文件名',
            width: '50%',
            templet: (d) => {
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
            width: '13%',
            sort: true,
            templet: (d) => {
                return d.upload_at ? formatServerTime(d.upload_at) : '';
            }
        };
    }

    /**
     * 绑定表格工具栏事件
     */
    _bindTableEvents(table, tableFilter) {
        table.on(`tool(${tableFilter})`, (obj) => {
            const data = obj.data;
            
            switch (obj.event) {
                case 'preview':
                    this._handlePreview(data);
                    break;
                case 'del':
                    this._handleDelete(data, obj);
                    break;
                case 'download':
                    this._handleDownload(data);
                    break;
            }
        });
    }

    /**
     * 处理预览事件
     */
    _handlePreview(data) {
        LoadingBar.start();
        api.previewKnowledgeDocument(data.id)
            .then(res => {
                layer.open({
                    type: 1,
                    title: '预览内容',
                    area: ['800px', '600px'],
                    maxmin: true,
                    shade: 0.3,
                    shadeClose: true,
                    content: res
                });
            })
            .catch(error => {
                fail(error.message);
            })
            .finally(() => {
                LoadingBar.finish();
            });
    }

    /**
     * 处理删除事件
     */
    _handleDelete(data, obj) {
        layer.confirm('确定要删除该行吗？', {
            icon: 3,
            title: '提示'
        }, (index) => {
            LoadingBar.start();
            api.deleteKnowledge(data.id)
                .then(res => {
                    obj.del();
                    succeed('删除成功');
                })
                .catch(error => {
                    fail(error.message);
                })
                .finally(() => {
                    LoadingBar.finish();
                });
            layer.close(index);
        });
    }

    /**
     * 处理下载事件
     */
    _handleDownload(data) {
        LoadingBar.start();
        api.downloadKnowledgeDocument(data.id)
            .then(res => res.blob())
            .then(blobData => {
                this._downloadFile(blobData, data.file_name);
                succeed('文件开始下载');
            })
            .catch(error => {
                fail(error.message);
            })
            .finally(() => {
                LoadingBar.finish();
            });
    }

    /**
     * 执行文件下载
     */
    _downloadFile(blobData, fileName) {
        const blob = new Blob([blobData], { type: 'application/octet-stream' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = fileName || 'download';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
    }
}
export default tabler;