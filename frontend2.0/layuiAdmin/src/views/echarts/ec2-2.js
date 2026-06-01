import opt from './ec-loading.js';
document.getElementById('generate-btn').addEventListener('click', function () {
    var chartDom = document.getElementById('ec2-2');
    var myChart = echarts.init(chartDom);
    var option;

    option = {
        title: {
            text: '2024年药剂使用金额统计分析',
            subtext: '按金额占比分布',
            left: 'center',
            textStyle: {
                fontSize: 18,
                fontWeight: 'bold'
            }
        },
        tooltip: {
            trigger: 'item',
            formatter: function (params) {
                return `${params.name}<br/>金额: ¥${params.value.toLocaleString()}<br/>占比: ${params.percent}%`;
            }
        },
        legend: {
            type: 'scroll',
            orient: 'vertical',
            right: 10,
            top: 20,
            bottom: 100, 
            data: [
                '破乳剂', '杀菌剂', '解堵剂', '缓蚀剂',
                '防垢剂', '分离剂', '降粘剂', '洗井液',
                '地层清洗剂', '硫化物去除剂', '助洗剂'
            ]
        },
        series: [
            {
                name: '药剂使用统计',
                type: 'pie',
                radius: ['20%', '70%'],
                center: ['40%', '50%'],
                roseType: 'area',
                itemStyle: {
                    borderRadius: 8,
                    borderColor: '#fff',
                    borderWidth: 2
                },
                label: {
                    show: true,
                    formatter: '{b}\n{d}%',
                    fontSize: 10
                },
                emphasis: {
                    label: {
                        show: true,
                        fontSize: 12,
                        fontWeight: 'bold'
                    },
                    itemStyle: {
                        shadowBlur: 10,
                        shadowOffsetX: 0,
                        shadowColor: 'rgba(0, 0, 0, 0.5)'
                    }
                },
                data: [
                    { value: 32870261.1, name: '破乳剂' },
                    { value: 19148000, name: '杀菌剂' },
                    { value: 15564945, name: '解堵剂' },
                    { value: 10741594.5, name: '缓蚀剂' },
                    { value: 7938000, name: '防垢剂' },
                    { value: 7459280.7, name: '分离剂' },
                    { value: 6471465, name: '降粘剂' },
                    { value: 5494656, name: '洗井液' },
                    { value: 4460400, name: '地层清洗剂' },
                    { value: 3837450, name: '硫化物去除剂' },
                    { value: 2120971.5, name: '助洗剂' }
                ]
            }
        ],
        color: [
            '#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7',
            '#DDA0DD', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E9', '#F8C471'
        ],
        "toolbox": {
            "show": true,
            "orient": "vertical",
            "right": 15, 
            "bottom": 20, 
            "feature": {
                "mark": { "show": true },
                "dataView": { "show": true, "readOnly": false, "title": "数据视图" },
                "magicType": { "show": true, "type": ["line", "bar", "stack", "tiled"], "title": { "line": "折线图", "bar": "柱状图", "stack": "堆叠", "tiled": "平铺" } },
                "restore": { "show": true, "title": "还原" },
                "saveAsImage": { "show": true, "title": "保存图片" }
            }
        },
    };

    opt && myChart.setOption(opt);
    setTimeout(function () {
        myChart.clear();  // 清除加载动画
        option && myChart.setOption(option);
    }, 300 + Math.random() * 1700);  // 修改为300-2000ms随机延迟
});