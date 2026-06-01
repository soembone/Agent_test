import * as config from '../../../../assets/js/config.js';
import ApiClient from '../../../../assets/js/api.js';
import KnowledgeTabler from '../../../../assets/js/knowledgeTabler.js';
import SemanticTabler from '../../../../assets/js/semanticTabler.js';
import LoadingBar from '../../../../assets/js/loadingBar.js';

const {
    API_BASE_URL = '',
    getToken = () => { },
    msgbox = (msg) => console.log(msg),
    succeed = (res) => res,
    fail = (err) => console.error(err),
    getHeaders = () => { },
    formatServerTime = (serverTime) => { },
    review_session_id
} = config || {};
const api = ApiClient;

layui.use(function () {
    const upload = layui.upload;
    const table = layui.table;
    const layer = layui.layer;
    const form = layui.form;
    const $ = layui.$;

    // 上传封装函数
    function initUploader(options) {
        const {
            elem,
            elemList,
            url,
            reloadCallback
        } = options;

        return upload.render({
            elem: elem,
            elemList: elemList,
            url: API_BASE_URL + url,
            headers: getHeaders(),
            field: 'files',
            accept: 'file',
            multiple: true,
            auto: true,
            unified: true,
            choose: function (obj) {
                msgbox('请稍等，文件上传中...', 16, 30000, 0);
            },
            allDone: function (obj) {
                if (obj.total == obj.successful) {
                    succeed('上传成功');
                } else {
                    fail(`有${obj.failed}个文件上传失败`);
                }
                reloadCallback && reloadCallback();
                loadKnowledgeStats();
            },
            error: function (index, upload, res, xhr) {
                fail('上传失败');
            }
        });
    }

    // 初始化上传组件
    initUploader({
        elem: '#upload',
        elemList: $('#upload-list'),
        url: `/knowledge/`,
        reloadCallback: () => reloadTable()
    });

    // 初始化表格实例
    const knowledgeTabler = new KnowledgeTabler();
    const semanticTabler = new SemanticTabler();
    let currentSearchType = 'normal';
    let isTableInitialized = false;

    // 统一的表格清除函数
    function clearExistingTable() {
        // $('#table_knowledge').next('.layui-table-view').remove();
    }

    // 初始化普通表格
    function initNormalTable() {
        if (!isTableInitialized || currentSearchType === 'semantic') {
            clearExistingTable();
            knowledgeTabler.render(
                '#table_knowledge',
                '#table_btn_knowledge',
                'table_knowledge_filter',
                true
            );
            isTableInitialized = true;
            currentSearchType = 'normal';
        }
    }

    // 初始化语义表格
    function initSemanticTable() {
        if (currentSearchType !== 'semantic') {
            clearExistingTable();
            semanticTabler.render(
                '#table_knowledge',
                '#table_btn_similarity',
                'table_knowledge_filter',
                true,
                50,
                480
            );
            currentSearchType = 'semantic';
        }
    }

    // 页面加载时初始化普通表格
    initNormalTable();

    const reloadTable = () => {
        if (currentSearchType === 'semantic') {
            semanticTabler.clearSearch();
        } else {
            initNormalTable();
        }
    };

    // 搜索处理函数
    function handleSearch(searchType, queryText) {
        if (searchType === "searchKnowledgeByContent") {
            initNormalTable();
            LoadingBar.start();
            const loadingIndex = layer.msg('正在查询，请稍候', { icon: 16, time: false, shade: 0.1 });

            setTimeout(() => {
                clearExistingTable();
                renderSearchTable('content', queryText);
                layer.close(loadingIndex);
                LoadingBar.finish();
            }, 50);
        }

        if (searchType === "searchKnowledgeBySimilarity") {
            initSemanticTable();
            // 延迟执行搜索，确保表格初始化完成
            setTimeout(() => {
                semanticTabler.searchSemantic(queryText);
            }, 100);
        }

        if (searchType === "getKnowledgeByType") {
            initNormalTable();
            const allowedTypes = ['pdf', 'docx', 'doc', 'txt', 'md', 'xlsx', 'xls'];
            const inputType = queryText.toLowerCase();
            if (!allowedTypes.includes(inputType)) {
                layer.msg('文件类型必须是以下之一：pdf, docx, doc, txt, md, xlsx, xls', { icon: 5 });
                return false;
            }

            LoadingBar.start();
            const loadingIndex = layer.msg('正在查询，请稍候', { icon: 16, time: false, shade: 0.1 });

            setTimeout(() => {
                clearExistingTable();
                renderSearchTable('type', queryText);
                layer.close(loadingIndex);
                LoadingBar.finish();
            }, 50);
        }
    }

    // 基于文本内容搜索
    form.on('submit(query)', function (data) {

        const searchType = data.field.searchType;
        const queryText = data.field.query.trim();

        if (!queryText) {
            layer.msg('请输入搜索内容', { icon: 5 });
            return false;
        }

        handleSearch(searchType, queryText);
        return false;
    });

    // 绑定搜索按钮点击事件
    // $('#searchBtn').on('click', function (e) {
    //     e.preventDefault();
    //     e.stopPropagation();

    //     // 手动收集表单数据
    //     const searchType = $('input[name="searchType"]:checked').val();
    //     const queryText = $('#searchInput').val().trim();

    //     if (!queryText) {
    //         layer.msg('请输入搜索内容', { icon: 5 });
    //         return false;
    //     }

    //     handleSearch(searchType, queryText);
    //     return false;
    // });

    // 渲染支持分页的搜索表格
    function renderSearchTable(searchType, query) {
        let searchUrl = '';
        let searchParams = {};

        if (searchType === 'content') {
            searchUrl = `${API_BASE_URL}/knowledge/search/content`;
            searchParams = { query: query };
        } else if (searchType === 'type') {
            searchUrl = `${API_BASE_URL}/knowledge/search/type`;
            searchParams = { type: query };
        }

        table.render({
            elem: '#table_knowledge',
            url: searchUrl,
            headers: getHeaders(),
            where: searchParams,
            cols: [[
                { type: 'checkbox', hide: true },
                { type: 'numbers', title: '序号', width: '1%' },
                { field: 'id', title: 'id', width: '1%', hide: true },
                {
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
                },
                { field: 'file_size', title: '文件大小(byte)', width: '12%' },
                {
                    field: 'upload_at',
                    title: '上传时间',
                    width: '13%',
                    sort: true,
                    templet: function (d) {
                        return d.upload_at ? formatServerTime(d.upload_at) : '';
                    }
                },
                { title: '操作', templet: '#table_btn_knowledge' }
            ]],
            height: 480,
            even: true,
            page: true,
            limit: 10,
            parseData: function (res) {
                return {
                    code: res.code,
                    msg: res.msg,
                    count: res.count,
                    data: res.data
                };
            },
            done: function (res, curr, count) {
                LoadingBar.finish();
                if (curr === 1) {
                    if (searchType === 'content') {
                        succeed(`找到 ${count} 条相关记录`);
                    } else if (searchType === 'type') {
                        succeed(`找到 ${count} 个 ${query} 类型文件`);
                    }
                }
            },
            error: function (e, msg) {
                fail(msg);
                LoadingBar.finish();
            }
        });

        // 绑定表格工具栏事件
        table.on('tool(table_knowledge_filter)', function (obj) {
            var data = obj.data;
            if (obj.event === 'preview') {
                LoadingBar.start();
                api.previewKnowledgeDocument(data.id).then(res => {
                    LoadingBar.finish();
                    layer.open({
                        type: 1,
                        title: '预览内容',
                        area: ['800px', '600px'],
                        maxmin: true,
                        shade: 0.3,
                        shadeClose: true,
                        content: res
                    });
                }).catch(function (error) {
                    fail(error.message);
                }).finally(function () {
                    LoadingBar.finish();
                })
            }
            if (obj.event === 'del') {
                layer.confirm('确定要删除该行吗？', {
                    icon: 3,
                    title: '提示'
                }, function (index) {
                    LoadingBar.start();
                    api.deleteKnowledge(data.id).then(res => {
                        obj.del();
                        succeed('删除成功');
                        loadKnowledgeStats();
                    }).catch(function (error) {
                        fail(error.message);
                    }).finally(function () {
                        LoadingBar.finish();
                    })
                    layer.close(index);
                });
            }
            if (obj.event === 'download') {
                LoadingBar.start();
                api.downloadKnowledgeDocument(data.id).then(res => {
                    return res.blob();
                }).then(blobData => {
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
                }).catch(function (error) {
                    fail(error.message);
                }).finally(function () {
                    LoadingBar.finish();
                });
            }
        });

        currentSearchType = 'normal';
    }

    // 重载
    $("#reload").click(function (e) {
        e.preventDefault();
        e.stopPropagation();

        LoadingBar.start();
        layer.msg('正在重载，请稍候', { icon: 16, time: 800, shade: 0.1 });

        // 清空搜索框
        document.getElementById('searchInput').value = '';

        setTimeout(() => {
            if (currentSearchType === 'semantic') {
                initNormalTable();
            } else {
                initNormalTable();
            }
            LoadingBar.finish();
        }, 100);
        table.reload('table_knowledge', {
            where: {} // 清空搜索条件
        });
    });

    // 统计信息函数封装
    function loadKnowledgeStats() {
        LoadingBar.start();
        api.getKnowledgeStats().then(function (res) {
            document.getElementById('totalKnowledge').innerText = res.total_knowledge;
            document.getElementById('totalChunks').innerText = res.total_chunks;
            document.getElementById('totalSize').innerText = (res.total_size / 1024).toFixed(2) + ' KB';
            const typeStats = Object.entries(res.knowledge_by_type).map(([type, count]) =>
                `<span class="layui-badge">${type}: ${count}</span>`
            ).join(' ');
            document.getElementById('fileTypeStats').innerHTML = typeStats;
        }).catch(error => {
            fail(error.message);
        }).finally(() => {
            LoadingBar.finish();
        });
    }

    // 调用统计函数
    loadKnowledgeStats();

    // 监听搜索方式切换
    form.on('radio()', function (data) {
        const tipElement = document.getElementById('tipContent');
        const searchInput = document.getElementById('searchInput');

        // 根据搜索方式预设提示信息
        switch (data.value) {
            case 'searchKnowledgeByContent':
                tipElement.textContent = '基于文本内容搜索：输入关键词进行精确匹配';
                searchInput.placeholder = '请输入搜索关键词';
                break;
            case 'searchKnowledgeBySimilarity':
                tipElement.innerHTML = '<span style="color: #1890ff;">基于语义相似度搜索：输入问题或描述，AI会找到语义相关的文档片段</span>';
                searchInput.placeholder = '例如：安全检查流程、设备维护要求等';
                break;
            case 'getKnowledgeByType':
                tipElement.textContent = '基于文件类型搜索：输入文件类型(pdf, docx, doc, txt, md, xlsx, xls)';
                searchInput.placeholder = '请输入文件类型，如：pdf';
                break;
        }
    });
});