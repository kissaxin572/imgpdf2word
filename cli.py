#!/usr/bin/env python
"""
imgpdf2word — 命令行工具

用法:
    python cli.py <input_file>                # 自动转换，输出到 outputs/ 目录
    python cli.py <input_file> -o output.docx  # 指定输出路径
    python cli.py <input_file> --dir out/      # 指定输出目录
    python cli.py --check                      # 检查依赖状态
    python cli.py --help                       # 显示帮助

示例:
    python cli.py report.pdf
    python cli.py scan.jpg -o result.docx
    python cli.py document.pdf --dir ./converted/
"""

import os
import sys
import argparse
from pathlib import Path

# 修复 Windows GBK 终端编码问题
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

# 添加项目根目录到 sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from converter import (
    convert, check_dependencies, check_tesseract,
    detect_file_type, IMAGE_EXTENSIONS, PDF_EXTENSIONS,
)

_ALLOWED_EXTENSIONS = IMAGE_EXTENSIONS | PDF_EXTENSIONS


def print_banner():
    print('''
╔══════════════════════════════════════════════╗
║     imgpdf2word — 图片/PDF 转 Word 工具     ║
╚══════════════════════════════════════════════╝
''')


def cmd_check():
    """检查依赖状态"""
    print_banner()
    print('[依赖库状态]')
    deps = check_dependencies()
    all_ok = True
    for name, ok in deps.items():
        status = '✓ 已安装' if ok else '✗ 未安装'
        print(f'  {status}  {name}')
        if not ok:
            all_ok = False

    print()
    print('[Tesseract OCR 引擎]')
    ts = check_tesseract()
    if ts['installed']:
        print(f'  ✓ 已安装 (v{ts["version"]})')
        print(f'  可用语言: {", ".join(ts["languages"])}')
        if not ts['has_chinese']:
            print('  ⚠ 未检测到中文语言包 (chi_sim)，中文 OCR 不可用')
            print('    下载地址: https://github.com/tesseract-ocr/tessdata')
    else:
        print('  ✗ 未安装或 pytesseract 找不到 Tesseract')
        print('    Windows: 下载安装 https://github.com/UB-Mannheim/tesseract/wiki')
        print('    安装后添加到 PATH，或设置 TESSERACT_CMD 环境变量')
        all_ok = False

    print()
    if all_ok:
        print('所有依赖已就绪，可以正常使用。')
    else:
        print('部分依赖缺失，请安装后再使用。')

    return 0 if all_ok else 1


def cmd_convert(input_path: str, output_path: str = None, output_dir: str = None):
    """执行文件转换"""
    print_banner()

    input_path = os.path.abspath(input_path)
    if not os.path.exists(input_path):
        print(f'✗ 文件不存在: {input_path}')
        return 1

    file_type = detect_file_type(input_path)
    print(f'输入文件: {input_path}')
    print(f'文件类型: {file_type if file_type != "unknown" else "不支持"}')

    if file_type == 'unknown':
        ext = Path(input_path).suffix
        print(f'✗ 不支持的文件类型: {ext}')
        supported = ', '.join(sorted(e.lstrip('.') for e in _ALLOWED_EXTENSIONS))
        print(f'  支持的类型: {supported}')
        return 1

    print('正在转换...')

    # 如果指定了完整输出路径
    if output_path:
        output_path = os.path.abspath(output_path)
        output_dir = os.path.dirname(output_path)
        output_stem = Path(output_path).stem
    else:
        output_dir = output_dir or os.path.join(os.getcwd(), 'outputs')
        output_stem = None

    result = convert(input_path, output_dir, output_stem)

    if result['success']:
        print(f'✓ 转换成功!')
        print(f'  输出文件: {result["output_path"]}')
        print(f'  转换方式: {result["method"]}')
        if result.get('page_count'):
            print(f'  PDF 页数: {result["page_count"]}')
        return 0
    else:
        print(f'✗ {result["message"]}')
        return 1


def main():
    parser = argparse.ArgumentParser(
        prog='imgpdf2word',
        description='将图片或 PDF 文件转换为 Word (.docx) 文档',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  python cli.py report.pdf              自动转换到 outputs/ 目录
  python cli.py scan.jpg -o result.docx  指定输出文件名
  python cli.py doc.pdf --dir ./out/     指定输出目录
  python cli.py --check                  检查依赖状态
        '''
    )

    parser.add_argument(
        'input',
        nargs='?',
        help='输入文件路径 (PDF 或图片)',
    )

    parser.add_argument(
        '-o', '--output',
        default=None,
        help='输出 .docx 文件路径（覆盖默认输出）',
    )

    parser.add_argument(
        '--dir',
        default=None,
        help='输出目录（默认: ./outputs/）',
    )

    parser.add_argument(
        '--check',
        action='store_true',
        help='检查所有依赖是否就绪',
    )

    args = parser.parse_args()

    # --check 模式
    if args.check:
        return cmd_check()

    # 转换模式
    if not args.input:
        parser.print_help()
        print('\n提示: 请提供输入文件路径，或使用 --check 检查依赖')
        return 1

    return cmd_convert(args.input, args.output, args.dir)


if __name__ == '__main__':
    sys.exit(main())
