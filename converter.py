"""
imgpdf2word — 核心转换引擎

支持：
- 文字型 PDF → DOCX（保留段落、表格、字体等格式）
- 扫描件 PDF → 逐页 OCR → DOCX
- 图片（PNG/JPG/BMP/TIFF）→ OCR → DOCX

PDF 类型自动判定：用 PyMuPDF 逐页检测文本覆盖率。
超过阈值(15%)判定为文字型 PDF，走 pdf2docx 直接转换；
低于阈值判定为扫描件，走 OCR 流程。
"""

import os
import re
import shutil
from pathlib import Path
from datetime import datetime

from freeze_utils import is_frozen, get_bundle_dir

# ---------------------------------------------------------------------------
# 可选依赖的导入处理（公安网离线场景下，部分库可能无法安装）
# ---------------------------------------------------------------------------

# Pillow — 必要
try:
    from PIL import Image, ImageEnhance, ImageFilter
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# PyMuPDF — PDF 文本检测 & 页面渲染
try:
    import fitz  # PyMuPDF
    HAS_FITZ = True
except ImportError:
    HAS_FITZ = False

# pdf2docx — 文字型 PDF 直接转 DOCX
try:
    from pdf2docx import Converter as Pdf2DocxConverter
    HAS_PDF2DOCX = True
except ImportError:
    HAS_PDF2DOCX = False

# pytesseract — OCR 引擎
try:
    import pytesseract
    HAS_TESSERACT = True
except ImportError:
    HAS_TESSERACT = False

# python-docx — 生成 Word 文档
try:
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False


# ===================================================================
# Tesseract OCR 路径自动检测
# ===================================================================

def _find_tesseract():
    """
    自动查找 Tesseract OCR 可执行文件。

    搜索顺序:
    1. 环境变量 TESSERACT_CMD
    2. 项目本地 tesseract/ 目录
    3. 系统 PATH
    4. 常见安装路径 (Windows)
    """
    # 1. 环境变量
    env_path = os.environ.get('TESSERACT_CMD', '')
    if env_path and os.path.isfile(env_path):
        return env_path
    if env_path:
        # 可能是目录，尝试拼接 tesseract.exe
        exe = os.path.join(env_path, 'tesseract.exe')
        if os.path.isfile(exe):
            return exe

    # 2. 项目本地 tesseract/ 目录（递归搜索，处理便携包解压子目录）
    base_dir = get_bundle_dir()
    local_tesseract_dir = os.path.join(base_dir, 'tesseract')
    if os.path.isdir(local_tesseract_dir):
        # 先在根目录查找
        direct = os.path.join(local_tesseract_dir, 'tesseract.exe')
        if os.path.isfile(direct):
            return direct
        # 递归搜索子目录（便携包可能解压到 tesseract/Tesseract-OCR/ 等）
        for root, dirs, files in os.walk(local_tesseract_dir):
            for f in files:
                if f.lower() == 'tesseract.exe':
                    return os.path.join(root, f)

    # 3. 系统 PATH（which tesseract）
    path_tesseract = shutil.which('tesseract')
    if path_tesseract:
        return path_tesseract

    # 4. 常见安装路径
    common_paths = [
        os.path.join(os.environ.get('ProgramFiles', 'C:\\Program Files'), 'Tesseract-OCR', 'tesseract.exe'),
        os.path.join(os.environ.get('ProgramFiles(x86)', 'C:\\Program Files (x86)'), 'Tesseract-OCR', 'tesseract.exe'),
        os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Tesseract-OCR', 'tesseract.exe'),
        r'C:\Tesseract-OCR\tesseract.exe',
    ]
    for p in common_paths:
        if os.path.isfile(p):
            return p

    return None


