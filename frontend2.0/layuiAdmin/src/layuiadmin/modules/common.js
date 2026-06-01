/**

 @Name：layuiAdmin 公共业务
 @Author：贤心
 @Site：http://www.layui.com/admin/
 @License：LPPL
    
 */

layui.define(function (exports) {
  var $ = layui.$
    , layer = layui.layer
    , laytpl = layui.laytpl
    , setter = layui.setter
    , view = layui.view
    , admin = layui.admin

  //公共业务的逻辑处理可以写在此处，切换任何页面都会执行
  //……



  //退出
  admin.events.logout = function () {
    //执行退出接口
    // admin.req({
    //   url: layui.setter.base + 'json/user/logout.js'
    //   , type: 'get'
    //   , data: {}
    //   , done: function (res) { //这里要说明一下：done 是只有 response 的 code 正常才会执行。而 succese 则是只要 http 为 200 就会执行

    //     //清空本地记录的 token，并跳转到登入页
    //     admin.exit(function () {
    //       location.href = '../views/login/login.html';
    //     });
    //   }
    // });
    // 直接访问全局变量（config.js 导出的内容已挂载到 window 上）
    var removeToken = window.removeToken;
    // 调用 config.js 中的 removeToken 方法
    if (removeToken && typeof removeToken === 'function') {
      removeToken();
    } else {
      console.warn('removeToken 方法未定义');
    }

    // 清除用户名
    localStorage.removeItem('username');

    // 跳转到登录页
    window.location.href = '../views/login/login.html';
  };


  //对外暴露的接口
  exports('common', {});
});