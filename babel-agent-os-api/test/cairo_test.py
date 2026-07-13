#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
测试Cairo库和WeasyPrint的功能
"""

def test_cairo_import():
    """
    测试Cairo库的导入
    """
    print("开始测试Cairo库导入...", flush=True)
    try:
        # 导入必要的库
        import gi
        gi.require_version('Pango', '1.0')
        from gi.repository import Pango
        import cairo
        print("✅ 成功导入Cairo库", flush=True)
        return True
    except ImportError as e:
        print(f"❌ 导入Cairo库失败: {str(e)}", flush=True)
        return False
    except Exception as e:
        print(f"⚠️ Cairo库导入时发生错误: {str(e)}", flush=True)
        return False

def test_weasyprint_import():
    """
    测试WeasyPrint库的导入
    """
    print("开始测试WeasyPrint库导入...", flush=True)
    try:
        from weasyprint import HTML, CSS
        from weasyprint.document import Document
        print("✅ 成功导入WeasyPrint库", flush=True)
        return True
    except ImportError as e:
        print(f"❌ 导入WeasyPrint库失败: {str(e)}", flush=True)
        return False
    except Exception as e:
        print(f"⚠️ WeasyPrint库导入时发生错误: {str(e)}", flush=True)
        return False

def test_pymupdf_import():
    """
    测试PyMuPDF库的导入
    """
    print("开始测试PyMuPDF库导入...", flush=True)
    try:
        import fitz
        print("✅ 成功导入PyMuPDF库", flush=True)
        return True
    except ImportError as e:
        print(f"❌ 导入PyMuPDF库失败: {str(e)}", flush=True)
        return False
    except Exception as e:
        print(f"⚠️ PyMuPDF库导入时发生错误: {str(e)}", flush=True)
        return False

def test_html_to_pdf():
    """
    测试HTML转PDF功能
    """
    print("开始测试HTML转PDF功能...", flush=True)
    try:
        from weasyprint import HTML
        import io

        # 创建一个简单的HTML
        html_content = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body { font-family: Arial; padding: 20px; }
                h1 { color: blue; }
            </style>
        </head>
        <body>
            <h1>测试HTML转PDF</h1>
            <p>这是一个测试页面，用于验证WeasyPrint是否正常工作。</p>
        </body>
        </html>
        """

        # 使用WeasyPrint转换为PDF
        pdf_bytes = io.BytesIO()
        HTML(string=html_content).write_pdf(target=pdf_bytes)

        # 检查是否生成了有效的PDF
        if pdf_bytes.getvalue().startswith(b'%PDF'):
            print("✅ 成功将HTML转换为PDF", flush=True)
            return True
        else:
            print("❌ HTML转PDF失败: 生成的内容不是有效的PDF", flush=True)
            return False
    except Exception as e:
        print(f"❌ HTML转PDF失败: {str(e)}", flush=True)
        return False

if __name__ == "__main__":
    print("=== 开始测试组件功能 ===", flush=True)
    test_cairo_import()
    test_weasyprint_import()
    test_pymupdf_import()
    test_html_to_pdf()
    print("=== 测试完成 ===", flush=True)