def _get_tessdata_dir():
    """获取 Tesseract tessdata 目录路径"""
    tesseract_exe = _find_tesseract()
    if tesseract_exe:
        # 默认 tessdata 在 tesseract.exe 同级或上级目录
        exe_dir = os.path.dirname(tesseract_exe)
        tessdata = os.path.join(exe_dir, 'tessdata')
        if os.path.isdir(tessdata):
            return tessdata
        # 也检查上级目录（某些安装结构）
        parent_tessdata = os.path.join(os.path.dirname(exe_dir), 'tessdata')
        if os.path.isdir(parent_tessdata):
            return parent_tessdata

    # 项目本地
    base_dir = get_bundle_dir()
    local_tessdata = os.path.join(base_dir, 'tesseract', 'tessdata')
    if os.path.isdir(local_tessdata):
        return local_tessdata
    # 递归搜索子目录
    local_tesseract_dir = os.path.join(base_dir, 'tesseract')
    if os.path.isdir(local_tesseract_dir):
        for root, dirs, files in os.walk(local_tesseract_dir):
            if 'tessdata' in dirs:
                return os.path.join(root, 'tessdata')

    # 环境变量
    env = os.environ.get('TESSDATA_PREFIX', '')
    if env and os.path.isdir(env):
        return env

    return None


# Tesseract 惰性初始化（不在 import 时执行，避免 frozen 环境下路径问题）
_TESSERACT_INITIALIZED = False
_TESSERACT_CMD = None
_TESSDATA_DIR = None


def init_tesseract():
    """
    初始化 Tesseract OCR 配置（惰性调用，仅执行一次）。

    在 frozen 环境中，import 时 sys._MEIPASS 可能尚未就绪，
    因此延迟到首次实际使用时才查找 Tesseract 路径。
    """
    global _TESSERACT_INITIALIZED, _TESSERACT_CMD, _TESSDATA_DIR

    if _TESSERACT_INITIALIZED:
        return

    _TESSERACT_INITIALIZED = True

    if not HAS_TESSERACT:
        return

    _TESSERACT_CMD = _find_tesseract()
    _TESSDATA_DIR = _get_tessdata_dir()

    if _TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = _TESSERACT_CMD

        # In frozen mode, DLLs are in _internal/ root (not tesseract/ subdir).
        # Add get_bundle_dir() to PATH so tesseract.exe can find its DLLs.
        if is_frozen():
            bundle = get_bundle_dir()
            current_path = os.environ.get('PATH', '')
            if bundle not in current_path:
                os.environ['PATH'] = bundle + os.pathsep + current_path

    if _TESSDATA_DIR:
        os.environ.setdefault('TESSDATA_PREFIX', _TESSDATA_DIR)


# ===================================================================
# 常量配置
# ===================================================================

# 支持的图片后缀
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif', '.gif', '.webp'}

# PDF 后缀
PDF_EXTENSIONS = {'.pdf'}

# 扫描件判定阈值：页面文本覆盖率低于此值视为扫描件
SCANNED_TEXT_COVERAGE_THRESHOLD = 0.15

# Tesseract 默认语言
OCR_LANG = 'chi_sim+eng'

# Tesseract 页面分割模式
# 3 = Fully automatic page segmentation, but no OSD (default for most documents)
#     Detects columns, paragraphs, titles automatically — best for mixed layouts.
OCR_PSM = 3

# Tesseract OCR 引擎模式
# 1 = LSTM neural net only (best accuracy for most languages)
OCR_OEM = 1


# ===================================================================
# 工具函数
# ===================================================================

def detect_file_type(filepath: str) -> str:
    """根据扩展名返回文件类型：'pdf' | 'image' | 'unknown'"""
    ext = Path(filepath).suffix.lower()
    if ext in PDF_EXTENSIONS:
        return 'pdf'
    if ext in IMAGE_EXTENSIONS:
        return 'image'
    return 'unknown'


def is_scanned_pdf(filepath: str, threshold: float = SCANNED_TEXT_COVERAGE_THRESHOLD) -> bool:
    """
    检测 PDF 是否为扫描件（图片型 PDF）。

    用 PyMuPDF 逐页提取文本，计算文本字符数占页面面积的比例。
    如果大部分页面文本覆盖率低于阈值，则判定为扫描件。

    Returns:
        True 如果是扫描件（文字很少，需要 OCR）
        False 如果是文字型 PDF
    """
    if not HAS_FITZ:
        raise ImportError("需要安装 PyMuPDF: pip install PyMuPDF")

    doc = fitz.open(filepath)
    page_count = len(doc)

    if page_count == 0:
        doc.close()
        return False

    low_text_pages = 0

    for page in doc:
        text = page.get_text()
        # 计算文本覆盖率：字符数 / 页面像素面积比例
        text_length = len(text.strip())
        page_area = page.rect.width * page.rect.height

        # 用字符数相对于页面面积的归一化值
        coverage = text_length / max(page_area / 100, 1)

        if coverage < threshold:
            low_text_pages += 1

    doc.close()

    # 如果超过一半的页面文本覆盖率低，判定为扫描件
    return low_text_pages > page_count / 2


