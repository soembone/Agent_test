/**
 * 页面加载进度条模块
 * 用于在切换页面时在main-content容器顶部显示加载进度
 */

class LoadingBar {
    constructor() {
        this.loadingBar = null;
        this.animationFrame = null;
        this.currentProgress = 0;
        this.targetProgress = 0;
        this.isVisible = false;
        this.container = null;
        
        this.init();
    }

    init() {
        // 查找main-content容器
        this.container = document.querySelector('.main-content');
        if (!this.container) {
            console.warn('LoadingBar: 未找到 .main-content 容器');
            return;
        }

        // 创建加载条元素
        this.createLoadingBar();
    }

    createLoadingBar() {
        this.loadingBar = document.createElement('div');
        this.loadingBar.className = 'page-loading-bar';
        this.loadingBar.innerHTML = '<div class="page-loading-bar-fill"></div>';
        
        // 插入到main-content的最上方
        this.container.insertBefore(this.loadingBar, this.container.firstChild);
    }

    /**
     * 开始显示加载条
     */
    start() {
        if (!this.loadingBar) return;
        
        this.isVisible = true;
        this.currentProgress = 0;
        this.targetProgress = 10; // 初始进度
        
        // 确保进度条从0开始
        const fillElement = this.loadingBar.querySelector('.page-loading-bar-fill');
        if (fillElement) {
            fillElement.style.width = '0%';
        }
        
        this.loadingBar.style.opacity = '1';
        this.loadingBar.style.display = 'block';
        
        this.updateProgress();
        
        // 模拟加载进度增长
        this.simulateProgress();
    }

    /**
     * 设置进度（0-100）
     */
    setProgress(progress) {
        if (!this.isVisible) return;
        
        this.targetProgress = Math.max(this.targetProgress, Math.min(100, progress));
        this.updateProgress();
    }

    /**
     * 完成加载
     */
    finish() {
        if (!this.isVisible) return;
        
        this.targetProgress = 100;
        this.updateProgress();
        
        // 延迟隐藏
        setTimeout(() => {
            this.hide();
        }, 200);
    }

    /**
     * 立即隐藏加载条
     */
    hide() {
        if (!this.loadingBar) return;
        
        this.isVisible = false;
        this.loadingBar.style.opacity = '0';
        
        setTimeout(() => {
            if (this.loadingBar) {
                this.loadingBar.style.display = 'none';
                // 重置进度条DOM元素的宽度
                const fillElement = this.loadingBar.querySelector('.page-loading-bar-fill');
                if (fillElement) {
                    fillElement.style.width = '0%';
                }
            }
            this.currentProgress = 0;
            this.targetProgress = 0;
        }, 300);
        
        if (this.animationFrame) {
            cancelAnimationFrame(this.animationFrame);
            this.animationFrame = null;
        }
    }

    /**
     * 更新进度显示
     */
    updateProgress() {
        if (!this.loadingBar || !this.isVisible) return;
        
        // 平滑动画到目标进度
        const animate = () => {
            if (!this.isVisible) return;
            
            const diff = this.targetProgress - this.currentProgress;
            if (Math.abs(diff) > 0.1) {
                if (this.targetProgress > this.currentProgress) {
                    this.currentProgress += Math.abs(diff) * 0.1; 
                    this.currentProgress = Math.min(this.currentProgress, this.targetProgress);
                }
                
                const fillElement = this.loadingBar.querySelector('.page-loading-bar-fill');
                if (fillElement) {
                    fillElement.style.width = `${this.currentProgress}%`;
                }
                
                this.animationFrame = requestAnimationFrame(animate);
            } else {
                this.currentProgress = this.targetProgress;
                const fillElement = this.loadingBar.querySelector('.page-loading-bar-fill');
                if (fillElement) {
                    fillElement.style.width = `${this.currentProgress}%`;
                }
            }
        };
        
        if (this.animationFrame) {
            cancelAnimationFrame(this.animationFrame);
        }
        this.animationFrame = requestAnimationFrame(animate);
    }

    /**
     * 模拟加载进度增长
     */
    simulateProgress() {
        if (!this.isVisible) return;
        
        const increments = [20, 40, 60, 80, 90];
        let currentStep = 0;
        
        const step = () => {
            if (!this.isVisible || currentStep >= increments.length) return;
            
            // 只有当新的进度值大于当前目标进度时才更新
            const nextProgress = increments[currentStep];
            if (nextProgress > this.targetProgress) {
                this.setProgress(nextProgress);
            }
            currentStep++;
            
            // 随机延迟，模拟真实加载
            const delay = Math.random() * 300 + 200;
            setTimeout(step, delay);
        };
        
        // 开始模拟进度
        setTimeout(step, 100);
    }

    /**
     * 重置加载条状态
     */
    reset() {
        this.hide();
        this.currentProgress = 0;
        this.targetProgress = 0;
        
        // 立即重置DOM元素状态
        if (this.loadingBar) {
            const fillElement = this.loadingBar.querySelector('.page-loading-bar-fill');
            if (fillElement) {
                fillElement.style.width = '0%';
            }
        }
    }
}

// 创建全局实例
let loadingBarInstance = null;

/**
 * 获取加载条实例
 */
export function getLoadingBar() {
    if (!loadingBarInstance) {
        loadingBarInstance = new LoadingBar();
    }
    return loadingBarInstance;
}

/**
 * 开始显示加载条
 */
export function startLoading() {
    const bar = getLoadingBar();
    bar.start();
}

/**
 * 设置加载进度
 * @param {number} progress - 进度值 (0-100)
 */
export function setLoadingProgress(progress) {
    const bar = getLoadingBar();
    bar.setProgress(progress);
}

/**
 * 完成加载
 */
export function finishLoading() {
    const bar = getLoadingBar();
    bar.finish();
}

/**
 * 隐藏加载条
 */
export function hideLoading() {
    const bar = getLoadingBar();
    bar.hide();
}

/**
 * 重置加载条
 */
export function resetLoading() {
    const bar = getLoadingBar();
    bar.reset();
}

// 导出默认的加载条管理器
export default {
    start: startLoading,
    setProgress: setLoadingProgress,
    finish: finishLoading,
    hide: hideLoading,
    reset: resetLoading,
    getInstance: getLoadingBar
};