import LoadingBar from '../../../../assets/js/loadingBar.js';
import ApiClient from '../../../../assets/js/api.js';

// 获取所有图表容器ID
const chartIds = ['ec1-1'];
const charts = new Array(1).fill(null);

function initCharts() {
    chartIds.forEach((id, index) => {
        const dom = document.getElementById(id);
        if (dom) {
            let instance = echarts.getInstanceByDom(dom);
            if (!instance) {
                instance = echarts.init(dom);
            }
            charts[index] = instance;
        }
    });
}

// 统一监听窗口resize事件
window.addEventListener('resize', function () {
    charts.forEach(chart => {
        chart && chart.resize();
    });
});

// 获取URL参数
function getQueryParam(name) {
    const urlParams = new URLSearchParams(window.location.search);
    return urlParams.get(name);
}

layui.use(['layer', 'table'], function () {
    var layer = layui.layer,
        table = layui.table,
        $ = layui.$;
        
    const reviewSessionId = getQueryParam('id') || 99;

    $('#plan').click(function () {
        layer.confirm('确定要移至生成页面吗？', {
            icon: 3,
            title: '提示'
        }, function (index) {
            LoadingBar.start();
            setTimeout(() => {
                LoadingBar.finish();
                // 发送消息给父页面，要求高亮“计划”菜单项
                window.parent.postMessage({ action: 'highlight-menu', target: 'plan/plan.html' }, window.parent.location.href);
                // 执行跳转
                window.location.href = '../plan/plan.html';
            }, 2000)
            layer.close(index);
        });
    });
    // 获取报告容器
    const reportContent = document.getElementById('report-content');
    
    // 当前生成的图表数据缓存
    let currentChartData = null;
    let currentQuery = '';

    // 初始化已保存的图表列表
    loadSavedCharts();

    // 新增生成报告按钮监听
    document.getElementById('generate-btn').addEventListener('click', async () => {
        const userInput = document.getElementById('context-input').value;
        currentQuery = userInput;
        
        if (!userInput) {
            layer.msg('请输入生成图表指导意见');
            return;
        }

        LoadingBar.start(); // 显示加载进度条
        var index = layer.msg('正在生成图表，请稍后...', {
            icon: 16,
            shade: 0.01,
            time: 0
        });

        try {
            // 调用后端API
            const responseData = await ApiClient.generateChart(reviewSessionId, userInput);
            
            LoadingBar.finish();
            layer.close(index);

            // ApiClient如果不抛出异常，说明code===0
            if (responseData) {
                // 缓存数据
                currentChartData = responseData;
                $('#save-btn').show();

                // 显示报告容器
                showReportContainer();
                
                const option = responseData.echarts_option;
                if (option) {
                    // 清空所有图表
                    charts.forEach(c => c && c.clear());
                    // 在第一个图表中显示
                    if(charts[0]) charts[0].setOption(option);
                    layer.msg('图表生成成功');
                } else {
                    layer.msg('未生成有效的图表配置');
                }
            } else {
                layer.msg('生成失败: 返回数据为空');
            }
        } catch (error) {
            LoadingBar.finish();
            layer.close(index);
            console.error(error);
            layer.msg('请求出错: ' + (error.message || '未知错误'));
        }

    });
    // 保存按钮监听
    $('#save-btn').click(async function() {
        if (!currentChartData) return;
        
        try {
            await ApiClient.saveChart({
                review_session_id: reviewSessionId,
                query: currentQuery,
                sql_query: currentChartData.sql_query,
                echarts_option: currentChartData.echarts_option
            });
            layer.msg('保存成功');
            loadSavedCharts(); // 刷新列表
        } catch (error) {
            console.error(error);
            layer.msg('保存失败: ' + (error.message || '未知错误'));
        }
    });

    // 加载已保存的图表
    async function loadSavedCharts() {
        try {
            const chartList = await ApiClient.getSavedCharts(reviewSessionId);
            layui.table.render({
                elem: '#saved-charts-table',
                data: chartList,
                cols: [[
                    {field: 'id', title: 'ID', width: 80, sort: true},
                    {field: 'query', title: '分析指令', minWidth: 200},
                    {field: 'created_at', title: '创建时间', width: 180, sort: true},
                    {title: '操作', width: 150, templet: function(d){
                        return '<a class="layui-btn layui-btn-xs" lay-event="view">查看</a><a class="layui-btn layui-btn-danger layui-btn-xs" lay-event="del">删除</a>';
                    }}
                ]],
                page: true,
                limit: 10
            });
        } catch (error) {
            console.error('加载历史记录失败:', error);
        }
    }

    // 监听表格工具条
    layui.table.on('tool(saved-charts-table)', function(obj){
        var data = obj.data;
        if(obj.event === 'del'){
            layer.confirm('确认删除？', function(index){
                ApiClient.deleteSavedChart(data.id).then(() => {
                    obj.del();
                    layer.close(index);
                    layer.msg('删除成功');
                }).catch(err => {
                    layer.msg('删除失败: ' + err.message);
                });
            });
        } else if(obj.event === 'view'){
            // 查看图表
            showReportContainer();
            // 清空所有
            charts.forEach(c => c && c.clear());
            // 设置Option
            if(charts[0] && data.echarts_option) {
                charts[0].setOption(data.echarts_option);
                // 滚动到图表位置
                document.getElementById('report-container').scrollIntoView({behavior: 'smooth'});
            }
        }
    });

    // 在显示图表容器时触发resize事件
    function showReportContainer() {
        const container = document.getElementById('report-container');
        $('#report-container').show();
        $('#plan').show();
        
        initCharts(); // 初始化图表

        // 触发窗口resize事件让ECharts重新计算尺寸
        window.dispatchEvent(new Event('resize'));
    }
});



