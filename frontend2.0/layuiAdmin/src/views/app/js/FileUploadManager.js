/**
 * 文件上传管理模块
 */

import ApiClient from '../../../../../assets/js/api.js';

class FileUploadManager {
    constructor() {
        this.uploadedFiles = []; // 已成功上传的文件列表
        this.pendingFiles = []; // 待上传的文件列表
        this.isModalOpen = false;
        this.maxFileSize = 50 * 1024 * 1024; // 50MB
        this.allowedTypes = {
            'pdf': 'application/pdf',
            'doc': 'application/msword',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'txt': 'text/plain',
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'png': 'image/png',
            'gif': 'image/gif',
            'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'xls': 'application/vnd.ms-excel',
            'csv': 'text/csv'
        };

        this.initializeElements();
        this.bindEvents();
    }

    initializeElements() {
        this.modal = document.getElementById('upload-modal');
        this.modalContent = this.modal?.querySelector('.upload-modal-content');
        this.closeBtn = document.querySelector('.upload-modal-close');
        this.dropZone = document.getElementById('upload-drop-zone');
        this.fileInput = document.getElementById('file-input');
        this.fileList = document.getElementById('upload-file-list');
        this.confirmBtn = document.getElementById('upload-confirm-btn');
        this.cancelBtn = document.getElementById('upload-cancel-btn');
        this.uploadButton = document.getElementById('upload-button');
        this.inputContainer = document.querySelector('.input-container');
    }

    bindEvents() {
        // 上传按钮点击事件
        this.uploadButton?.addEventListener('click', () => this.openModal());

        // 模态框关闭事件
        this.closeBtn?.addEventListener('click', () => this.closeModal());
        this.cancelBtn?.addEventListener('click', () => this.closeModal());
        
        // 点击模态框背景关闭
        this.modal?.addEventListener('click', (e) => {
            if (e.target === this.modal) {
                this.closeModal();
            }
        });

        // 拖拽区域事件
        if (this.dropZone) {
            this.dropZone.addEventListener('click', () => this.fileInput?.click());
            this.dropZone.addEventListener('dragover', this.handleDragOver.bind(this));
            this.dropZone.addEventListener('dragleave', this.handleDragLeave.bind(this));
            this.dropZone.addEventListener('drop', this.handleDrop.bind(this));
        }

        // 文件选择事件
        this.fileInput?.addEventListener('change', (e) => this.handleFileSelect(e));

        // 确认上传按钮
        this.confirmBtn?.addEventListener('click', () => this.uploadAllFiles());

        // 阻止全局拖拽事件
        document.addEventListener('dragover', (e) => e.preventDefault());
        document.addEventListener('drop', (e) => e.preventDefault());
    }

    openModal() {
        this.isModalOpen = true;
        this.modal?.classList.add('visible');
        document.body.style.overflow = 'hidden';
        this.updateConfirmButton();
    }

    closeModal() {
        this.isModalOpen = false;
        this.modal?.classList.remove('visible');
        document.body.style.overflow = '';
        this.clearPendingFiles();
        this.renderFileList();
    }

    handleDragOver(e) {
        e.preventDefault();
        this.dropZone?.classList.add('drag-over');
    }

    handleDragLeave(e) {
        e.preventDefault();
        this.dropZone?.classList.remove('drag-over');
    }

    handleDrop(e) {
        e.preventDefault();
        this.dropZone?.classList.remove('drag-over');
        const files = Array.from(e.dataTransfer.files);
        this.addFiles(files);
    }

    handleFileSelect(e) {
        const files = Array.from(e.target.files);
        this.addFiles(files);
        e.target.value = ''; // 清空文件输入
    }

    addFiles(files) {
        const validFiles = files.filter(file => this.validateFile(file));
        
        validFiles.forEach(file => {
            // 检查是否已存在相同文件
            const isDuplicate = this.pendingFiles.some(f => 
                f.name === file.name && f.size === file.size
            );
            
            if (!isDuplicate) {
                const fileInfo = {
                    id: this.generateFileId(),
                    file: file,
                    name: file.name,
                    size: file.size,
                    type: file.type,
                    status: 'pending', // pending, uploading, success, error
                    progress: 0,
                    error: null,
                    uploadedAt: null
                };
                this.pendingFiles.push(fileInfo);
            }
        });

        this.renderFileList();
        this.updateConfirmButton();
    }