def get_pdf_page_count(filepath: str) -> int:
    """获取 PDF 页数"""
    if not HAS_FITZ:
        raise ImportError("需要安装 PyMuPDF: pip install PyMuPDF")
    doc = fitz.open(filepath)
    count = len(doc)
    doc.close()
    return count


# ===================================================================
# 图片预处理（OCR 前）
# ===================================================================

def preprocess_image(image: 'Image.Image') -> 'Image.Image':
    """
    对图片进行 OCR 友好预处理（纯 Pillow 实现）：

    1. 转灰度
    2. 去噪（中值滤波 — 去除椒盐噪声和扫描伪影）
    3. 增强对比度（拉伸直方图 → 文字更突出）
    4. 自适应二值化（局部阈值 — 处理不均匀光照）
    5. 锐化
    6. 放大（如果太小，保持宽高比）
    """
    if not HAS_PIL:
        raise ImportError("需要安装 Pillow: pip install Pillow")

    # 1. 转灰度
    if image.mode != 'L':
        image = image.convert('L')

    # 2. 去噪：中值滤波去除椒盐噪声、扫描杂点
    #    size=3 对文字影响最小，同时能清除孤立噪点
    image = image.filter(ImageFilter.MedianFilter(size=3))

    # 3. 增强对比度（比之前的 1.5 更激进，让文字更突出）
    enhancer = ImageEnhance.Contrast(image)
    image = enhancer.enhance(2.0)

    # 4. 局部对比度增强（自适应二值化的 Pillow 近似）
    #    用大窗口模糊作为局部背景估计，减去背景 → 文字更突出
    #    处理扫描件常见的不均匀光照问题
    try:
        blurred = image.filter(ImageFilter.GaussianBlur(radius=20))
        # 用 Image.eval 逐像素减去背景（归一化局部光照）
        # 对于暗文字在亮背景的场景，减去局部均值使背景均匀
        from PIL import ImageChops
        diff = ImageChops.subtract(image, blurred)
        # 混合原图和差值图，保持文字完整性
        image = Image.blend(image, diff, 0.6)
    except Exception:
        pass  # 自适应步骤失败不影响后续流程

    # 5. 锐化：增强文字边缘
    enhancer = ImageEnhance.Sharpness(image)
    image = enhancer.enhance(2.0)

    # 6. 放大：小图片缩放至宽度 ≥ 1200px，保持宽高比
    w, h = image.size
    min_width = 1200
    if w < min_width:
        scale = min_width / w
        image = image.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

    return image


# ===================================================================
# OCR
# ===================================================================

def image_to_text(image: 'Image.Image', lang: str = None, psm: int = None) -> str:
    """
    对单张 PIL Image 执行 OCR，返回识别出的文本。

    Args:
        image: PIL Image 对象
        lang: Tesseract 语言，默认 chi_sim+eng
        psm: 页面分割模式，默认 3（全自动）

    Returns:
        识别出的文本字符串
    """
    if not HAS_TESSERACT:
        raise ImportError("需要安装 pytesseract: pip install pytesseract")
    if not HAS_PIL:
        raise ImportError("需要安装 Pillow: pip install Pillow")

    lang = lang or OCR_LANG
    psm = psm if psm is not None else OCR_PSM

    # --oem 1: LSTM neural net (best accuracy for chi_sim+eng)
    # --psm 3: fully automatic page segmentation
    # -c preserve_interword_spaces=1: keep word spacing for better paragraph layout
    config = f'--oem {OCR_OEM} --psm {psm} -l {lang} -c preserve_interword_spaces=1'
    text = pytesseract.image_to_string(image, config=config)

    return text


def ocr_image_file(image_path: str, lang: str = None) -> str:
    """打开图片文件并执行 OCR，返回文本"""
    if not HAS_PIL:
        raise ImportError("需要安装 Pillow")

    image = Image.open(image_path)
    processed = preprocess_image(image)
    return image_to_text(processed, lang=lang)


