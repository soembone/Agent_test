import * as config from '../../../../assets/js/config.js';
import ApiClient from '../../../../assets/js/api.js';
const {
    API_BASE_URL = '',
    getToken = () => { },
    setToken = () => { },
    msgbox = (msg) => console.log(msg),
    succeed = (res) => res,
    fail = (err) => console.error(err)
} = config || {};
const api = ApiClient;
layui.use('form', function () {
    var form = layui.form;
    var $ = layui.$;
    form.on('submit(reset)', function (data) {
        var newPassword = $('#newPassword').val();
        var reNewPassword = $('#reNewPassword').val();
        // 密码一致性校验
        if (newPassword !== reNewPassword) {
            fail("两次输入的密码不一致");
            return false;
        }
        msgbox('正在连接服务器...', 16, 30000, 0);
        api.resetPassword(newPassword).then(res => {
            succeed('修改成功');
            $('#newPassword').val('');
            $('#reNewPassword').val('');
        }).catch((error) => {
            fail(error.message);
            // layui.$('form')[0].reset();
            // layui.$('#username').focus();
        });
        return false;
    });
});