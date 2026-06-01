import * as config from '../../../../assets/js/config.js';
import ApiClient from '../../../../assets/js/api.js';
import LoadingBar from '../../../../assets/js/loadingBar.js';



const {
    API_BASE_URL = '',
    getToken = () => { },
    msgbox = (msg) => console.log(msg),
    succeed = (res) => res,
    fail = (err) => console.error(err),
    getHeaders = () => { },
    formatServerTime = (serverTime) => { },

} = config || {};
const api = ApiClient;

const review_session_id_new = 106;

layui.use(['form', 'upload', 'table', 'layer'], function () {
    const form = layui.form;
    const upload = layui.upload;
    const table = layui.table;
    const element = layui.element;
    const layer = layui.layer;
    const $ = layui.jquery;
    var uploadData = {};
    // 包装文件的数据
    function mapFileData(items) {
        return items.map(item => ({
            id: item.id,
            file_name: item.file_name,
            uploaded_at: item.uploaded_at
        }));
    }

    /**
     * 渲染上传文件表格
     * @param {string} elem - 表格容器ID（如 #regulation-uploaded-list）
     * @param {string} templet - 操作列模板ID（如 #regulation_tool）
     * @param {string} fileType - 文件类型标识 'regulation' | 'dataset'
     * @param {string} apiSuffix - 接口后缀路径
    */
    function renderUploadTable(table_rid, elem, templet, fileType, apiSuffix) {
        table.render({
            id: table_rid,
            elem: elem,
            url: `${API_BASE_URL}/review_sessions/${review_session_id_new}/${apiSuffix || ''}`,
            headers: getHeaders(),
            cols: [[
                { type: 'numbers', title: '序号', width: '1%' },
                {
                    field: 'file_name', title: '文件名', width: '50%', templet: function (d) {
                        // 添加文件图标+文件名的组合
                        const fileName = d.file_name || '';
                        const extension = fileName.includes('.') ? fileName.split('.').pop().toLowerCase() : 'other'; // 处理无扩展名情况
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
                    field: 'uploaded_at', title: '上传时间', width: '25%', templet: function (d) {
                        return formatServerTime(d.uploaded_at);
                    }
                },
                { title: '操作', minWidth: 155, templet: templet }
            ]],
            height: 166,
            // width: 1290,
            even: true,
            parseData: function (res) {
                let data = [];
                if (fileType === 'regulation') {
                    data = mapFileData(res.data.regulation_documents);
                } else if (fileType === 'dataset') {
                    data = mapFileData(res.data.dataset_files);
                }

                return {
                    "code": res.code,
                    "msg": res.msg,
                    "count": data.length,
                    "data": data
                };
            },
            done: function (res, curr, count, origin) {
                // console.log(res); // 得到当前渲染的数据
                // console.log(curr);  // 得到当前页码
                // console.log(count); // 得到数据总量
                // console.log(origin); // 回调函数所执行的来源 --- 2.8.7+

                // 调用自定义回调函数
                if (typeof getTableCount === 'function') {
                    getTableCount(table_rid, count); // 传递 table_rid 和 rowCount
                }
            }
        });
    }
    // 用于处理表格加载完成后的逻辑
    // 根据表格的记录数量判断有没有上传文件
    function getTableCount(tableId, rowCount) {
        if (tableId === 'regulation') {
            window.regulationRowCount = rowCount;
        }
        if (tableId === 'datasets') {
            window.datasetsRowCount = rowCount;
        }
    }
    // 重载表格
    const reloadTable = (table_rid) => table.reloadData(table_rid);

    // 渲染规章制度上传列表
    renderUploadTable('regulation', '#regulation-uploaded-list', '#regulation_tool', 'regulation');

    // 渲染待审数据上传列表
    renderUploadTable('datasets', '#datasets-uploaded-list', '#datasets_tool', 'dataset');

    /**
     * 绑定表格行按钮事件
     * @param {string} tableFilter - 表格的 lay-filter 名称，如 'regulation-uploaded-list'
     */
    function bindTableButtonEvent(tableFilter) {
        table.on(`tool(${tableFilter})`, function (obj) {
            var data = obj.data;
            if (obj.event === 'preview') {
                LoadingBar.start();
                if (tableFilter == 'regulation-uploaded-list') {
                    api.previewRegulationDocument(data.id).then(res => {
                        layer.open({
                            type: 1,
                            title: '预览内容',
                            area: ['800px', '600px'],
                            maxmin: true,
                            shade: 0.3,
                            shadeClose: true,
                            content: res // 这里是返回的 HTML 字符串
                        });
                    }).catch(function (error) {
                        fail(error.message)
                    }).finally(function () {
                        LoadingBar.finish();
                    })
                } else {
                    api.previewDatasetFile(data.id).then(res => {
                        layer.open({
                            type: 1,
                            title: '预览内容',
                            area: ['800px', '600px'],
                            maxmin: true,
                            shade: 0.3,
                            shadeClose: true,
                            content: res // 这里是返回的 HTML 字符串
                        });
                    }).catch(function (error) {
                        fail(error.message)
                    }).finally(function () {
                        LoadingBar.finish();
                    })
                }
            }
            if (obj.event === 'del') {
                layer.confirm('确定要删除该行吗？', {
                    icon: 3,
                    title: '提示'
                }, function (index) {
                    LoadingBar.start();
                    if (tableFilter == 'regulation-uploaded-list') {
                        api.deleteRegulationDocument(data.id).then(res => {
                            LoadingBar.finish();
                            reloadTable('regulation')
                            succeed('删除成功');
                        }).catch(function (error) {
                            fail(error.message)
                        }).finally(function () {

                        })
                    } else {
                        api.deleteDatasetFile(data.id).then(res => {
                            LoadingBar.finish();
                            reloadTable('datasets')
                            succeed('删除成功');
                        }).catch(function (error) {
                            fail(error.message)
                        }).finally(function () {
                            LoadingBar.finish();
                        })
                    }
                    layer.close(index);
                });
            }
            if (obj.event === 'preview_result') {
                LoadingBar.start();
                if (tableFilter == 'regulation-uploaded-list') {
                    api.getRegulationDocumentSummary(data.id).then(res => {
                        LoadingBar.finish();
                        layer.open({
                            type: 1,
                            title: '预览内容',
                            area: ['800px', '600px'],
                            maxmin: true,
                            shade: 0.3,
                            shadeClose: true,
                            content: res // 这里是返回的 HTML 字符串
                        });
                    }).catch(function (error) {
                        fail(error.message)
                    }).finally(function () {
                        LoadingBar.finish();
                    })
                }
            }
        });
    }

    bindTableButtonEvent('regulation-uploaded-list', '/files/preview/regulations/');
    bindTableButtonEvent('datasets-uploaded-list', '/files/preview/datasets/');

    let selectedFiles = null    //判断上传列表有无文件
    // 上传初始化函数
    function initUploader(options) {
        const {
            elem,               // 必填：上传按钮选择器
            elemList,           // 必填：文件列表容器
            url,                // 必填：上传地址
            bindAction,         // 必填：触发上传的按钮选择器
            reloadCallback      // 必填：上传成功后刷新已上传列表的回调
        } = options;

        return upload.render({
            elem: elem,
            elemList: elemList,
            url: API_BASE_URL + url,
            headers: getHeaders(),
            accept: 'file',
            multiple: true,
            number: 1,
            auto: false,
            bindAction: bindAction,
            choose: function (obj) {
                var that = this;
                var files = this.files = obj.pushFile(); // 追加到文件队列
                selectedFiles = obj.pushFile(); // 更新选中文件
                obj.preview(function (index, file, result) {
                    var tr = $(['<tr id="upload-' + index + '">',
                    '<td>' + file.name + '</td>',
                    '<td>' + (file.size / 1024).toFixed(1) + 'kb</td>',
                    '<td><div class="layui-progress" lay-filter="progress-demo-' + index + '"><div class="layui-progress-bar" id=progress lay-percent=""></div></div></td>',
                        '<td>',
                        '<button class="layui-btn layui-btn-xs layui-btn-sec demo-reload layui-hide">重传</button>',
                        '<button class="layui-btn layui-btn-xs layui-btn-pri demo-delete">删除</button>',
                        '</td>',
                        '</tr>'].join(''));

                    // 单个重传
                    tr.find('.demo-reload').on('click', function () {
                        obj.upload(index, file);
                    });

                    // 删除
                    tr.find('.demo-delete').on('click', function () {
                        delete files[index]; // 删除对应的文件
                        tr.remove(); // 删除表格行
                        $(that.elem).next()[0].value = ''; // 清空 input 值
                    });

                    that.elemList.append(tr);
                    element.render('progress'); // 渲染进度条
                });
            },
            done: function (res, index, upload) {
                var that = this;
                if (res.code == 0) {
                    msgbox('上传成功，请等待服务器解析数据', 6, 4000, 0);
                    let progressValue = 5;
                    element.progress('progress-demo-' + index, 5 + '%');
                    $("#progress").addClass("layui-bg-blue");

                    var tr = that.elemList.find('tr#upload-' + index);
                    var tds = tr.children();
                    tds.eq(3).html(''); // 清空操作
                    delete this.files[index];
                    this.files = {};
                    api.pollTaskStatus(res.data.task_id,
                        function onProgress(taskStatus) {

                            // 动态进度条更新逻辑
                            console.log(taskStatus);
                            const progressTimer = setInterval(() => {
                                progressValue = Math.min(progressValue + 1, 90);
                                element.progress('progress-demo-' + index, progressValue + '%');
                            }, 2000);

                            if (taskStatus.status === 'completed') {
                                element.progress('progress-demo-' + index, 100 + '%');
                                clearInterval(progressTimer)
                                reloadCallback && reloadCallback();
                                succeed('解析完成');
                                that.elemList.empty(); // 清空列表

                            } else if (taskStatus.status === 'failed') {
                                clearInterval(progressTimer); // 停止定时器
                                layer.msg('解析失败: ' + (taskStatus.error || '未知错误'), { icon: 2 });
                            }

                        }
                    )
                    selectedFiles = null; // 清空已选文件
                    return;
                }
                this.error(index, upload);
            },
            error: function (index, upload) {
                var that = this;
                var tr = that.elemList.find('tr#upload-' + index);
                var tds = tr.children();
                tds.eq(3).find('.demo-reload').removeClass('layui-hide');
                //$('#global-loading').hide();
            },
            progress: function (n, elem, e, index) {
                element.progress('progress-demo-' + index, n + '%');
            }
        });
    }

    // 初始化规章制度上传
    var uploadListIns_regulation = initUploader({
        elem: '#ID-upload-regulation-files',
        elemList: $('#ID-upload-regulation-files-list'),
        url: `/files/upload/regulations/${review_session_id_new}/`,
        bindAction: '#ID-upload-regulation-files-action',
        reloadCallback: () => reloadTable('regulation')
    });

    // 初始化待审数据上传
    var uploadListIns_datasets = initUploader({
        elem: '#ID-upload-datasets-files',
        elemList: $('#ID-upload-datasets-files-list'),
        url: `/files/upload/datasets/${review_session_id_new}/`,
        bindAction: '#ID-upload-datasets-files-action',
        reloadCallback: () => reloadTable('datasets')
    });

    $('#ID-upload-regulation-files-action').on('click', function () {
        const files = selectedFiles;
        if (!files) {
            msgbox('请先选择文件再上传', 7, 2000, 6);
            return false;
        }
        else {
            console.log('开始上传文件');
        }
    });

    $('#ID-upload-datasets-files-action').on('click', function () {
        const files = selectedFiles;
        if (!files) {
            msgbox('请先选择文件再上传', 7, 2000, 6);
            return false;
        }
        else {
            console.log('开始上传文件');
        }
    });

    $('#startChat').on('click', function () {
        // 判断两个表格是否有数据
        if (window.regulationRowCount === 0) {
            fail('请至少上传一个规章制度文件');
            return false;
        }
        if (window.datasetsRowCount === 0) {
            fail('请至少上传一个待审数据文件');
            return false;
        }
        // 使用 postMessage 通知父窗口
        if (window.parent && window.parent !== window) {
            if (typeof window.MessageBus !== 'undefined' && typeof window.MessageBus.postMessageToParent === 'function') {
                window.MessageBus.postMessageToParent({ type: 'navigate', payload: { page: 'appDefaultChat' } });
            } else {
                // 如果 MessageBus 不可用，使用 postMessage 作为后备
                window.parent.postMessage({ type: 'navigate', payload: { page: 'appDefaultChat' } }, '*');
            }
        } else {
            // 如果不在 iframe 中或无法通信，则执行原始跳转
            window.location.href = '../../pages/app.html';
        }

    });






    // 图片上传
    upload.render({
        elem: '#ID-upload-demo-drag',
        url: '', // 实际使用时改成您自己的上传接口即可。
        done: function (res) {
            layer.msg('上传成功');
            $('#ID-upload-demo-preview').removeClass('layui-hide')
                .find('img').attr('src', res.files.file);
            console.log(res)
        }
    });


    $('#a5').click(function () {
        layer.open({
            type: 2,
            area: ['766px', '567px'],
            content: './a5.html',
            title: 'A5系统',
            fixed: false, // 不固定
            maxmin: true,
            shadeClose: true,
            anim: 'slideDown',
            moveOut: true
        });
    });

});
