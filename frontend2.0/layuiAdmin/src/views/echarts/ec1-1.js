import opt from './ec-loading.js';  

document.getElementById('generate-btn').addEventListener('click', function () {
    var chartDom = document.getElementById('ec1-1');
    var myChart = echarts.init(chartDom);
    var option;
    option = {
        title: {
            text: '2024年化学药剂采购量供应商统计',
            left: 'center',
            textStyle: {
                fontSize: 18,
                fontWeight: 'bold'
            }
        },
        tooltip: {
            trigger: 'axis',
            axisPointer: {
                type: 'shadow'
            },
            formatter: function (params) {
                let result = params[0].name + '<br/>';
                params.forEach(function (item) {
                    if (item.value > 0) {
                        result += item.marker + item.seriesName + ': ' + item.value + '吨<br/>';
                    }
                });
                return result;
            }
        },
        legend: {
            data: ['大庆油田开普化工有限公司', '大庆华营化工有限公司', '大庆市富杰化工有限公司', '大庆油田水务工程技术有限公司', '大庆桦为环境工程有限公司'],
            top: 30,
            textStyle: {
                fontSize: 10
            }
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '15%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            data: [
                '解堵剂',
                '破乳剂',
                '分离剂',
                '硫化物去除剂',
                '洗井液',
                '降粘剂',
                '缓蚀剂',
                '地层清洗剂',
                '防垢剂',
                '助洗剂',
                '杀菌剂'
            ],
            axisLabel: {
                fontSize: 10,
                interval: 0
            }
        },
        yAxis: {
            type: 'value',
            name: '采购量(吨)',
            axisLabel: {
                formatter: '{value}'
            }
        },
        series: [
            {
                name: '大庆油田开普化工有限公司',
                type: 'bar',
                stack: 'total',
                data: [8775, 1915, 0, 1000, 0, 0, 0, 756, 600, 0, 195],
                itemStyle: {
                    color: '#5470c6'
                }
            },
            {
                name: '大庆华营化工有限公司',
                type: 'bar',
                stack: 'total',
                data: [0, 0, 0, 0, 960, 910, 850, 0, 0, 0, 0],
                itemStyle: {
                    color: '#91cc75'
                }
            },
            {
                name: '大庆市富杰化工有限公司',
                type: 'bar',
                stack: 'total',
                data: [0, 2315, 1410, 0, 0, 0, 0, 0, 0, 0, 0],
                itemStyle: {
                    color: '#fac858'
                }
            },
            {
                name: '大庆油田水务工程技术有限公司',
                type: 'bar',
                stack: 'total',
                data: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 253],
                itemStyle: {
                    color: '#ee6666'
                }
            },
            {
                name: '大庆桦为环境工程有限公司',
                type: 'bar',
                stack: 'total',
                data: [0, 0, 0, 0, 0, 0, 0, 0, 0, 450, 0],
                itemStyle: {
                    color: '#73c0de'
                }
            }
        ],
        "toolbox": {
            "show": true,
            "orient": "vertical",
            "left": "right",
            "top": "center",
            "feature": {
                "mark": { "show": true },
                "dataView": { "show": true, "readOnly": false, "title": "数据视图" },
                "magicType": { "show": true, "type": ["line", "bar", "stack", "tiled"], "title": { "line": "折线图", "bar": "柱状图", "stack": "堆叠", "tiled": "平铺" } },
                "restore": { "show": true, "title": "还原" },
                "saveAsImage": { "show": true, "title": "保存图片" }
            }
        },
        "dataZoom": [
            {
                "type": "inside",
                "xAxisIndex": [0],
                "filterMode": "filter"
            },
            {
                "type": "slider",
                "xAxisIndex": [0],
                "filterMode": "filter",
                "bottom": 30
            }
        ]
    };
    opt && myChart.setOption(opt);
    // 保存原始配置
    const originalOption = JSON.parse(JSON.stringify(option));

    setTimeout(function () {
        myChart.clear();  // 清除加载动画
        myChart.setOption(originalOption);
    }, 800 + Math.random() * 1700);

    // 正确绑定ECharts工具栏事件
    myChart.on('restore', function () {
        // 直接应用原始配置，不显示加载动画
        myChart.setOption(originalOption);
    });
});