# ===================================================================
# OCR 后处理
# ===================================================================

def clean_ocr_text(text: str) -> str:
    """
    清理 OCR 输出中的常见伪影和乱码。

    处理内容：
    1. 合并被错误分割的中文行（单字符孤行合并到上下文）
    2. 移除行首/行尾孤立的标点符号
    3. 统一全角/半角标点
    4. 移除常见的 Tesseract 中文幻影字符
    5. 清理连续空行（保留最多一个空行作为段落分隔）
    """
    if not text:
        return text

    lines = text.split('\n')
    cleaned = []

    for i, line in enumerate(lines):
        stripped = line.strip()

        # 跳过完全空的行（后续统一处理空行）
        if not stripped:
            cleaned.append('')
            continue

        # 移除行首孤立的标点符号（OCR 常见伪影）
        stripped = re.sub(r'^[，。、；：！？…—"\'」』）)]', '', stripped)
        stripped = re.sub(r'[，。、；：！？…—"\'「『（(]$', '', stripped)

        # 中文单字符行可能是误分割，标记为待合并
        # （保留英文单字符如 "I", "a"）
        if len(stripped) == 1 and '一' <= stripped <= '鿿':
            # 单中文字符行：合并到上一行或下一行
            if cleaned and cleaned[-1]:
                cleaned[-1] = cleaned[-1] + stripped
                continue

        # 规范化全角标点（OCR 可能混用全角/半角）
        stripped = stripped.replace(' ,', '，').replace(' .', '。')
        stripped = stripped.replace(' :', '：').replace(' ;', '；')

        # 替换常见 Tesseract 中文幻影字符
        stripped = stripped.replace('囗', '口').replace('囙', '回')

        cleaned.append(stripped)

    # 合并连续空行为单个空行
    result = []
    prev_empty = False
    for line in cleaned:
        if not line:
            if not prev_empty:
                result.append('')
            prev_empty = True
        else:
            result.append(line)
            prev_empty = False

    # 去除首尾空行
    while result and not result[0]:
        result.pop(0)
    while result and not result[-1]:
        result.pop()

    return '\n'.join(result)


# ===================================================================
# DOCX 生成
# ===================================================================

def create_docx_from_text(text: str, output_path: str):
    """
    将 OCR 文本写入 Word 文档。
    保留基本段落结构，统一使用空白行合并逻辑。
    """
    if not HAS_DOCX:
        raise ImportError("需要安装 python-docx: pip install python-docx")

    # 后处理清理 OCR 伪影
    text = clean_ocr_text(text)

    doc = Document()

    # 设置默认字体和段落间距
    style = doc.styles['Normal']
    font = style.font
    font.name = '宋体'
    font.size = Pt(12)
    pf = style.paragraph_format
    pf.space_after = Pt(6)   # 段落间距
    pf.line_spacing = 1.25   # 行距

    # 按行分割文本，保留空行作为段落分隔
    lines = text.split('\n')
    current_paragraph = []

    for line in lines:
        stripped = line.strip()
        if stripped:
            current_paragraph.append(stripped)
        else:
            # 空行 = 段落结束
            if current_paragraph:
                p = doc.add_paragraph(''.join(current_paragraph)
                                      if any('一' <= c <= '鿿' for c in ''.join(current_paragraph))
                                      else ' '.join(current_paragraph))
                p.style.font.size = Pt(12)
                pf = p.paragraph_format
                pf.space_after = Pt(6)
                current_paragraph = []

    # 写入最后一个段落
    if current_paragraph:
        p = doc.add_paragraph(''.join(current_paragraph)
                              if any('一' <= c <= '鿿' for c in ''.join(current_paragraph))
                              else ' '.join(current_paragraph))
        p.style.font.size = Pt(12)
        pf = p.paragraph_format
        pf.space_after = Pt(6)

    # 如果完全没内容，写入空段落
    if not doc.paragraphs:
        doc.add_paragraph(text)

    doc.save(output_path)


