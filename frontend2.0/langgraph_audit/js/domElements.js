const DOM = {
    // 计划面板相关
    planTitle: document.getElementById('planTitle'),
    planOverview: document.getElementById('planOverview'),
    progressText: document.getElementById('progressText'),
    progressFill: document.getElementById('progressFill'),
    stepsList: document.getElementById('stepsList'),
    
    // 执行面板相关
    executionLog: document.getElementById('executionContent'),
    
    // 控制按钮相关
    statusDot: document.getElementById('statusDot'),
    statusText: document.getElementById('statusText'),
    startBtn: document.getElementById('startBtn'),
    startBtnText: document.getElementById('startBtnText'),
    refreshBtn: document.getElementById('refreshBtn'),
    checkpointBtn: document.getElementById('checkpointBtn'),
    stopBtn: document.getElementById('stopBtn'),
    
    // 容器相关
    planPanel: document.querySelector('.plan-panel'),
    executionPanel: document.querySelector('.execution-panel'),
    executionContent: document.querySelector('.execution-content'),
    controls: document.querySelector('.controls'),
    container: document.querySelector('.container')
};


export { DOM };