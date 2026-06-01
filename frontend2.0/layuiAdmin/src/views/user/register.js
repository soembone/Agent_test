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

// 注册功能封装
function doRegister() {
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    const repassword = document.getElementById('repassword').value;
    const userData = { username, password };
    if (password !== repassword) {
        fail('两次密码输入不一致');
        return;
    }
    LoadingBar.start();
    msgbox('正在提交注册信息', 16, 30000, 0);
    api.register(userData).then(res => {
        succeed('注册成功，请登录');
        setTimeout(() => {
            location.href = '../login/login.html'; // 回到登录
        }, 1500);
    }).catch(error => {
        fail(error.message);
    }).finally(() => {
        LoadingBar.finish();
    });
}

// 绑定注册表单提交事件
document.getElementById('registerForm').addEventListener('submit', function (e) {
    e.preventDefault();
    doRegister();
});