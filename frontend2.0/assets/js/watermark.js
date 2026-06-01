// 创建水印元素
function createWatermark(text) {
    const watermark = document.createElement('div');
    watermark.className = 'watermark';
    watermark.textContent = text || '清廉萨南 清澈见底';

    // 防止被移除的保护机制
    const observer = new MutationObserver(() => {
        if (!document.body.contains(watermark)) {
            document.body.appendChild(watermark);
        }
    });

    observer.observe(document.body, {
        childList: true,
        subtree: true
    });

    return watermark;
}

// 自适应定位
function adjustWatermarkPosition() {
    // 这里可以添加动态计算逻辑
    requestAnimationFrame(adjustWatermarkPosition);
}

