import * as config from '../../../../assets/js/config.js';
import ApiClient from '../../../../assets/js/api.js';
import SemanticTabler from '../../../../assets/js/semanticTabler.js';
import SelectedTabler from '../../../../assets/js/selectedTabler.js';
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
    var form = layui.form,
        laydate = layui.laydate,
        tabs = layui.tabs,
        table = layui.table,
        $ = layui.$;

    // 已选择文档表格处理
    const selectedTabler = new SelectedTabler();
    
    // 初始化已选择文档表格
    selectedTabler.render('#table_selected', '#table_btn_selected', 'table_selected_filter', 200);
    //日期渲染
    laydate.render({
        elem: '#date_start'
    });
    laydate.render({
        elem: '#date_end'
    });
    // 动态行增删功能
    $(document).on('click', '#addRow', function () {
        var newRow = $('.input-row:first').clone();
        newRow.find('input').val('');
        $('#inputContainer').append(newRow);
    });

    $(document).on('click', '#removeRow', function () {
        if ($('.input-row').length > 1) {
            $('.input-row:last').remove();
        }
    });

    // 初始化语义搜索表格
    const semanticTabler = new SemanticTabler();
    
    semanticTabler.render('#table_guide', '#table_btn_guide', 'table_guide_filter', false, 8, 300);

    // 搜索按钮事件
    $('#search-btn').click(function () {
        const query = $('#search-input').val().trim();
        if (query) {
            semanticTabler.searchSemantic(query);
        } else {
            layer.msg('请输入搜索关键词');
        }
    });

    // 清空搜索按钮事件
    $('#clear-search-btn').click(function () {
        $('#search-input').val('');
        semanticTabler.clearSearch();
    });

    // 搜索框回车事件
    $('#search-input').keypress(function (e) {
        if (e.which == 13) {
            $('#search-btn').click();
        }
    });

    // 添加选中文档按钮事件
    $('#add-selected-btn').click(function () {
        const checkStatus = table.checkStatus('table_guide');
        if (checkStatus && checkStatus.data && checkStatus.data.length > 0) {
            selectedTabler.addToSelected(checkStatus.data);
        } else {
            layer.msg('请先选择要添加的文档');
        }
    });

    // 批量移除选中文档按钮事件
    $('#batch-remove-btn').click(function () {
        selectedTabler.batchRemoveSelected();
    });

    // 清空全部已选择文档按钮事件
    $('#clear-all-btn').click(function () {
        selectedTabler.clearAllSelected();
    });

    $('#previous').click(function () {
        const data = tabs.data('tabs');
        const index = data.index;
        if (data.index > 0) {
            tabs.change('tabs', index - 1, true)
        } else {
            layer.msg('已经是第一页了');
        }
    });

    $('#next').click(function () {
        const data = tabs.data('tabs');
        const index = data.index;
        if (data.index < data.length - 1) {
            tabs.change('tabs', index + 1, true)
        } else {
            layer.msg('已经是最后一页了');
        }
    });

    $('#reset').click(function () {
        // 清空所有表单字段
        $('#project_name').val('');
        $('#date_start').val('');
        $('#date_end').val('');

        // 清空动态条件输入框（保留第一行）
        $('.input-row:gt(0)').remove();
        $('.input-row:first input').val('');

        // 取消所有复选框选中
        $('input[name="goods[]"], input[name="source[]"]').prop('checked', false);

        // 回到第一个标签页
        tabs.change('tabs', 0, true);

        // 重新渲染表单元素
        form.render();

        // 清空已选择文档列表
        selectedTabler.setSelectedDocuments([]);

        // 重载语义搜索表格，清空选中状态
        semanticTabler.clearSearch();

        succeed('已重置');
    });

    // tabs 切换后的事件
    tabs.on('afterChange(tabs)', function (data) {
        const index = tabs.data('tabs').index;
        if (index == tabs.data('tabs').length - 1) {
            updateTemplate();
            $('#submit').show();
            $('#reset').show();
            $('#next').hide();
        } else {
            $('#submit').hide();
            $('#reset').hide();
            $('#next').show();
        }
        if (index == 0) {
            $('#previous').hide();
        } else {
            $('#previous').show();
        }
        // 仅在切换到第五步时初始化搜索框
        if (index == 4) {
            setTimeout(() => {
                const projectName = $('#project_name').val().trim();
                if (projectName) {
                    $('#search-input').val(projectName);
                } else {
                    $('#search-input').val('化学药剂采购物资计划');
                }
            }, 200);
        }
    });

    // 更新模板
    function updateTemplate() {
        const project_name = $('#project_name').val();
        const date_start = $('#date_start').val();
        const date_end = $('#date_end').val();

        // 获取所有选中的物资类别
        const goods = [];
        document.querySelectorAll('input[name="goods[]"]:checked').forEach(checkbox => {
            goods.push({
                category: checkbox.getAttribute('data-category'),
                name: checkbox.value
            });
        });

        // 获取所有选中的采购来源
        const source = [];
        document.querySelectorAll('input[name="source[]"]:checked').forEach(checkbox => {
            source.push(checkbox.value);
        });

        // 获取所有条件输入框的值
        const condition = [];
        document.querySelectorAll('input[name="condition[]"]').forEach(input => {
            const value = input.value.trim();
            if (value) condition.push(value);
        });

        // 获取已选择的规章制度
        const selectedRules = [];
        selectedTabler.getSelectedDocuments().forEach(doc => {
            selectedRules.push(doc.file_name);
        });

        // 使用layui模板引擎渲染
        const tpl = layui.laytpl;
        const getTpl = $('#tpl-guide-summary').html();
        const container = $('#guide-summary');

        // 渲染模板并插入容器
        tpl(getTpl).render({
            project_name: project_name,
            date_start: date_start,
            date_end: date_end,
            goods: goods,
            source: source,
            condition: condition,
            selected_rules: selectedRules
        }, function (html) {
            container.html(html);
        });
    }

    // 监听输入框实时更新
    form.on('input(*)', function (data) {
        updateTemplate();
    });

    // 初始隐藏上一步和提交
    $('#previous').hide();
    $('#submit').hide();
    $('#reset').hide();

    // tabs 切换前的事件
    tabs.on(`beforeChange(tabs)`, function (data) {
        // 阻止标签默认关闭
        layer.tips('请使用引导按钮', this, {
            tips: 1
        });
        return false;
    });

    form.on('submit(submit)', function (data) {
        var field = data.field; // 获取表单字段值
        field = parseData(field);
        layer.confirm('配置完成,确定要提交吗？', {
            icon: 3,
            title: '提示'
        }, function (index) {
            const settingsData = field; // 直接使用解析后的数据，不需要嵌套在 settings_json 中
            // 开始请求
            LoadingBar.start();
            if (!review_session_id) {
                fail('缺少必要的审查会话ID参数');
                LoadingBar.finish();
                return;
            }
            api.updateReviewSessionSetting(review_session_id, settingsData).then(res => {
                layer.close(index);
                succeed('提交成功');
                LoadingBar.finish();
                setTimeout(() => {
                    // 发送消息给父页面，要求高亮"上传数据"菜单项
                    window.parent.postMessage({ action: 'highlight-menu', target: 'upload/upload.html' }, window.parent.location.href);
                    // 执行跳转
                    window.location.href = '../upload/upload.html';
                }, 2000)
            }).catch(err => {
                fail(err.message);
            }).finally(() => {
                LoadingBar.finish();
                layer.close(index);
            });
        });
        return false; // 阻止默认 form 跳转
    });
    //转换数据格式
    function parseData(field) {
        // 表格文件ID收集 - 使用已选择文档列表
        const selected_files = [];
        selectedTabler.getSelectedDocuments().forEach(doc => {
            if (doc.knowledge_id) {
                selected_files.push(doc.knowledge_id);
            }
        });
        field.selected_files = selected_files;

        // 手动收集 goods 复选框的值
        const goods = [];
        document.querySelectorAll('input[name="goods[]"]:checked').forEach(checkbox => {
            goods.push({
                category: checkbox.getAttribute('data-category'),
                name: checkbox.value
            });
        });
        field.goods = goods;

        // 手动收集 source 复选框的值
        const source = [];
        document.querySelectorAll('input[name="source[]"]:checked').forEach(checkbox => {
            source.push(checkbox.value);
        });
        field.source = source;

        // 手动收集 condition 文本框的值
        const condition = [];
        document.querySelectorAll('input[name="condition[]"]').forEach(input => {
            const value = input.value.trim();
            if (value) condition.push(value);
        });
        field.condition = condition;

        // 删除自动生成的 goods[0], goods[1], ... 等字段
        Object.keys(field).forEach(key => {
            if (/^goods\[\d+\]$/.test(key)) {
                delete field[key];
            }
        });

        // 删除自动生成的 source[0], source[1], ... 等字段
        Object.keys(field).forEach(key => {
            if (/^source\[\d+\]$/.test(key)) {
                delete field[key];
            }
        });

        // 删除自动生成的 condition[0], condition[1], ... 等字段
        Object.keys(field).forEach(key => {
            if (/^condition\[\d+\]$/.test(key)) {
                delete field[key];
            }
        });
        // 删除表格隐藏生成的layTableCheckbox字段
        Object.keys(field).forEach(key => {
            if (key === 'layTableCheckbox') {
                delete field[key];
            }
        });
        return field;
    }

    // 获取设置向导数据并初始化表单
    (function () {
        if (!review_session_id) {
            fail('缺少必要的审查会话ID参数');
            return;
        }
        
        LoadingBar.start();
        api.getReviewSessionSetting(review_session_id)
            .then(res => {
                if (res) {
                    initFormData(res);
                }
            })
            .catch(err => {
                fail('获取设置向导失败: ' + err.message);
            }).finally(() => {
                LoadingBar.finish();
            });
    })()

    // 添加初始化数据函数
    function initFormData(data) {
        // 基础字段赋值
        $('#project_name').val(data.project_name);
        $('#date_start').val(data.date_start);
        $('#date_end').val(data.date_end);

        // 处理goods复选框
        if (data.goods && data.goods.length > 0) {
            $(`input[name='goods[]']`).each(function () {
                const checkbox = $(this);
                const checkboxValue = checkbox.val();
                const checkboxCategory = checkbox.attr('data-category');
                
                
                const isSelected = data.goods.some(item => {
                    return item.name === checkboxValue && item.category === checkboxCategory;
                });
                
                if (isSelected) {
                    checkbox.prop('checked', true);
                }
            });
        }
        
        // 重新渲染表单元素，确保复选框状态正确
        form.render('checkbox');

        // 处理source复选框
        if (data.source && data.source.length > 0) {
            $(`input[name='source[]']`).each(function () {
                if (data.source.includes($(this).val())) {
                    $(this).prop('checked', true);
                }
            });
        }

        // 处理动态条件输入框
        if (data.condition && data.condition.length > 0) {
            data.condition.forEach((cond, index) => {
                if (index > 0) $('#addRow').click(); // 创建新行
                $('#inputContainer .input-row').eq(index).find('input').val(cond);
            });
        }

        // 重新渲染整个表单，确保所有元素状态正确
        form.render();

        // 处理已选择的文档列表
        if (data.selected_files && data.selected_files.length > 0) {
            LoadingBar.start();
            // 根据selected_files获取文档详情
            Promise.all(data.selected_files.map(fileId => 
                api.getKnowledgeDetail(fileId).catch(err => {
                    console.warn(`获取文档 ${fileId} 详情失败:`, err);
                    return null;
                })
            )).then(results => {
                // 过滤掉获取失败的文档
                const validDocs = results.filter(doc => doc !== null);
                console.log('获取到的文档:', validDocs);
                selectedTabler.setSelectedDocuments(validDocs);
            }).catch(err => {
                console.error('初始化已选择文档失败:', err);
            }).finally(() => {
                LoadingBar.finish();
            });
        }
    }
});