# imgpdf2word — 图片/PDF 转 Word 工具

将图片（PNG/JPG/BMP/TIFF）和 PDF 文件转换为 Word（.docx）文档，支持**离线部署**。

## ✨ 功能

- **文字型 PDF** → `pdf2docx` 直接转换，保留段落、表格、字体格式
- **扫描件 PDF** → PyMuPDF 自动检测 → 逐页渲染 + OCR 识别
- **图片文件** → 预处理增强（去噪/对比度/光照补偿）→ OCR 识别
- **Web 界面** → 拖拽上传，一键下载 .docx
- **命令行** → 支持批量处理和脚本集成

**OCR 语言**：中文简体 + 英文 | **PDF 判定阈值**：文本覆盖率 15%

## 🚀 快速开始

### 普通用户（Windows）

1. 下载 `imgpdf2word-setup.exe` 安装程序
2. 双击运行 → 选择安装路径 → 完成
3. 双击桌面快捷方式 → 浏览器自动打开 `http://127.0.0.1:5000`

> 无需 Python、无需联网、无需手动配置。支持局域网内其他设备访问。

### 开发者

```bash
# 安装依赖
pip install -r requirements.txt

# 启动 Web 服务
python app.py           # → http://127.0.0.1:5000

# 命令行使用
python cli.py report.pdf
python cli.py scan.jpg -o result.docx
python cli.py --check
```

## 🔧 命令行

```bash
python cli.py input.pdf                  # 自动识别类型并转换
python cli.py input.pdf -o output.docx   # 指定输出文件名
python cli.py input.jpg --dir ./out/     # 指定输出目录
python cli.py --check                    # 检查依赖状态
```

## 🧠 转换流程

```
上传文件 → 识别类型 ─┬─ PDF  → PyMuPDF 逐页检测文本覆盖率
                     │         ├─ ≥15% → pdf2docx 直接转换（保留格式）
                     │         └─ <15% → 扫描件 → 渲染页面 → OCR
                     │
                     └─ 图片 → 预处理增强 → OCR → 生成 DOCX
```

### OCR 预处理增强

| 步骤 | 方法 | 效果 |
|------|------|------|
| 灰度化 | `convert('L')` | 统一色彩通道 |
| 去噪 | `MedianFilter(3)` | 清除扫描伪影、椒盐噪声 |
| 对比度增强 | `Contrast(2.0)` | 文字更突出 |
| 局部光照补偿 | `GaussianBlur(20)` + 减背景 | 处理扫描件不均匀光照 |
| 锐化 | `Sharpness(2.0)` | 增强文字边缘 |
| 放大 | `LANCZOS` 缩放至 ≥1200px | 小尺寸图片细节增强 |

### Tesseract 配置

- `--oem 1`：LSTM 神经引擎（中文识别精度最高）
- `--psm 3`：全自动页面分割（支持多栏、标题、表格）
- `-c preserve_interword_spaces=1`：保留词间距

## 📂 项目结构

```
imgpdf2word/
├── app.py                 # Flask Web 应用入口
├── cli.py                 # 命令行工具
├── converter.py           # 核心转换引擎（PDF判定/OCR/DOCX生成）
├── freeze_utils.py        # Freeze-aware 路径工具
│
├── requirements.txt       # Python 依赖清单
├── pyproject.toml         # 项目元数据
├── README.md
├── .gitignore
│
├── imgpdf2word.spec       # PyInstaller 构建配置
├── build.bat              # 一键构建（PyInstaller + Inno Setup）
├── installer.iss          # Inno Setup 安装程序脚本
├── download_deps.bat      # 外网依赖预下载
│
├── templates/             # Flask 模板
│   └── index.html
├── static/                # 前端资源
│   ├── css/style.css
│   └── js/main.js
│
├── tesseract/             # 便携 Tesseract OCR（构建时捆绑，gitignore）
├── offline_packages/      # 离线 pip 包 + 语言数据
│
├── uploads/               # 临时上传目录
├── outputs/               # 生成的 DOCX 输出
├── Output/                # Inno Setup 安装程序输出
└── dist/                  # PyInstaller 构建输出
```

## 👨‍💻 开发指南

### 环境要求

- Python 3.10+
- [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/releases)（安装到项目 `tesseract/` 目录）
- [Inno Setup 6](https://jrsoftware.org/isinfo.php)（仅构建安装程序时需要）

### 构建 Windows 安装程序

```bash
# 1. 构建应用捆绑（需要先安装 Tesseract 到 tesseract/）
build.bat

# 2. 构建安装程序
iscc installer.iss
# → Output/imgpdf2word-setup.exe
```

### 更新离线依赖

在外网环境运行 `download_deps.bat`，自动下载所有 `.whl` 包到 `offline_packages/`。

## ❓ 常见问题

**Q: 公安网部署后还需要联网吗？**
A: 不需要。安装程序是自包含的，内置 Python 运行时 + Tesseract OCR + 所有依赖。

**Q: 扫描件/图片 OCR 效果不理想？**
A: 确保原图清晰、光照均匀。程序已包含预处理增强（去噪、对比度增强、局部光照补偿）。对于过度模糊的文档，可尝试提高扫描 DPI。

**Q: 支持哪些格式？**
A: 输入 — PDF, PNG, JPG, BMP, TIFF, GIF, WebP。输出 — DOCX。

**Q: 可以非管理员运行吗？**
A: 可以。安装时选择用户目录（`%LOCALAPPDATA%\imgpdf2word`）即可。

**Q: 安装包有多大？**
A: 约 91 MB（LZMA2 压缩），安装后约 331 MB。

## 📄 许可证

MIT License
