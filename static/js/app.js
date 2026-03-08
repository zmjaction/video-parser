/**
 * 视频解析工具 - 前端交互逻辑
 */

// DOM Elements
const videoUrlInput = document.getElementById('videoUrl');
const parseBtn = document.getElementById('parseBtn');
const clearBtn = document.getElementById('clearBtn');
const userAgentSelect = document.getElementById('userAgent');
const fakeIpCheckbox = document.getElementById('fakeIp');
const loadingDiv = document.getElementById('loading');
const errorMsgDiv = document.getElementById('errorMsg');
const errorText = document.getElementById('errorText');
const resultSection = document.getElementById('result');
const videoModal = document.getElementById('videoModal');
const videoPlayer = document.getElementById('videoPlayer');

// State
let currentResult = null;

// ===== Event Listeners =====

document.addEventListener('DOMContentLoaded', () => {
    // 输入框事件
    videoUrlInput.addEventListener('input', handleInputChange);
    videoUrlInput.addEventListener('paste', handlePaste);
    videoUrlInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            startParse();
        }
    });
    
    // 按钮事件
    parseBtn.addEventListener('click', startParse);
    clearBtn.addEventListener('click', clearInput);
    
    // 点击模态框外部关闭
    videoModal.addEventListener('click', (e) => {
        if (e.target === videoModal) {
            closeModal();
        }
    });
    
    // 键盘ESC关闭模态框
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            closeModal();
        }
    });
});

// ===== Event Handlers =====

function handleInputChange() {
    const value = videoUrlInput.value.trim();
    clearBtn.style.display = value ? 'flex' : 'none';
}

function handlePaste(e) {
    setTimeout(() => {
        handleInputChange();
        // 粘贴后自动开始解析
        const value = videoUrlInput.value.trim();
        if (isValidUrl(value)) {
            startParse();
        }
    }, 0);
}

function clearInput() {
    videoUrlInput.value = '';
    clearBtn.style.display = 'none';
    videoUrlInput.focus();
    hideResult();
    hideError();
}

// ===== Core Functions =====

async function startParse() {
    const url = videoUrlInput.value.trim();
    
    if (!url) {
        showError('请输入视频链接');
        return;
    }
    
    if (!isValidUrl(url) && !url.includes('.')) {
        showError('请输入有效的URL链接');
        return;
    }
    
    // 显示加载状态
    showLoading();
    hideError();
    hideResult();
    
    try {
        const response = await fetch('/api/parse', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                url: url,
                user_agent: userAgentSelect.value,
                fake_ip: fakeIpCheckbox.checked
            })
        });
        
        const result = await response.json();
        
        if (!response.ok) {
            throw new Error(result.error || '解析失败');
        }
        
        currentResult = result;
        displayResult(result);
        
    } catch (error) {
        console.error('Parse error:', error);
        showError(error.message || '解析失败，请稍后重试');
    } finally {
        hideLoading();
    }
}

function displayResult(result) {
    // 填充视频信息
    document.getElementById('videoTitle').textContent = result.title || '未知标题';
    document.getElementById('videoDesc').textContent = result.description || '';
    document.getElementById('videoAuthor').textContent = result.author || '未知作者';
    
    // 封面图
    const thumbImg = document.getElementById('thumbImg');
    if (result.thumbnail) {
        thumbImg.src = result.thumbnail;
        thumbImg.style.display = 'block';
    } else {
        thumbImg.style.display = 'none';
        // 显示默认图标
        thumbImg.parentElement.style.background = 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)';
    }
    
    // 时长
    if (result.duration > 0) {
        document.getElementById('videoDuration').textContent = formatDuration(result.duration);
        document.getElementById('durationItem').style.display = 'flex';
    } else {
        document.getElementById('durationItem').style.display = 'none';
    }
    
    // 生成下载列表
    const downloadList = document.getElementById('downloadList');
    downloadList.innerHTML = '';
    
    if (result.formats && result.formats.length > 0) {
        result.formats.forEach((format, index) => {
            const item = createDownloadItem(format, index);
            downloadList.appendChild(item);
        });
    } else {
        downloadList.innerHTML = '<div class="download-item"><p style="color: var(--gray);">未找到可用的下载链接</p></div>';
    }
    
    // 显示结果区域
    resultSection.style.display = 'block';
    
    // 滚动到结果区域
    setTimeout(() => {
        resultSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 100);
}

function createDownloadItem(format, index) {
    const div = document.createElement('div');
    div.className = 'download-item';
    
    const typeLabel = getTypeLabel(format.type);
    const urlDisplay = truncateUrl(format.url);
    const referer = format.referer || '';
    
    // 构建下载链接（包含referer）
    let downloadUrl = `/api/download?url=${encodeURIComponent(format.url)}&filename=${encodeURIComponent(getFilename())}`;
    if (referer) {
        downloadUrl += `&referer=${encodeURIComponent(referer)}`;
    }
    
    div.innerHTML = `
        <div class="download-info">
            <span class="quality-badge">${format.quality}</span>
            <span class="type-badge">${typeLabel}</span>
            <span class="download-url" title="${format.url}">${urlDisplay}</span>
        </div>
        <div class="download-actions">
            <button class="btn btn-secondary" onclick="copyUrl('${format.url}')">
                <i class="fas fa-copy"></i> 复制
            </button>
            ${format.type === 'direct' || format.type === 'm3u8' ? `
                <button class="btn btn-success" onclick="playVideo('${format.url}', '${referer}')">
                    <i class="fas fa-play"></i> 播放
                </button>
            ` : ''}
            <a href="${downloadUrl}" class="btn btn-primary" target="_blank">
                <i class="fas fa-download"></i> 下载
            </a>
        </div>
    `;
    
    return div;
}