    validateFile(file) {
        // 检查文件大小
        if (file.size > this.maxFileSize) {
            this.showToast(`文件 "${file.name}" 超过最大允许大小 (50MB)`, 'error');
            return false;
        }

        // 检查文件类型
        const extension = file.name.split('.').pop()?.toLowerCase();
        if (!extension || !this.allowedTypes[extension]) {
            this.showToast(`不支持的文件类型: "${file.name}"`, 'error');
            return false;
        }

        const expectedMimeType = this.allowedTypes[extension];
        if (file.type && file.type !== expectedMimeType && !file.type.startsWith('image/')) {
            // 对于某些文件类型，浏览器可能返回不同的 MIME 类型，这里做兼容处理
            console.warn(`文件 "${file.name}" 的 MIME 类型不匹配，但仍允许上传`);
        }

        return true;
    }

    generateFileId() {
        return 'file_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
    }

    getFileIcon(fileName) {
        const extension = fileName.split('.').pop()?.toLowerCase();
        const iconMap = {
            'pdf': '📄',
            'doc': '📝',
            'docx': '📝',
            'txt': '📄',
            'jpg': '🖼️',
            'jpeg': '🖼️',
            'png': '🖼️',
            'gif': '🖼️',
            'xlsx': '📊',
            'xls': '📊',
            'csv': '📊'
        };
        return iconMap[extension] || '📎';
    }

