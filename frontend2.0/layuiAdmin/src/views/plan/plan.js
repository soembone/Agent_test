import ApiClient from '../../../../assets/js/api.js';
import * as config from '../../../../assets/js/config.js';
import LoadingBar from '../../../../assets/js/loadingBar.js';
const api = ApiClient;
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

// 定义审查会话ID
const REVIEW_SESSION_ID = 99;

const resp = async () => {
    try {
        // 获取审查计划
        const realData = await api.getAuditPlan(REVIEW_SESSION_ID);
        if (realData && realData.audit_plan) {
            console.info('获取到审查计划:', realData.audit_plan);
            return realData;
        } else {
            // 如果没有审查计划，提示用户生成
            console.info('审查会话暂无审查计划，需要生成');
            return null;
        }
    } catch (err) {
        console.warn('获取审查计划失败:', err.message);
        return null;
    }
};

// 异步立即执行函数
(async () => {
    try {
        LoadingBar.start();
        // 显示加载容器
        document.getElementById('loading-container').style.display = 'flex';

        const data = await resp();
        if (data) {
            // 隐藏加载容器后再渲染页面
            document.getElementById('loading-container').style.display = 'none';
            renderPage(data);
        } else {
            // 没有审查计划，尝试生成
            console.info('没有审查计划，尝试生成新的审查计划');
            const newData = await api.createAuditPlan(REVIEW_SESSION_ID);
            document.getElementById('loading-container').style.display = 'none';
            renderPage(newData);
        }
    } catch (error) {
        document.getElementById('loading-container').style.display = 'none'; // 异常时也隐藏加载容器
        fail('数据加载失败，请稍后重试');
    } finally {
        LoadingBar.finish();
    }
})();

// 页面加载完成后执行
function renderPage(responseData) {
    // 设置当前年份
    document.getElementById('current-year').textContent = new Date().getFullYear();

    // 设置生成时间
    updateGenerateTime();

    // 初始渲染数据
    renderData(responseData);

    // 默认展开第一个步骤
    setTimeout(() => {
        const firstStep = document.querySelector('.step-content');
        if (firstStep) {
            firstStep.style.display = 'block';
            document.querySelector('.step-header').style.backgroundColor = '#e3f2fd';
        }
    }, 300);

    // 添加重载按钮事件监听
    document.getElementById('reload-btn').addEventListener('click', async function () {
        await reloadData();  // 复用重载逻辑
    });
}

// 更新生成时间
function updateGenerateTime() {
    const now = new Date();
    const generateTime = `最后生成时间: ${now.getFullYear()}年${now.getMonth() + 1}月${now.getDate()}日 ${now.getHours()}:${String(now.getMinutes()).padStart(2, '0')}:${String(now.getSeconds()).padStart(2, '0')}`;
    document.getElementById('generate-time').textContent = generateTime;
}

// 渲染数据
function renderData(responseData) {
    // 处理不同的数据结构
    let auditPlanData;
    
    auditPlanData = responseData.audit_plan;

    // 设置主题和概述
    document.getElementById('topic').textContent = auditPlanData.topic || '暂无主题';
    document.getElementById('overview').textContent = auditPlanData.overview || '暂无概述';

    // 渲染关键关注领域
    const keyFocusContainer = document.getElementById('key-focus-areas');
    if (auditPlanData.key_focus_areas && auditPlanData.key_focus_areas.length > 0) {
        const focusHtml = auditPlanData.key_focus_areas.map(area => 
            `<span class="focus-tag">${area}</span>`
        ).join('');
        keyFocusContainer.innerHTML = focusHtml;
    } else {
        keyFocusContainer.innerHTML = '<span style="color: #999;">暂无关键关注领域</span>';
    }

    // 计算统计信息
    const steps = auditPlanData.steps || [];
    const totalSteps = steps.length;
    const highPrioritySteps = steps.filter(step => step.priority === '高').length;
    const completedSteps = steps.filter(step => step.completed === true).length;
    let totalDirections = 0;
    steps.forEach(step => {
        if (step.audit_directions) {
            totalDirections += step.audit_directions.length;
        }
    });

    // 设置统计信息
    document.getElementById('total-steps').textContent = totalSteps;
    document.getElementById('high-priority-steps').textContent = highPrioritySteps;
    document.getElementById('completed-steps').textContent = completedSteps;
    document.getElementById('total-directions').textContent = totalDirections;

    // 使用layui模板引擎渲染数据
    layui.use(function () {
        const laytpl = layui.laytpl;
        const view = document.getElementById('steps-container');

        // 渲染步骤
        const getTpl = document.getElementById('stepTemplate').innerHTML;
        laytpl(getTpl).render({ data: auditPlanData }, function (html) {
            view.innerHTML = html;
        });
    });
}

async function reloadData() {
    const btn = document.getElementById('reload-btn');
    const statusBadge = document.querySelector('.status-badge');

    try {
        msgbox('正在为您重新生成，需要等待的时间较长，在这期间您仍可以继续审阅当前计划', 16, 3000, 0);
        btn.classList.add('reloading');
        statusBadge.textContent = "数据重新生成中...";
        statusBadge.style.background = "#ff9800";
        statusBadge.classList.remove('pulse');

        LoadingBar.start();
        
        // 创建审查计划API
        const newData = await api.createAuditPlan(REVIEW_SESSION_ID);
        renderData(newData);
        updateGenerateTime();

        layui.use('layer', function () {
            const layer = layui.layer;
            succeed('生成成功');
        });
    } catch (error) {
        fail('失败，请检查网络连接');
    } finally {
        btn.classList.remove('reloading');
        statusBadge.innerHTML = '<i class="fas fa-check-circle"></i> 数据已更新';
        statusBadge.style.background = "var(--reload-color)";
        statusBadge.classList.add('pulse');
        LoadingBar.finish();
    }
}

// 切换步骤展开/收起
function toggleStep(element) {
    const content = element.nextElementSibling;
    if (content.style.display === "none") {
        content.style.display = "block";
        element.style.backgroundColor = "#e3f2fd";
    } else {
        content.style.display = "none";
        element.style.backgroundColor = "rgba(30, 136, 229, 0.05)";
    }
}
window.toggleStep = toggleStep;