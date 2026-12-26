from flask import Flask, request, jsonify
from paddleocr import PaddleOCR
from PIL import Image
from pdf2image import convert_from_bytes
import io
import numpy as np
import traceback

app = Flask(__name__)

# 初始化 OCR（使用中文模型）
ocr = PaddleOCR(use_angle_cls=True, lang="ch")

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files['file']
    filename = file.filename.lower()
    text_result = ""

    try:
        # ✅ 圖片類格式處理
        if filename.endswith(('.png', '.jpg', '.jpeg', '.bmp', '.gif')):
            image = Image.open(io.BytesIO(file.read()))
            image = image.convert("RGB")
            image_np = np.array(image)
            ocr_result = ocr.ocr(image_np, cls=True)

            for line in ocr_result:
                for word_info in line:
                    text_result += word_info[1][0]

        # ✅ PDF格式處理
        elif filename.endswith('.pdf'):
            pdf_bytes = file.read()
            images = convert_from_bytes(pdf_bytes)
            for page_image in images:
                image_np = np.array(page_image.convert("RGB"))
                ocr_result = ocr.ocr(image_np, cls=True)
                for line in ocr_result:
                    for word_info in line:
                        text_result += word_info[1][0]

        # ✅ 純文字格式處理（md、txt）
        elif filename.endswith(('.txt', '.md')):
            text_result = file.read().decode('utf-8')

        else:
            return jsonify({"error": "不支援的檔案格式"}), 400

        if not text_result.strip():
            raise ValueError("未識別到任何文字內容")

        response = jsonify({
            "message": "OCR處理完成",
            "filename": filename,
            "text": text_result
        })
        response.headers['Content-Type'] = 'application/json; charset=utf-8'
        return response, 200

    except Exception as e:
        error_details = traceback.format_exc()
        print(f"Error: {error_details}")
        return jsonify({
            "error": str(e),
            "error_details": error_details
        }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