    formatFileSize(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    renderFileList() {
        if (!this.fileList) return;

        this.fileList.innerHTML = '';

        [...this.pendingFiles, ...this.uploadedFiles].forEach(fileInfo => {
            const fileItem = document.createElement('div');
            fileItem.className = 'upload-file-item';
            fileItem.dataset.fileId = fileInfo.id;

            fileItem.innerHTML = `
                <div class="upload-file-icon">${this.getFileIcon(fileInfo.name)}</div>
                <div class="upload-file-info">
                    <div class="upload-file-name" title="${fileInfo.name}">${fileInfo.name}</div>
                    <div class="upload-file-meta">
                        <span>${this.formatFileSize(fileInfo.size)}</span>
                        ${fileInfo.uploadedAt ? `<span>上传于 ${new Date(fileInfo.uploadedAt).toLocaleString()}</span>` : ''}
                    </div>
                    ${fileInfo.status === 'uploading' ? `
                        <div class="upload-file-progress">
                            <div class="upload-file-progress-fill" style="width: ${fileInfo.progress}%"></div>
                        </div>
                    ` : ''}
                    ${fileInfo.status !== 'pending' ? `
                        <div class="upload-file-status ${fileInfo.status}">
                            ${this.getStatusText(fileInfo)}
                        </div>
                    ` : ''}
                </div>
                <div class="upload-file-actions">
                    <button class="upload-file-remove" onclick="fileUploadManager.removeFile('${fileInfo.id}')" title="删除文件">×</button>
                </div>
            `;

            this.fileList.appendChild(fileItem);
        });
    }

    getStatusText(fileInfo) {
        switch (fileInfo.status) {
            case 'uploading':
                return `上传中... ${fileInfo.progress}%`;
            case 'success':
                return '上传成功';
            case 'error':
                return `上传失败: ${fileInfo.error}`;
            default:
                return '';
        }
    }

    removeFile(fileId) {
        // 从待上传列表中移除
        this.pendingFiles = this.pendingFiles.filter(f => f.id !== fileId);
        
        // 从已上传列表中移除
        const uploadedIndex = this.uploadedFiles.findIndex(f => f.id === fileId);
        if (uploadedIndex !== -1) {
            this.uploadedFiles.splice(uploadedIndex, 1);
            this.updateInputFileDisplay();
        }

        this.renderFileList();
        this.updateConfirmButton();
    }

    clearPendingFiles() {
        this.pendingFiles = [];
    }

    updateConfirmButton() {
        if (!this.confirmBtn) return;
        
        const hasPendingFiles = this.pendingFiles.length > 0;
        const hasUploadingFiles = this.pendingFiles.some(f => f.status === 'uploading');
        
        this.confirmBtn.disabled = !hasPendingFiles || hasUploadingFiles;
        this.confirmBtn.textContent = hasUploadingFiles ? '上传中...' : `确认上传 (${this.pendingFiles.length})`;
    }

    async uploadAllFiles() {
        if (this.pendingFiles.length === 0) return;

        this.updateConfirmButton();

        // 并发上传所有文件
        const uploadPromises = this.pendingFiles.map(fileInfo => this.uploadSingleFile(fileInfo));
        
        try {
            await Promise.allSettled(uploadPromises);
            
            // 检查上传结果
            const successCount = this.pendingFiles.filter(f => f.status === 'success').length;
            const errorCount = this.pendingFiles.filter(f => f.status === 'error').length;
            
            if (successCount > 0) {
                // 将成功上传的文件移动到已上传列表
                const successFiles = this.pendingFiles.filter(f => f.status === 'success');
                this.uploadedFiles.push(...successFiles);
                this.pendingFiles = this.pendingFiles.filter(f => f.status !== 'success');
                
                this.updateInputFileDisplay();
                this.showToast(`成功上传 ${successCount} 个文件`, 'success');
            }
            
            if (errorCount > 0) {
                this.showToast(`${errorCount} 个文件上传失败`, 'error');
            }
            
            // 如果所有文件都上传成功，关闭模态框
            if (errorCount === 0) {
                setTimeout(() => this.closeModal(), 1000);
            }
            
        } catch (error) {
            console.error('批量上传失败:', error);
            this.showToast('上传过程中发生错误', 'error');
        }

        this.renderFileList();
        this.updateConfirmButton();
    }

    async uploadSingleFile(fileInfo) {
        fileInfo.status = 'uploading';
        fileInfo.progress = 0;
        this.renderFileList();

        try {
            // 调用模拟的上传API
            const result = await this.uploadFileAPI(fileInfo.file, (progress) => {
                fileInfo.progress = progress;
                this.updateFileProgress(fileInfo.id, progress);
            });

            fileInfo.status = 'success';
            fileInfo.progress = 100;
            fileInfo.uploadedAt = new Date().toISOString();
            fileInfo.uploadResult = result; // 保存上传结果，如文件URL等

        } catch (error) {
            fileInfo.status = 'error';
            fileInfo.error = error.message || '上传失败';
            console.error(`文件 ${fileInfo.name} 上传失败:`, error);
        }
    }

    updateFileProgress(fileId, progress) {
        const fileItem = this.fileList?.querySelector(`[data-file-id="${fileId}"]`);
        if (fileItem) {
            const progressFill = fileItem.querySelector('.upload-file-progress-fill');
            const statusText = fileItem.querySelector('.upload-file-status');
            
            if (progressFill) {
                progressFill.style.width = `${progress}%`;
            }
            
            if (statusText) {
                statusText.textContent = `上传中... ${progress}%`;
            }
        }
    }

    /**
     * 模拟文件上传API - 这里可以替换为真实的后端API调用
     * @param {File} file - 要上传的文件
     * @param {Function} onProgress - 进度回调函数
     * @returns {Promise} 上传结果
     */
    async uploadFileAPI(file, onProgress) {
        return new Promise((resolve, reject) => {
            // 模拟上传过程
            let progress = 0;
            const interval = setInterval(() => {
                progress += Math.random() * 15;
                if (progress >= 100) {
                    progress = 100;
                    clearInterval(interval);
                    
                    // 模拟上传成功/失败
                    if (Math.random() > 0.1) { // 90% 成功率
                        resolve({
                            fileId: this.generateFileId(),
                            fileName: file.name,
                            fileSize: file.size,
                            fileType: file.type,
                            uploadUrl: `https://example.com/uploads/${file.name}`, // 模拟的文件URL
                            uploadTime: new Date().toISOString()
                        });
                    } else {
                        reject(new Error('网络错误或服务器异常'));
                    }
                } else {
                    onProgress(Math.floor(progress));
                }
            }, 100 + Math.random() * 200); // 随机间隔，模拟真实网络情况
        });
    }

    /**
     * 真实的文件上传API函数模板 - 替换上面的模拟函数
     * @param {File} file - 要上传的文件
     * @param {Function} onProgress - 进度回调函数
     * @returns {Promise} 上传结果
     */
    async uploadFileAPIReal(file, onProgress) {
        // 使用 ApiClient 统一调用
        // 注意：ApiClient 基于 fetch，原生不支持上传进度监听。
        if (onProgress) onProgress(10); // 模拟开始

        try {
            // TODO: 根据实际业务需求选择合适的上传接口，例如：
            // const result = await ApiClient.uploadKnowledge([file]);
            // const result = await ApiClient.uploadRegulationDocument(sessionId, file);
            
            console.warn('uploadFileAPIReal 需要指定具体的 ApiClient 上传方法');
            throw new Error('未指定上传接口');

            // if (onProgress) onProgress(100);
            // return result;
        } catch (error) {
            throw error;
        }
    }

    updateInputFileDisplay() {
        if (!this.inputContainer || !this.inputContainer.parentNode) return;

        const inputArea = this.inputContainer.parentNode;

        // 移除现有的文件显示
        const existingFilesContainer = inputArea.querySelector('.uploaded-files');
        if (existingFilesContainer && existingFilesContainer.parentNode === inputArea) {
            existingFilesContainer.remove();
        }

        // 如果有已上传的文件，创建显示容器
        if (this.uploadedFiles.length > 0) {
            const filesContainer = document.createElement('div');
            filesContainer.className = 'uploaded-files';

            this.uploadedFiles.forEach(fileInfo => {
                const fileTag = document.createElement('div');
                fileTag.className = 'uploaded-file';
                fileTag.innerHTML = `
                    <span class="uploaded-file-name" title="${fileInfo.name}">${fileInfo.name}</span>
                    <button class="uploaded-file-remove" onclick="fileUploadManager.removeUploadedFile('${fileInfo.id}')" title="删除文件">×</button>
                `;
                filesContainer.appendChild(fileTag);
            });

            // 插入到 input-area 中，位于 input-container 的前面
            inputArea.insertBefore(filesContainer, this.inputContainer);
        }
    }

    removeUploadedFile(fileId) {
        this.removeFile(fileId);
    }

    // 获取已上传的文件列表（供发送消息时使用）
    getUploadedFiles() {
        return this.uploadedFiles.map(fileInfo => ({
            id: fileInfo.id,
            name: fileInfo.name,
            size: fileInfo.size,
            type: fileInfo.type,
            uploadResult: fileInfo.uploadResult
        }));
    }

    // 清空所有已上传的文件
    clearUploadedFiles() {
        this.uploadedFiles = [];
        this.updateInputFileDisplay();
    }

    showToast(message, type = 'info') {
        // 创建提示消息
        const toast = document.createElement('div');
        toast.className = `upload-toast ${type}`;
        toast.style.cssText = `
            position: fixed;
            bottom: 20px;
            right: 20px;
            padding: 12px 16px;
            border-radius: 6px;
            color: white;
            font-size: 14px;
            z-index: 3000;
            opacity: 0;
            transform: translateY(20px);
            transition: opacity 0.3s ease, transform 0.3s ease;
            max-width: 300px;
            word-wrap: break-word;
        `;

        // 设置背景色
        const colors = {
            success: '#4caf50',
            error: '#f44336',
            info: '#2196f3',
            warning: '#ff9800'
        };
        toast.style.backgroundColor = colors[type] || colors.info;

        toast.textContent = message;
        document.body.appendChild(toast);

        // 显示动画
        requestAnimationFrame(() => {
            toast.style.opacity = '1';
            toast.style.transform = 'translateY(0)';
        });

        // 自动消失
        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateY(20px)';
            setTimeout(() => {
                if (toast.parentNode) {
                    toast.parentNode.removeChild(toast);
                }
            }, 300);
        }, 3000);
    }
}

// 创建全局实例
const fileUploadManager = new FileUploadManager();

// 将实例绑定到window对象，方便在HTML中使用
window.fileUploadManager = fileUploadManager;

export default fileUploadManager;