def create_docx_from_pages_text(pages_text: list, output_path: str):
    """
    多页 OCR 结果写入 Word 文档。
    复用与 create_docx_from_text 相同的段落合并逻辑。

    pages_text: 每页的文本字符串列表
    """
    if not HAS_DOCX:
        raise ImportError("需要安装 python-docx")

    doc = Document()

    style = doc.styles['Normal']
    font = style.font
    font.name = '宋体'
    font.size = Pt(12)
    pf = style.paragraph_format
    pf.space_after = Pt(6)
    pf.line_spacing = 1.25

    for i, text in enumerate(pages_text):
        # 后处理清理 OCR 伪影
        text = clean_ocr_text(text)

        # 每页添加一个页码标记
        if len(pages_text) > 1:
            heading = doc.add_paragraph()
            heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = heading.add_run(f'—— 第 {i + 1} 页 ——')
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(128, 128, 128)

        # 统一段落构造：按空白行分段，同一段内的行用空格合并（英文）或直接拼接（中文）
        lines = text.split('\n')
        current_paragraph = []

        for line in lines:
            stripped = line.strip()
            if stripped:
                current_paragraph.append(stripped)
            else:
                if current_paragraph:
                    merged = ''.join(current_paragraph) \
                        if any('一' <= c <= '鿿' for c in ''.join(current_paragraph)) \
                        else ' '.join(current_paragraph)
                    p = doc.add_paragraph(merged)
                    p.style.font.size = Pt(12)
                    pf_p = p.paragraph_format
                    pf_p.space_after = Pt(6)
                    current_paragraph = []

        # 写入当前页最后一个段落
        if current_paragraph:
            merged = ''.join(current_paragraph) \
                if any('一' <= c <= '鿿' for c in ''.join(current_paragraph)) \
                else ' '.join(current_paragraph)
            p = doc.add_paragraph(merged)
            p.style.font.size = Pt(12)
            pf_p = p.paragraph_format
            pf_p.space_after = Pt(6)

    # 如果完全没内容
    if not doc.paragraphs:
        doc.add_paragraph('\n'.join(pages_text))

    doc.save(output_path)


# ===================================================================
# PDF 转换
# ===================================================================

def pdf_to_docx_textbased(pdf_path: str, output_path: str):
    """
    文字型 PDF 直接用 pdf2docx 转换为 DOCX。
    保留段落、表格、字体等格式。
    """
    if not HAS_PDF2DOCX:
        raise ImportError("需要安装 pdf2docx: pip install pdf2docx")

    cv = Pdf2DocxConverter(pdf_path)
    cv.convert(output_path)
    cv.close()


def pdf_to_docx_scanned(pdf_path: str, output_path: str, lang: str = None):
    """
    扫描件 PDF：用 PyMuPDF 逐页渲染为图片 → OCR → 写入 DOCX。

    使用 PyMuPDF 内置的页面渲染（page.get_pixmap()），无需外部 poppler。
    """
    if not HAS_FITZ:
        raise ImportError("需要安装 PyMuPDF: pip install PyMuPDF")
    if not HAS_TESSERACT:
        raise ImportError("需要安装 pytesseract")
    if not HAS_PIL:
        raise ImportError("需要安装 Pillow")
    if not HAS_DOCX:
        raise ImportError("需要安装 python-docx")

    lang = lang or OCR_LANG

    doc = fitz.open(pdf_path)

    # 逐页渲染 → OCR
    pages_text = []
    for page in doc:
        # PyMuPDF 内置渲染（300 DPI）
        pix = page.get_pixmap(dpi=300)
        # 转为 PIL Image
        img = Image.frombytes('RGB', [pix.width, pix.height], pix.samples)
        processed = preprocess_image(img)
        text = image_to_text(processed, lang=lang)
        pages_text.append(text)

    doc.close()

    # 生成 DOCX
    create_docx_from_pages_text(pages_text, output_path)


def pdf_to_docx_auto(pdf_path: str, output_path: str) -> str:
    """
    自动判断 PDF 类型并选择最佳转换方式。

    返回描述字符串: 'textbased' | 'scanned'
    """
    if is_scanned_pdf(pdf_path):
        pdf_to_docx_scanned(pdf_path, output_path)
        return 'scanned'
    else:
        pdf_to_docx_textbased(pdf_path, output_path)
        return 'textbased'


# ===================================================================
# 主入口
# ===================================================================

