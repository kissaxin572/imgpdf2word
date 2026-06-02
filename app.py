"""
imgpdf2word — Flask Web 应用

提供网页界面上传图片/PDF 文件，自动转换为 Word 文档并下载。
"""

import os
import sys
import uuid
import socket
import webbrowser
from pathlib import Path
from datetime import datetime

from flask import (
    Flask, render_template, request, jsonify, send_file, url_for
)

from freeze_utils import is_frozen, get_bundle_dir, get_data_dir

# ---------------------------------------------------------------------------
# 初始化 — 路径（freeze-aware）
# ---------------------------------------------------------------------------

# bundle_dir: 只读资源（templates, static）
bundle_dir = get_bundle_dir()

# uploads / outputs: 可写数据目录
UPLOAD_DIR = get_data_dir('uploads')
OUTPUT_DIR = get_data_dir('outputs')

app = Flask(
    __name__,
    template_folder=os.path.join(bundle_dir, 'templates'),
    static_folder=os.path.join(bundle_dir, 'static'),
)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB 上传限制

# 如果 frozen 则禁用 Flask 的 debug 模式（reloader 与 PyInstaller 不兼容）
_is_debug = os.environ.get('IMGPDF2WORD_DEBUG', '').lower() in ('1', 'true', 'yes')
if is_frozen():
    _is_debug = False

# ---------------------------------------------------------------------------
# 文件扩展名白名单
# ---------------------------------------------------------------------------

ALLOWED_EXTENSIONS = {
    '.pdf', '.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif', '.gif', '.webp',
}


def allowed_file(filename: str) -> bool:
    """检查文件扩展名是否在白名单中"""
    ext = Path(filename).suffix.lower()
    return ext in ALLOWED_EXTENSIONS


def get_file_icon(filename: str) -> str:
    """根据文件名返回图标emoji"""
    ext = Path(filename).suffix.lower()
    if ext == '.pdf':
        return '📄'
    return '🖼️'


# ---------------------------------------------------------------------------
# 路由
# ---------------------------------------------------------------------------

@app.route('/')
def index():
    """主页 — 上传页面"""
    return render_template('index.html')


@app.route('/health')
def health():
    """健康检查 + 依赖状态"""
    from converter import check_dependencies, check_tesseract
    return jsonify({
        'status': 'ok',
        'dependencies': check_dependencies(),
        'tesseract': check_tesseract(),
    })


@app.route('/upload', methods=['POST'])
def upload():
    """
    处理文件上传并转换。

    请求: multipart/form-data, file 字段
    返回: JSON {
        success: bool,
        output_filename: str,   # 下载用的文件名
        download_url: str,      # 下载链接
        method: str,            # 转换方式
        message: str,           # 描述
    }
    """
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': '未选择文件'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'success': False, 'message': '文件名为空'}), 400

    if not allowed_file(file.filename):
        return jsonify({
            'success': False,
            'message': f'不支持的文件类型: {Path(file.filename).suffix}。'
                       f'支持: PDF, PNG, JPG, BMP, TIFF'
        }), 400

    # 保存上传文件（用 UUID 避免文件名冲突）
    ext = Path(file.filename).suffix.lower()
    unique_name = f'{uuid.uuid4().hex}{ext}'
    upload_path = os.path.join(UPLOAD_DIR, unique_name)
    file.save(upload_path)

    try:
        from converter import convert

        # 生成输出文件名（保留原文件名）
        original_stem = Path(file.filename).stem
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_filename = f'{original_stem}_{timestamp}'

        result = convert(upload_path, OUTPUT_DIR, output_filename)

        if result['success']:
            # 生成下载用的文件名（仅文件名，不含路径）
            download_name = os.path.basename(result['output_path'])

            return jsonify({
                'success': True,
                'output_filename': download_name,
                'download_url': url_for('download', filename=download_name),
                'method': result.get('method', 'unknown'),
                'message': result.get('message', '转换成功'),
                'page_count': result.get('page_count'),
            })
        else:
            return jsonify({
                'success': False,
                'message': result.get('message', '转换失败'),
            }), 500

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'转换过程出错: {str(e)}',
        }), 500

    finally:
        # 清理上传的临时文件
        try:
            if os.path.exists(upload_path):
                os.remove(upload_path)
        except Exception:
            pass


@app.route('/download/<filename>')
def download(filename: str):
    """下载生成的 DOCX 文件"""
    # 安全校验：防止路径穿越
    if '..' in filename or '/' in filename or '\\' in filename:
        return 'Invalid filename', 400

    filepath = os.path.join(OUTPUT_DIR, filename)
    if not os.path.exists(filepath):
        return 'File not found', 404

    return send_file(
        filepath,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )


@app.route('/cleanup', methods=['POST'])
def cleanup():
    """清理超过 1 小时的输出文件"""
    import time
    now = time.time()
    count = 0
    for f in os.listdir(OUTPUT_DIR):
        fpath = os.path.join(OUTPUT_DIR, f)
        if os.path.isfile(fpath) and (now - os.path.getmtime(fpath)) > 3600:
            os.remove(fpath)
            count += 1
    return jsonify({'success': True, 'cleaned': count})


# ---------------------------------------------------------------------------
# 启动
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    # Fix Windows GBK terminal encoding for Unicode characters (✓ ✗)
    if sys.platform == 'win32':
        try:
            sys.stdout.reconfigure(encoding='utf-8')
            sys.stderr.reconfigure(encoding='utf-8')
        except Exception:
            pass

    print('=' * 60)
    print('  imgpdf2word — 图片/PDF 转 Word 工具')
    print('=' * 60)

    # 检测依赖
    from converter import check_dependencies, check_tesseract, init_tesseract
    init_tesseract()  # 惰性初始化 Tesseract（frozen 下更安全）

    deps = check_dependencies()
    print('\n[依赖状态]')
    for name, ok in deps.items():
        print(f'  {"✓" if ok else "✗"} {name}')

    tesseract = check_tesseract()
    if tesseract['installed']:
        print(f'  ✓ Tesseract OCR v{tesseract["version"]}')
        print(f'    语言: {", ".join(tesseract["languages"])}')
        if not tesseract['has_chinese']:
            print('    ⚠ 未检测到中文语言包 (chi_sim)，OCR 中文识别可能不可用')
    else:
        print('  ✗ Tesseract OCR 未安装或配置不正确')
        print('    请安装 Tesseract OCR 并安装中文语言包')

    print()

    # 获取本机 IP 用于 LAN 访问提示
    try:
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
    except Exception:
        local_ip = '127.0.0.1'

    local_url = 'http://127.0.0.1:5000'
    lan_url = f'http://{local_ip}:5000'

    print(f'  本地访问: {local_url}')
    if local_ip != '127.0.0.1':
        print(f'  局域网访问: {lan_url}')
    print()
    print('  关闭此窗口即可停止服务。')
    print('=' * 60)

    # 自动打开浏览器（仅 frozen 模式；dev 模式用户手动打开）
    if is_frozen():
        webbrowser.open(local_url)

    app.run(
        host='0.0.0.0',
        port=5000,
        debug=_is_debug,
        use_reloader=False,  # reloader 与 PyInstaller 不兼容
    )
