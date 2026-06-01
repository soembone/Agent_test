import ApiClient from '../../../../../assets/js/api.js';
import { getToken, setToken } from '../../../../../assets/js/config.js';

export async function ensureAuthenticated() {
    try {

        if (!getToken()) {
            const loginResponse = await ApiClient.login('cy2c', 'P@ssw0rd'); 
            if (loginResponse && loginResponse.access_token) {
                setToken(loginResponse.access_token);
                console.log('自动登录成功');
            } else {
                throw new Error('自动登录失败，未获取到token');
            }
        }
        const currentUser = await ApiClient.getCurrentUser();
        console.log('当前用户:', currentUser);
        return true;
    } catch (error) {
        console.error('认证失败:', error);
        alert('认证失败，请刷新页面重试或检查登录逻辑: ' + error.message);
        return false;
    }
}