
// 粒子系统配置
const config = {
    particleCount: 80,     // 粒子总数
    maxLineDistance: 150,  // 线条连接距离
    particleSize: 1.5,     // 粒子大小
    speedFactor: 0.5,      // 漂动速度
    color: 'rgba(173, 216, 230, 0.6)' // 浅蓝半透明
};

// 粒子类
class Particle {
    constructor(canvas) {
        this.x = Math.random() * canvas.width;
        this.y = Math.random() * canvas.height;
        this.vx = (Math.random() - 0.5) * config.speedFactor;
        this.vy = (Math.random() - 0.5) * config.speedFactor;
    }

    move(canvas) {
        this.x += this.vx;
        this.y += this.vy;

        // 边界反弹
        if (this.x <= 0 || this.x >= canvas.width) this.vx *= -1;
        if (this.y <= 0 || this.y >= canvas.height) this.vy *= -1;
    }
}

// 初始化画布
function initCanvas() {
    const canvas = document.getElementById('backgroundCanvas');
    const ctx = canvas.getContext('2d');

    // 自适应窗口
    function resizeCanvas() {
        canvas.width = window.innerWidth;
        canvas.height = window.innerHeight;
    }
    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);

    // 创建粒子集合
    const particles = Array.from({ length: config.particleCount }, () => new Particle(canvas));

    // 动画循环
    function animate() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // 绘制粒子
        particles.forEach(p => {
            p.move(canvas);
            ctx.beginPath();
            ctx.arc(p.x, p.y, config.particleSize, 0, Math.PI * 2);
            ctx.fillStyle = config.color;
            ctx.fill();
        });

        // 绘制连接线
        for (let i = 0; i < particles.length; i++) {
            for (let j = i + 1; j < particles.length; j++) {
                const dx = particles[i].x - particles[j].x;
                const dy = particles[i].y - particles[j].y;
                const dist = Math.sqrt(dx * dx + dy * dy);

                if (dist < config.maxLineDistance) {
                    ctx.beginPath();
                    ctx.moveTo(particles[i].x, particles[i].y);
                    ctx.lineTo(particles[j].x, particles[j].y);
                    ctx.strokeStyle = config.color.replace('0.6', String(0.6 * (1 - dist / config.maxLineDistance)));
                    ctx.lineWidth = 0.8;
                    ctx.stroke();
                }
            }
        }

        requestAnimationFrame(animate);
    }

    animate();
}

// 页面加载完成后初始化
window.addEventListener('load', initCanvas);