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
    review_session_id
} = config || {};
const api = ApiClient;

layui.use(function () {
    layer = layui.layer;
    var table = layui.table;
    var $ = layui.$;
    
    // 获取报告容器
    const reportContent = document.getElementById('report-content');
    
    let currentReportResult = null;
    let currentQuery = '';

    // 封装渲染报告的逻辑
    function renderReport(markdownContent, reportData) {
        document.getElementById('report-container').style.display = 'block';
        const htmlContent = marked.parse(markdownContent);
        reportContent.innerHTML = htmlContent;

        // 更新下载按钮事件
        // 先移除旧的监听器（如果有），最简单的方法是克隆节点
        const oldBtn = document.getElementById('download-btn');
        const newBtn = oldBtn.cloneNode(true);
        oldBtn.parentNode.replaceChild(newBtn, oldBtn);

        newBtn.addEventListener('click', () => {
             // 获取格式化内容
             const contentWithStyles = `
                <style>
                    h1 { text-align:center; font-size:28px; color:#16baaa; }
                    h2 { color:#16baaa; font-size:22px; }
                    p { text-indent:2em; margin:0.8em 0; }
                    table { border-collapse:collapse; width:100%; }
                    td, th { border:1px solid #ddd; padding:8px; }
                </style>
                ${htmlContent}
            `;

            // 转换为Word文档
            const converted = htmlDocx.asBlob(contentWithStyles);

            // 下载文件
            const title = reportData && reportData.title ? reportData.title : '监督报告';
            const date = reportData && reportData.date ? reportData.date : new Date().toLocaleDateString();
            saveAs(converted, `${title}-${date}.docx`);
        });
    }

    // 新增生成报告按钮监听
    document.getElementById('generate-btn').addEventListener('click', () => {
        const userInput = document.getElementById('context-input').value;
        currentQuery = userInput;

        LoadingBar.start(); // 显示加载进度条
        var index = msgbox('正在撰写报告，请稍后...', 16, false, 0);
        api.generateSupervisionReport(review_session_id, userInput)
            .then(res => {
                currentReportResult = res;
                $('#save-btn').show();
                
                renderReport(res.markdown_content, res.report);
                
                succeed('撰写完毕');
                // 移除加载提示
                LoadingBar.finish();
            })
            .catch(err => {
                console.error('报告加载失败:', err);
                reportContent.innerHTML = '<div class="layui-red">报告加载失败，请稍后重试</div>';
            }).finally(() => {
                LoadingBar.finish();
                layer.close(index);
            })
    });

    // 保存按钮监听
    $('#save-btn').click(async function() {
        if (!currentReportResult) return;
        
        try {
            await api.saveReport({
                review_session_id: review_session_id,
                query: currentQuery,
                title: currentReportResult.report.title,
                markdown_content: currentReportResult.markdown_content,
                report_data: currentReportResult.report
            });
            succeed('保存成功');
            loadSavedReports(); // 刷新列表
        } catch (error) {
            console.error(error);
            fail('保存失败: ' + (error.message || '未知错误'));
        }
    });

    // 加载已保存的报告
    function loadSavedReports() {
        if (!review_session_id) return;
        api.getSavedReports(review_session_id).then(res => {
            table.render({
                elem: '#saved-reports-table',
                data: res,
                cols: [[
                    {field: 'id', title: 'ID', width: 80, sort: true},
                    {field: 'title', title: '报告标题', minWidth: 200},
                    {field: 'query', title: '指导意见', minWidth: 200},
                    {field: 'created_at', title: '创建时间', width: 180, sort: true},
                    {title: '操作', width: 150, templet: function(d){
                        return '<a class="layui-btn layui-btn-xs" lay-event="view">查看</a><a class="layui-btn layui-btn-danger layui-btn-xs" lay-event="del">删除</a>';
                    }}
                ]],
                page: true,
                limit: 10
            });
        }).catch(err => console.error("加载历史记录失败", err));
    }

    // 监听表格工具条
    table.on('tool(saved-reports-table)', function(obj){
        var data = obj.data;
        if(obj.event === 'del'){
            layer.confirm('确认删除？', function(index){
                api.deleteSavedReport(data.id).then(() => {
                    obj.del();
                    layer.close(index);
                    succeed('删除成功');
                }).catch(err => fail('删除失败:' + err.message));
            });
        } else if(obj.event === 'view'){
            renderReport(data.markdown_content, data.report_data);
            // 滚动到报告区域
            document.getElementById('report-container').scrollIntoView({ behavior: 'smooth' });
        }
    });

    loadSavedReports();
});