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

// 全局变量存储图表实例
let disposeChart = null;

layui.use(function () {
    var form = layui.form,
        laytpl = layui.laytpl,
        layer = layui.layer,
        laydate = layui.laydate,
        table = layui.table,
        $ = layui.$;

    // 初始化图表
    initChart();

    // 添加跨窗口消息监听器
    window.addEventListener('message', function (e) {
        if (e.data === 'refreshRiskItems') {
            // 列表和统计刷新
            renderRiskItems();
            renderRiskItemStats();
        }
    });

    const myOptions = {
        url: `${API_BASE_URL}/risks/?review_session_id=${review_session_id}`,
        headers: getHeaders(),
        css: [ // 设置单元格样式
            // 取消默认的溢出隐藏，并设置适当高度
            '.layui-table-cell{height: 50px; line-height: 40px;}',
            '.layui-table-cell .layui-colorpicker{width: 38px; height: 38px;}',
            '.layui-table-cell select{height: 36px; padding: 0 5px;}'
        ].join(''),
        toolbar: '#toolbar',
        height: '600',
        page: true,
        done: function (res, curr, count) {
            var options = this;
            table.getRowData = function (tableId, elem) {
                var index = $(elem).closest('tr').data('index');
                return table.cache[tableId][index] || {};
            };
            laydate.render({
                elem: '.laydate-demo',
                done: function (value, date, endDate) {
                    var data = table.getRowData(options.id, this.elem); // 获取当前行数据(如 id 等字段，以作为数据修改的索引)
                    // 更新数据中对应的字段
                    data.deadline = value;
                }
            });

            // layui form select 事件
            form.on('select(select-demo)', function (obj) {
                var value = obj.value; // 获取选中项 value
                // 获取当前行数据(如 id 等字段，以作为数据修改的索引)
                var data = table.getRowData(options.id, obj.elem);
                // 更新数据中对应的字段
                data.is_rectified = value;
            });
        }
    };

    // 初始化图表函数
    function initChart() {
        const chartDom = document.getElementById('dispose-chart');
        if (chartDom && window.echarts) {
            disposeChart = window.echarts.init(chartDom);
            
            // 优化后的图表配置，颜色与问题清单统一
            const option = {
                tooltip: {
                    trigger: 'item',
                    formatter: '{a} <br/>{b}: {c} ({d}%)',
                    backgroundColor: 'rgba(50,50,50,0.9)',
                    borderColor: '#333',
                    textStyle: {
                        color: '#fff'
                    }
                },
                legend: {
                    orient: 'horizontal',
                    bottom: '5%',
                    left: 'center',
                    textStyle: {
                        fontSize: 12,
                        color: '#666'
                    },
                    itemWidth: 12,
                    itemHeight: 12
                },
                series: [
                    {
                        name: '处置情况',
                        type: 'pie',
                        radius: ['40%', '75%'],
                        center: ['50%', '45%'],
                        avoidLabelOverlap: false,
                        itemStyle: {
                            borderRadius: 0,
                            borderColor: '#fff',
                            borderWidth: 2
                        },
                        label: {
                            show: true,
                            position: 'outside',
                            formatter: '{b}\n{c}个 ({d}%)',
                            fontSize: 11,
                            color: '#666'
                        },
                        labelLine: {
                            show: true,
                            length: 15,
                            length2: 10
                        },
                        data: [
                            { value: 0, name: '未处置', itemStyle: { color: '#FFB800' } },
                            { value: 0, name: '人工核实', itemStyle: { color: '#FA8C16' } },
                            { value: 0, name: '形成底稿', itemStyle: { color: '#FF4D4F' } },
                            { value: 0, name: '移交线索', itemStyle: { color: '#722ED1' } },
                            { value: 0, name: '忽略', itemStyle: { color: 'rgb(72,177,255)' } }
                        ],
                        emphasis: {
                            itemStyle: {
                                shadowBlur: 10,
                                shadowOffsetX: 0,
                                shadowColor: 'rgba(0, 0, 0, 0.5)'
                            }
                        }
                    }
                ]
            };
            
            disposeChart.setOption(option);
            
            // 监听窗口大小变化
            window.addEventListener('resize', function () {
                if (disposeChart) {
                    disposeChart.resize();
                }
            });
        }
    }

    // 更新图表数据
    function updateChart(statsData) {
        if (disposeChart && statsData) {
            const option = {
                series: [
                    {
                        data: [
                            { value: statsData.pending_count || 0, name: '未处置', itemStyle: { color: '#FFB800' } },
                            { value: statsData.verified_count || 0, name: '人工核实', itemStyle: { color: '#FA8C16' } },
                            { value: statsData.manuscript_count || 0, name: '形成底稿', itemStyle: { color: '#FF4D4F' } },
                            { value: statsData.accepted_count || 0, name: '移交线索', itemStyle: { color: '#722ED1' } },
                            { value: statsData.rejected_count || 0, name: '忽略', itemStyle: { color: 'rgb(72,177,255)' } }
                        ]
                    }
                ]
            };
            disposeChart.setOption(option);
        }
    }

    // 渲染风险清单函数
    const renderRiskItems = () => {
        table.init('dispose', myOptions);
    };

    // 初始化风险清单
    renderRiskItems();

    // 监听表格上方按钮事件
    table.on('toolbar(dispose)', function (obj) {
        var id = obj.config.id;
        var checkStatus = table.checkStatus(id);
        var othis = lay(this);
        if (!checkStatus.data.length) {
            return layer.msg('请选择要操作的数据');
        }
        switch (obj.event) {
            case 'manual':
                var data = checkStatus.data;
                data = data.map(item => {
                    item.status = '人工核实';
                    return item;
                });
                updateRiskItems(data, review_session_id);
                break;
            case 'transfer':
                var data = checkStatus.data;
                data = data.map(item => {
                    item.status = '移交线索';
                    return item;
                });
                updateRiskItems(data, review_session_id);
                break;
            case 'draft':
                var data = checkStatus.data;
                data = data.map(item => {
                    item.status = '形成底稿';
                    return item;
                });
                updateRiskItems(data, review_session_id);
                // handleGenerateDraft();
                break;
            case 'ignore':
                var data = checkStatus.data;
                data = data.map(item => {
                    item.status = '忽略';
                    return item;
                });
                updateRiskItems(data, review_session_id);
                break;
            case 'save':
                var data = Object.values(table.cache[id]);
                console.log(data);
                updateRiskItems(data, review_session_id);
                break;
        };
    });

    // 监听行内事件
    table.on('tool(dispose)', function (obj) {
        var data = obj.data;
        if (obj.event === 'preview') {
            handlePreview(data);
        }
        // 直接打开底稿
        if (obj.event === 'draftFile') {
            handleGenerateDraft(data.id);
        }
    });

    // 封装函数：更新风险项
    function updateRiskItems(riskItems, review_session_id) {
        // console.log(riskItems);
        riskItems.forEach(item => {
            // 解构出必要参数
            const { id, ...riskData } = item;
            // 调用 API 接口
            api.updateRiskItem(review_session_id, id, riskData)
                .then(res => {
                    // 强制刷新表格
                    table.reloadData('dispose');
                    // 刷新统计信息和图表
                    renderRiskItemStats();
                })
                .catch(error => {
                    fail(error.message);
                });
        });
        succeed('更新成功');
    }

    table.on('sort(dispose)', function(obj){
        if(obj.field === 'status') { //TODO:无效
            const statusPriority = {
                '未处置': 1,
                '人工核实': 2,
                '形成底稿': 3,
                '移交线索': 4,
                '忽略': 5
            };
            
            // 获取当前表格数据
            const tableData = table.cache['dispose'] || [];
            
            // 自定义排序
            const sortedData = [...tableData].sort((a, b) => {
                const priorityA = statusPriority[a.status] || 999;
                const priorityB = statusPriority[b.status] || 999;
                
                if (obj.type === 'asc') {
                    return priorityA - priorityB;
                } else {
                    return priorityB - priorityA;
                }
            });
            
            // 重新加载表格数据
            table.reloadData('dispose', {
                data: sortedData,
                initSort: obj
            });
        } else {
            // 其他字段使用默认排序
            table.reloadData('dispose', {
                initSort: obj
            });
        }
    });

    // 生成底稿
    const handleGenerateDraft = (id) => {
        LoadingBar.start();
        msgbox('正在加载底稿', 16, 1000, 0);
        setTimeout(function () {
            LoadingBar.finish();
            layer.open({
                type: 2,
                title: '预览内容',
                area: ['600px', '600px'], 
                maxmin: true,
                shade: 0.3,
                shadeClose: true,
                content: './papers.html',
                success: function (layero, index) {
                    layer.full(index); // 在层成功弹出后，将其最大化
                }
            });
        }, 2000);
    };

    // 自定义问题清单
    form.on('submit(submit)', function (data) {
        var field = data.field; // 获取表单字段值
        // 将评审会话ID加入表单字段
        field.review_session_id = review_session_id;
        layer.confirm('确定要保存吗？', {
            icon: 3,
            title: '提示'
        }, function (index) {
            LoadingBar.start();
            api.createRiskItem(review_session_id, field).then(res => {
                succeed('保存成功');
                renderRiskItems();
                renderRiskItemStats(); // 刷新统计和图表
            }).catch(err => {
                fail(err.message);
            }).finally(() => {
                LoadingBar.finish();
                layer.close(index);
            });
        });
        return false; // 阻止默认 form 跳转
    });

    $('#create-dispose').click(() => {
        layer.open({
            type: 2,
            area: ['766px', '567px'],
            content: './create-dispose.html',
            title: '自定义问题清单',
            fixed: false, // 不固定
            maxmin: true,
            shadeClose: true,
            anim: 'slideDown',
            moveOut: true
        });
    })

    // 统计信息函数封装
    function renderRiskItemStats() {
        LoadingBar.start();
        api.getRiskItemStats(review_session_id).then(function (res) {
            // 更新数字显示
            document.getElementById('pending_count').innerText = res.pending_count;
            document.getElementById('verified_count').innerText = res.verified_count;
            document.getElementById('total_count').innerText = res.total_count;
            document.getElementById('accepted_count').innerText = res.accepted_count;
            document.getElementById('rejected_count').innerText = res.rejected_count;
            document.getElementById('manuscript_count').innerText = res.manuscript_count;
            
            // 计算处置进度
            const totalCount = res.total_count || 0;
            const processedCount = (res.verified_count || 0) + (res.manuscript_count || 0) + (res.accepted_count || 0);
            const processedRatio = totalCount > 0 ? Math.round((processedCount / totalCount) * 100) : 0;
            
            // 更新进度条和百分比显示
            const processedRatioElement = document.getElementById('processed-ratio');
            const progressBar = document.getElementById('progress-bar');
            
            if (processedRatioElement) {
                processedRatioElement.innerText = processedRatio + '%';
            }
            
            if (progressBar) {
                progressBar.setAttribute('lay-percent', processedRatio + '%');
                progressBar.style.width = processedRatio + '%';
                
                // 确保进度条样式正确应用
                if (processedRatio > 0) {
                    progressBar.style.background = 'linear-gradient(to right, #52c41a, #73d13d)';
                } else {
                    progressBar.style.background = '#f0f0f0';
                }
            }
            
            // 更新图表
            updateChart(res);
        }).catch(error => {
            fail(error.message);
        }).finally(() => {
            LoadingBar.finish();
        });
    }
    // 预览处理函数
    const handlePreview = (data) => {
        // 使用 laytpl 模板引擎渲染数据
        const tpl = `
            <div style="padding: 20px;">
                <fieldset class="layui-elem-field">
                    <legend>详情</legend>
                    <div class="layui-field-box">
                        <table class="layui-table">
                            <colgroup>
                                <col width="140">
                                <col>
                            </colgroup>
                            <tbody>
                                <tr>
                                    <td>标题</td>
                                    <td>{{ d.title || '' }}</td>
                                </tr>
                                <tr>
                                    <td>单位</td>
                                    <td>{{ d.company || '' }}</td>
                                </tr>
                                <tr>
                                    <td>问题描述</td>
                                    <td>{{ d.description || '' }}</td>
                                </tr>
                                <tr>
                                    <td>问题金额(万元)</td>
                                    <td>{{ d.amount || 0 }}</td>
                                </tr>
                                <tr>
                                    <td>是否整改</td>
                                    <td>{{# if(d.is_rectified) { }}是{{# } else { }}否{{# } }}</td>
                                </tr>
                                <tr>
                                    <td>整改期限</td>
                                    <td>{{ layui.util.toDateString(d.deadline, 'yyyy-MM-dd') }}</td>
                                </tr>
                                <tr>
                                    <td>整改的具体措施及情况说明</td>
                                    <td>{{ d.rectification_measures || '' }}</td>
                                </tr>
                                <tr>
                                    <td>处置情况</td>
                                    <td>{{ d.status || '' }}</td>
                                </tr>
                            </tbody>
                        </table>
                    </div>
                </fieldset>
            </div>
        `;

        // 编译模板并渲染数据
        const render = layui.laytpl(tpl).render(data);

        // 弹出层配置
        layer.open({
            type: 1,
            title: '预览',
            area: ['800px', '650px'],
            content: render,
            scrollbar: true,
            btn: ['关闭'],
            yes: function (index) {
                layer.close(index);
            }
        });
    };

    // 调用统计函数
    renderRiskItemStats();
})
