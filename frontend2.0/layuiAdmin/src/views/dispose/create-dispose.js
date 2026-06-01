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
    var form = layui.form,
        layer = layui.layer,
        laydate = layui.laydate,
        $ = layui.$;

    // 初始化日期选择器
    laydate.render({
        elem: '#deadline',
        type: 'date',
        format: 'yyyy-MM-dd'
    });

    form.on('submit(submit)', function (data) {
        var field = data.field; // 获取表单字段值
        // 新增属性：将评审会话ID加入表单字段
        field.review_session_id = review_session_id;
        
        // 数据类型转换
        if (field.amount) {
            field.amount = parseFloat(field.amount);
        }
        
        layer.confirm('确定要保存吗？', {
            icon: 3,
            title: '提示'
        }, function (index) {
            LoadingBar.start();
            api.createRiskItem(review_session_id, field).then(res => {
                succeed('保存成功');
                window.parent.postMessage('refreshRiskItems', window.parent.location.href);
                setTimeout(() => {
                    var dex = parent.layer.getFrameIndex(window.name); // 获取当前弹窗索引
                    parent.layer.close(dex); // 关闭当前弹窗
                }, 1000);
            }).catch(err => {
                fail(err.message);
            }).finally(() => {
                LoadingBar.finish();
                layer.close(index);
            });
        });
        return false; // 阻止默认 form 跳转
    });
});