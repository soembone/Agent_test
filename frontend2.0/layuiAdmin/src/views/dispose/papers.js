// 打印功能
document.querySelector('.btn-print').addEventListener('click', function () {
    window.print();
});

// 重置表单功能
document.querySelector('.btn-reset').addEventListener('click', function () {
    if (confirm('确定要重置所有表单内容吗？')) {
        document.querySelectorAll('input[type="text"], textarea').forEach(input => {
            input.value = '';
        });
    }
});

// 保存功能（模拟）
document.querySelector('.btn-save').addEventListener('click', function () {
    alert('工作底稿保存成功！');
});

// 为输入框添加焦点效果
document.querySelectorAll('input, textarea').forEach(input => {
    input.addEventListener('focus', function () {
        this.style.backgroundColor = '#f0f9ff';
    });
    input.addEventListener('blur', function () {
        this.style.backgroundColor = 'white';
    });
});