def convert(filepath: str, output_dir: str = None, output_filename: str = None) -> dict:
    """
    主转换入口。自动识别文件类型并转换为 DOCX。

    Args:
        filepath: 输入文件路径
        output_dir: 输出目录，默认为输入文件所在目录下的 outputs/
        output_filename: 输出文件名（不含扩展名），默认使用输入文件名 + 时间戳

    Returns:
        dict: {
            'success': bool,
            'output_path': str,       # 生成的 docx 绝对路径
            'method': str,            # 'pdf-textbased' | 'pdf-scanned' | 'image-ocr'
            'message': str,           # 结果描述
            'page_count': int | None, # PDF 页数（图片为 None）
        }
    """
    filepath = os.path.abspath(filepath)

    if not os.path.exists(filepath):
        return {
            'success': False,
            'output_path': None,
            'method': None,
            'message': f'文件不存在: {filepath}',
            'page_count': None,
        }

    file_type = detect_file_type(filepath)

    if file_type == 'unknown':
        return {
            'success': False,
            'output_path': None,
            'method': None,
            'message': f'不支持的文件类型: {Path(filepath).suffix}。支持: PDF, PNG, JPG, BMP, TIFF',
            'page_count': None,
        }

    # 确定输出路径
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(filepath), 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    input_stem = Path(filepath).stem
    if output_filename is None:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_filename = f'{input_stem}_{timestamp}'

    output_path = os.path.join(output_dir, f'{output_filename}.docx')

    # 确保不覆盖已存在的文件
    counter = 1
    while os.path.exists(output_path):
        output_path = os.path.join(output_dir, f'{output_filename}_{counter}.docx')
        counter += 1

    try:
        init_tesseract()  # 惰性初始化 Tesseract（frozen 安全）

        if file_type == 'pdf':
            # 先检测检查是否有必要的 PDF 依赖
            if not HAS_FITZ:
                return {
                    'success': False,
                    'output_path': None,
                    'method': None,
                    'message': '需要安装 PyMuPDF 以处理 PDF 文件: pip install PyMuPDF',
                    'page_count': None,
                }

            page_count = get_pdf_page_count(filepath)
            method = pdf_to_docx_auto(filepath, output_path)

            return {
                'success': True,
                'output_path': output_path,
                'method': f'pdf-{method}',
                'message': f'PDF 转换完成（{method}，{page_count} 页）',
                'page_count': page_count,
            }

        elif file_type == 'image':
            if not HAS_PIL:
                return {
                    'success': False,
                    'output_path': None,
                    'method': None,
                    'message': '需要安装 Pillow: pip install Pillow',
                    'page_count': None,
                }
            if not HAS_TESSERACT:
                return {
                    'success': False,
                    'output_path': None,
                    'method': None,
                    'message': '需要安装 pytesseract: pip install pytesseract',
                    'page_count': None,
                }

            text = ocr_image_file(filepath)
            create_docx_from_text(text, output_path)

            return {
                'success': True,
                'output_path': output_path,
                'method': 'image-ocr',
                'message': f'图片 OCR 转换完成',
                'page_count': None,
            }

    except Exception as e:
        return {
            'success': False,
            'output_path': None,
            'method': None,
            'message': f'转换失败: {str(e)}',
            'page_count': None,
        }


# ===================================================================
# 依赖检测工具
# ===================================================================

def check_dependencies() -> dict:
    """检测所有依赖库的可用性，用于诊断"""
    return {
        'Pillow': HAS_PIL,
        'PyMuPDF (fitz)': HAS_FITZ,
        'pdf2docx': HAS_PDF2DOCX,
        'pytesseract': HAS_TESSERACT,
        'python-docx': HAS_DOCX,
    }


def check_tesseract() -> dict:
    """检测 Tesseract OCR 引擎是否可用"""
    init_tesseract()  # 确保已完成路径配置

    if not HAS_TESSERACT:
        return {'installed': False, 'version': None, 'languages': []}

    try:
        version = pytesseract.get_tesseract_version()
        langs = pytesseract.get_languages()
        return {
            'installed': True,
            'version': str(version),
            'languages': langs,
            'has_chinese': 'chi_sim' in langs,
        }
    except Exception as e:
        return {
            'installed': False,
            'version': None,
            'languages': [],
            'error': str(e),
        }
