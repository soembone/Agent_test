import opt from './ec-loading.js';
document.getElementById('generate-btn').addEventListener('click', function () {
    var chartDom = document.getElementById('ec2-1');
    var myChart = echarts.init(chartDom);
    var option;

    option = {
        title: {
            text: '2023-2024年药剂单价变化',
            left: 'center',
            textStyle: {
                fontSize: 18,
                fontWeight: 'bold'
            }
        },
        tooltip: {
            trigger: 'axis',
            formatter: function (params) {
                let result = params[0].name + '<br/>';
                params.forEach(function (item) {
                    result += item.marker + item.seriesName + ': ' + (item.value > 0 ? '+' : '') + item.value.toFixed(2) + '%<br/>';
                });
                return result;
            }
        },
        legend: {
            data: ['涨跌幅'],
            top: 30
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
                '杀菌剂',
                '解堵剂',
                '缓蚀剂',
                '破乳剂',
                '硫化物去除剂',
                '防垢剂',
                '降粘剂',
                '地层清洗剂',
                '分离剂',
                '洗井液',
                '助洗剂'
            ],
            axisLabel: {
                fontSize: 10
            }
        },
        yAxis: {
            type: 'value',
            name: '涨跌幅（%）',
            axisLabel: {
                formatter: '{value}%'
            },
            splitLine: {
                show: true,
                lineStyle: {
                    type: 'dashed'
                }
            }
        },
        series: [
            {
                name: '涨跌幅',
                type: 'bar',
                data: [24.29, 19.52, 2.95, 2.96, 2.54, 0, 0, 0, 0, -2.01, -2.02],
                itemStyle: {
                    color: function (params) {
                        return params.value >= 0 ? '#ee6666' : '#91cc75';
                    }
                },
                label: {
                    show: true,
                    position: 'top',
                    formatter: function (params) {
                        return (params.value > 0 ? '+' : '') + params.value.toFixed(2) + '%';
                    }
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
                "magicType": { "show": true, "type": ["line", "bar"], "title": { "line": "折线图", "bar": "柱状图" } },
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
    }, 300 + Math.random() * 1700);

    // 正确绑定ECharts工具栏事件
    myChart.on('restore', function () {
        // 直接应用原始配置，不显示加载动画
        myChart.setOption(originalOption);
    });
});