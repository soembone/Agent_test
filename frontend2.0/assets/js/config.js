/**
 * 全局配置模块，localStorage储存应用全局变量
 */
const API_ORIGIN_OVERRIDE_KEY = 'api_origin_override';
const DEFAULT_LOCAL_API_ORIGIN = 'http://localhost:9000';
const TOKEN_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyMDAxIiwidXNlcl9pZCI6MSwiZXhwIjoxNzUyMjkzMjQ1fQ.O56U_9xW_5qNw0MX6hg1ZRGmLfcIAxeE9TWkyysF6ug';
const IS_NGROK = false; // 是否使用ngrok
const NGROK_SKIP_BROWSER_WARNING = 'bab'; // ngrok跳过浏览器警告的标头
const review_session_id = 99;

function normalizeOrigin(origin) {
    return String(origin || '').trim().replace(/\/+$/, '');
}

function resolveConfiguredOrigin() {
    if (typeof window === 'undefined') {
        return normalizeOrigin(DEFAULT_LOCAL_API_ORIGIN);
    }

    const overrideOrigin = normalizeOrigin(window.localStorage.getItem(API_ORIGIN_OVERRIDE_KEY));
    if (overrideOrigin) {
        return overrideOrigin;
    }

    if (window.location && /^https?:$/.test(window.location.protocol)) {
        return normalizeOrigin(window.location.origin);
    }

    return normalizeOrigin(DEFAULT_LOCAL_API_ORIGIN);
}

function resolveFallbackOrigin(primaryOrigin) {
    const fallbackOrigin = normalizeOrigin(DEFAULT_LOCAL_API_ORIGIN);
    if (!fallbackOrigin || fallbackOrigin === primaryOrigin) {
        return '';
    }
    return fallbackOrigin;
}

const API_ORIGIN = resolveConfiguredOrigin();
const FALLBACK_API_ORIGIN = resolveFallbackOrigin(API_ORIGIN);
const API_BASE_URL = `${API_ORIGIN}/api/v1`;
const FALLBACK_API_BASE_URL = FALLBACK_API_ORIGIN ? `${FALLBACK_API_ORIGIN}/api/v1` : '';

/**
 * 获取存储的认证Token
 * @returns {string | null} Token字符串或null
 */
function getToken() {
    return localStorage.getItem(TOKEN_KEY);
}

/**
 * 设置认证Token到localStorage
 * @param {string} token - 要存储的Token
 */
function setToken(token) {
    if (token) {
        localStorage.setItem(TOKEN_KEY, token);
    } else {
        localStorage.removeItem(TOKEN_KEY);
    }
}

/**
 * 移除认证Token
 */
function removeToken() {
    localStorage.removeItem(TOKEN_KEY);
}

function getHeaders() {
    return {
        Authorization: `Bearer ${getToken()}`,
        'ngrok-skip-browser-warning': 'bab'
    };
}

//1:正确；2:错误；3:询问；4:锁定；5:失败；6：成功；7:警告；16：加载
// anim: 0 平滑放大。默认
// anim: 1 从上掉落
// anim: 2 从最底部往上滑入
// anim: 3 从左滑入
// anim: 4 从左翻滚
// anim: 5 渐显
// anim: 6 抖动

//  成功提示
function succeed(msg) {
    return layer.msg(msg, {  
        icon: 6,
        time: 2000,
        anim: 0,
    });
}
//  失败提示
function fail(msg) {
    return layer.msg(msg, {  
        icon: 5,
        time: 2000,
        anim: 0,
    });
}
// 自定义消息提示
function msgbox(msg, icon = 6, time = 2000, anim = 0) {
    return layer.msg(msg, {  
        icon: icon,
        time: time,
        anim: anim,
    });
}
// 格式化日期函数
function formatServerTime(serverTime) {
    const date = new Date(serverTime); // 将服务器时间字符串转为 Date 对象

    const year = String(date.getFullYear()).padStart(4, '0');
    const month = String(date.getMonth() + 1).padStart(2, '0'); // 月份从 0 开始，需要 +1
    const day = String(date.getDate()).padStart(2, '0');

    const hours = String(date.getHours()).padStart(2, '0');
    const minutes = String(date.getMinutes()).padStart(2, '0');
    const seconds = String(date.getSeconds()).padStart(2, '0');

    return `${year}-${month}-${day} ${hours}:${minutes}:${seconds}`;
}

export {
    API_BASE_URL, getToken,
    setToken, removeToken,
    IS_NGROK, NGROK_SKIP_BROWSER_WARNING,
    msgbox, succeed, fail, getHeaders, formatServerTime,
    review_session_id,
    API_ORIGIN_OVERRIDE_KEY,
    FALLBACK_API_BASE_URL
};