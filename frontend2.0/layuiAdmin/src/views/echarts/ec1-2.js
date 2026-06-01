import opt from './ec-loading.js';
document.getElementById('generate-btn').addEventListener('click', function () {
    var chartDom = document.getElementById('ec1-2');
    var myChart = echarts.init(chartDom);
    var option;

    option = {
        title: {
            text: '2023-2024年药剂需求量对比',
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
                    result += item.marker + item.seriesName + '：' + item.value + ' 吨<br/>';
                });
                return result;
            }
        },
        legend: {
            data: ['2023年计划需求量', '2024年计划需求量'],
            top: '10%'
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '15%',
            top: '20%',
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
                interval: 0,
                fontSize: 10
            }
        },
        yAxis: {
            type: 'value',
            name: '需求量（吨）',
            nameTextStyle: {
                fontSize: 12
            },
            axisLabel: {
                formatter: '{value}'
            }
        },
        series: [
            {
                name: '2023年计划需求量',
                type: 'bar',
                data: [10555, 5750, 1515, 650, 800, 577, 1200, 580, 930, 1600, 1122.5],
                itemStyle: {
                    color: '#5470c6'
                },
                barWidth: '35%'
            },
            {
                name: '2024年计划需求量',
                type: 'bar',
                data: [8775, 4230, 1410, 1000, 960, 910, 850, 756, 600, 450, 448],
                itemStyle: {
                    color: '#91cc75'
                },
                barWidth: '35%'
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
    }, 300 + Math.random() * 1700);

    // 正确绑定ECharts工具栏事件
    myChart.on('restore', function () {
        // 直接应用原始配置，不显示加载动画
        myChart.setOption(originalOption);
    });
});