import * as config from '../../../../../assets/js/config.js';
import ApiClient from '../../../../../assets/js/api.js';
import LoadingBar from '../../../../../assets/js/loadingBar.js';
const api = ApiClient;
const {
    setToken = () => { },
    msgbox = (msg) => console.log(msg),
    succeed = (res) => res,
    fail = (err) => console.error(err)
} = config || {};
// 登录功能封装
function doLogin() {
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    LoadingBar.start();
    msgbox('正在连接服务器', 16, 30000, 0);
    api.login(username, password).then(res => {
        setToken(res.access_token);
        succeed('验证成功，正在跳转');
        localStorage.setItem('username', username);
        setTimeout(() => {
            window.location.href = '../../views/index.html'
        }, 1000);
    }).catch((error) => {
        fail(error.message);
    }).finally(() => {
        LoadingBar.finish();
    });
}

// 注册功能封装
// function doRegister() {
//     const username = document.getElementById('regUsername').value;
//     const email = document.getElementById('regEmail').value;
//     const password = document.getElementById('regPassword').value;
//     const confirmPassword = document.getElementById('regConfirmPassword').value;
//     const userData = { username, email, password };
//     if (password !== confirmPassword) {
//         fail('两次密码输入不一致');
//         return;
//     }

//     msgbox('正在提交注册信息', 16, 30000, 0);
//     api.register(userData).then(res => {
//         succeed('注册成功，请登录');
//         setTimeout(() => {
//             location.reload(); // 刷新页面回到登录状态
//         }, 1500);
//     }).catch(error => {
//         fail(error.message);
//     });
// }

// 绑定表单提交事件
document.getElementById('loginForm').addEventListener('submit', function (e) {
    e.preventDefault(); // 阻止默认表单提交
    doLogin();
});

// 绑定注册表单提交事件
// document.getElementById('registerForm').addEventListener('submit', function (e) {
//     e.preventDefault();
//     doRegister();
// });