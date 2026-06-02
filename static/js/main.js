/**
 * imgpdf2word — 前端交互逻辑
 */

document.addEventListener('DOMContentLoaded', function () {

    // ============================================================
    // DOM 元素
    // ============================================================
    const dropZone = document.getElementById('dropZone');
    const fileInput = document.getElementById('fileInput');
    const fileCard = document.getElementById('fileCard');
    const fileIcon = document.getElementById('fileIcon');
    const fileName = document.getElementById('fileName');
    const fileSize = document.getElementById('fileSize');
    const btnRemove = document.getElementById('btnRemove');
    const btnConvert = document.getElementById('btnConvert');
    const btnText = btnConvert.querySelector('.btn-text');
    const btnSpinner = btnConvert.querySelector('.btn-spinner');
    const statusArea = document.getElementById('statusArea');
    const statusCard = document.getElementById('statusCard');
    const statusMessage = document.getElementById('statusMessage');
    const progressContainer = document.getElementById('progressContainer');
    const resultCard = document.getElementById('resultCard');
    const resultIcon = document.getElementById('resultIcon');
    const resultTitle = document.getElementById('resultTitle');
    const resultDetail = document.getElementById('resultDetail');
    const btnDownload = document.getElementById('btnDownload');
    const depDot = document.getElementById('depDot');
    const depText = document.getElementById('depText');
    const btnRefresh = document.getElementById('btnRefresh');

    let selectedFile = null;

    // ============================================================
    // 上传区域事件
    // ============================================================
    dropZone.addEventListener('click', function (e) {
        if (e.target === btnRemove) return;
        fileInput.click();
    });

    fileInput.addEventListener('change', function () {
        if (fileInput.files.length > 0) {
            handleFile(fileInput.files[0]);
        }
    });

    // 拖拽事件
    dropZone.addEventListener('dragover', function (e) {
        e.preventDefault();
        dropZone.classList.add('drag-over');
    });

    dropZone.addEventListener('dragleave', function (e) {
        e.preventDefault();
        dropZone.classList.remove('drag-over');
    });

    dropZone.addEventListener('drop', function (e) {
        e.preventDefault();
        dropZone.classList.remove('drag-over');
        if (e.dataTransfer.files.length > 0) {
            handleFile(e.dataTransfer.files[0]);
        }
    });

    // ============================================================
    // 文件处理
    // ============================================================
    function handleFile(file) {
        // 文件类型校验
        const ALLOWED = ['.pdf', '.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif', '.gif', '.webp'];
        const ext = '.' + file.name.split('.').pop().toLowerCase();
        if (!ALLOWED.includes(ext)) {
            showError('不支持的文件类型: ' + ext + '。请上传 PDF 或图片文件。');
            return;
        }

        selectedFile = file;

        // 显示文件信息
        fileIcon.textContent = ext === '.pdf' ? '📄' : '🖼️';
        fileName.textContent = file.name;
        fileSize.textContent = formatSize(file.size);

        fileCard.style.display = 'flex';
        statusArea.style.display = 'none';
        resultCard.style.display = 'none';

        // 调整移动端布局
        if (window.innerWidth <= 480) {
            fileCard.style.flexDirection = 'column';
            fileCard.style.alignItems = 'stretch';
        }
    }

    btnRemove.addEventListener('click', function () {
        selectedFile = null;
        fileInput.value = '';
        fileCard.style.display = 'none';
        statusArea.style.display = 'none';
        resultCard.style.display = 'none';
    });

    // ============================================================
    // 转换
    // ============================================================
    btnConvert.addEventListener('click', function () {
        if (!selectedFile) return;
        startConvert();
    });

    function startConvert() {
        // UI 状态切换
        btnConvert.disabled = true;
        btnText.style.display = 'none';
        btnSpinner.style.display = 'inline-block';

        statusArea.style.display = 'block';
        progressContainer.style.display = 'block';
        statusMessage.textContent = '正在上传并转换...';
        resultCard.style.display = 'none';

        const formData = new FormData();
        formData.append('file', selectedFile);

        fetch('/upload', {
            method: 'POST',
            body: formData,
        })
        .then(function (response) {
            return response.json().then(function (data) {
                return { status: response.status, body: data };
            });
        })
        .then(function (result) {
            // 隐藏进度条
            progressContainer.style.display = 'none';

            if (result.body.success) {
                showSuccess(result.body);
            } else {
                showError(result.body.message || '转换失败');
            }
        })
        .catch(function (err) {
            progressContainer.style.display = 'none';
            showError('网络错误: ' + err.message);
        })
        .finally(function () {
            btnConvert.disabled = false;
            btnText.style.display = 'inline-block';
            btnSpinner.style.display = 'none';
        });
    }

    // ============================================================
    // 结果展示
    // ============================================================
    function showSuccess(data) {
        resultCard.classList.remove('error');
        resultIcon.textContent = '✅';
        resultTitle.textContent = '转换成功!';
        resultDetail.textContent = data.message || 'Word 文档已生成';
        btnDownload.href = data.download_url;
        btnDownload.download = data.output_filename;
        resultCard.style.display = 'flex';
    }

    function showError(msg) {
        resultCard.classList.add('error');
        resultIcon.textContent = '❌';
        resultTitle.textContent = '转换失败';
        resultDetail.textContent = msg;
        btnDownload.style.display = 'none';
        resultCard.style.display = 'flex';
    }

    // ============================================================
    // 工具函数
    // ============================================================
    function formatSize(bytes) {
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    }

    // ============================================================
    // 依赖检查
    // ============================================================
    function checkHealth() {
        fetch('/health')
            .then(function (r) { return r.json(); })
            .then(function (data) {
                if (data.status === 'ok') {
                    var allOk = Object.values(data.dependencies).every(function (v) { return v; });
                    if (allOk && data.tesseract && data.tesseract.installed) {
                        depDot.className = 'dep-dot ok';
                        depText.textContent = '所有依赖就绪 ✓';
                    } else {
                        depDot.className = 'dep-dot error';
                        var missing = [];
                        for (var k in data.dependencies) {
                            if (!data.dependencies[k]) missing.push(k);
                        }
                        if (!data.tesseract || !data.tesseract.installed) {
                            missing.push('Tesseract OCR');
                        }
                        depText.textContent = '缺少: ' + missing.join(', ');
                    }
                }
            })
            .catch(function () {
                depDot.className = 'dep-dot error';
                depText.textContent = '无法连接到服务器';
            });
    }

    btnRefresh.addEventListener('click', checkHealth);

    // 页面加载时检查
    checkHealth();
});