// ===== Utility Functions =====

function isValidUrl(string) {
    try {
        new URL(string);
        return true;
    } catch (_) {
        return false;
    }
}

function getTypeLabel(type) {
    const labels = {
        'direct': '直接下载',
        'm3u8': 'M3U8流',
        'web': '网页',
        'embed': '嵌入'
    };
    return labels[type] || type;
}

function truncateUrl(url, maxLength = 50) {
    if (url.length <= maxLength) return url;
    return url.substring(0, maxLength) + '...';
}

function formatDuration(seconds) {
    if (seconds < 60) {
        return `00:${padZero(seconds)}`;
    } else if (seconds < 3600) {
        const mins = Math.floor(seconds / 60);
        const secs = seconds % 60;
        return `${padZero(mins)}:${padZero(secs)}`;
    } else {
        const hours = Math.floor(seconds / 3600);
        const mins = Math.floor((seconds % 3600) / 60);
        const secs = seconds % 60;
        return `${padZero(hours)}:${padZero(mins)}:${padZero(secs)}`;
    }
}

function padZero(num) {
    return num.toString().padStart(2, '0');
}

function getFilename() {
    const title = currentResult?.title || 'video';
    return title.replace(/[^\w\u4e00-\u9fa5]/g, '_').substring(0, 50) + '.mp4';
}

// ===== UI Helpers =====

function showLoading() {
    loadingDiv.style.display = 'block';
    parseBtn.disabled = true;
    parseBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 解析中...';
}

function hideLoading() {
    loadingDiv.style.display = 'none';
    parseBtn.disabled = false;
    parseBtn.innerHTML = '<i class="fas fa-search"></i> 开始解析';
}

function showError(message) {
    errorText.textContent = message;
    errorMsgDiv.style.display = 'flex';
    setTimeout(() => {
        errorMsgDiv.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }, 100);
}

function hideError() {
    errorMsgDiv.style.display = 'none';
}

function hideResult() {
    resultSection.style.display = 'none';
}

function showToast(message, duration = 2000) {
    // 移除已有的toast
    const existingToast = document.querySelector('.toast');
    if (existingToast) {
        existingToast.remove();
    }
    
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = message;
    document.body.appendChild(toast);
    
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(-50%) translateY(20px)';
        toast.style.transition = 'all 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

// ===== Global Functions =====

window.copyUrl = function(url) {
    if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(url).then(() => {
            showToast('链接已复制到剪贴板');
        }).catch(() => {
            fallbackCopy(url);
        });
    } else {
        fallbackCopy(url);
    }
};

function fallbackCopy(text) {
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);
    textarea.select();
    
    try {
        document.execCommand('copy');
        showToast('链接已复制到剪贴板');
    } catch (err) {
        showToast('复制失败，请手动复制');
    }
    
    document.body.removeChild(textarea);
}

window.playVideo = function(url, referer) {
    if (!url) return;
    
    // 构建代理URL，包含referer
    let proxyUrl = `/api/proxy?url=${encodeURIComponent(url)}`;
    if (referer) {
        proxyUrl += `&referer=${encodeURIComponent(referer)}`;
    }
    
    // 设置视频源
    videoPlayer.src = proxyUrl;
    
    // 显示模态框
    videoModal.style.display = 'flex';
    
    // 播放视频
    videoPlayer.play().catch(err => {
        console.error('Play error:', err);
        showToast('视频播放失败，可能需要特定授权');
    });
};

window.closeModal = function() {
    videoPlayer.pause();
    videoPlayer.src = '';
    videoModal.style.display = 'none';
};

// 封面图点击播放（如果有直接视频链接）
document.getElementById('videoThumbnail').addEventListener('click', () => {
    if (currentResult && currentResult.formats) {
        const directFormat = currentResult.formats.find(f => f.type === 'direct');
        if (directFormat) {
            playVideo(directFormat.url, directFormat.referer || '');
        } else if (currentResult.formats.length > 0) {
            // 否则打开第一个链接
            const firstFormat = currentResult.formats[0];
            if (firstFormat.type === 'embed') {
                window.open(firstFormat.url, '_blank');
            } else if (firstFormat.type === 'web') {
                window.open(firstFormat.url, '_blank');
            }
        }
    }
});

// ===== Smooth Scroll for Navigation =====
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if (target) {
            target.scrollIntoView({
                behavior: 'smooth',
                block: 'start'
            });
        }
    });
});

// ===== Service Worker Registration (Optional) =====
if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
        // 可以在这里注册Service Worker以支持离线使用
        // navigator.serviceWorker.register('/static/js/sw.js');
    });
}
