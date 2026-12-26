# PaddleOCR 文档识别服务

基于 Flask 与 PaddleOCR 的独立 OCR HTTP 服务，支持中文图片、PDF 和 UTF-8 文本文件。

## 支持格式

| 类型 | 扩展名 | 处理方式 |
| --- | --- | --- |
| 图片 | `.png`, `.jpg`, `.jpeg`, `.bmp`, `.gif` | PaddleOCR 中文模型与方向分类 |
| PDF | `.pdf` | Poppler 转为逐页图片后执行 OCR |
| 文本 | `.txt`, `.md` | 直接按 UTF-8 读取 |

## Docker 启动

```bash
cd babel-agent-os-docker/middleware/PaddleOCR
docker compose up --build -d
```

服务监听 <http://127.0.0.1:5000>。查看日志：

```bash
docker compose logs -f paddleocr
```

停止服务：

```bash
docker compose down
```

也可以直接构建和运行：

```bash
docker build -t babel-paddleocr .
docker run --rm -p 5000:5000 --name babel-paddleocr babel-paddleocr
```

首次构建需要下载 Python 依赖和 PaddleOCR 模型，构建与首次启动时间会较长。

## API

### `POST /upload`

请求类型：`multipart/form-data`

| 字段 | 类型 | 必填 | 内容 |
| --- | --- | --- | --- |
| `file` | 文件 | 是 | 图片、PDF、TXT 或 Markdown 文件 |

请求示例：

```bash
curl --fail-with-body \
  -X POST \
  -F "file=@/absolute/path/example.jpg" \
  http://127.0.0.1:5000/upload
```

成功响应：

```json
{
  "message": "OCR處理完成",
  "filename": "example.jpg",
  "text": "识别出的文本内容"
}
```

错误响应：

- `400`：缺少 `file` 字段或文件格式不支持
- `500`：文件读取、PDF 转换、OCR 或文本解码失败

## 文件结构

```text
PaddleOCR/
├── app.py              # Flask API 与 OCR 处理
├── Dockerfile          # Python 3.9、Poppler 与 OCR 依赖
├── docker-compose.yml  # 本地容器配置
├── requirements.txt    # Python 依赖
└── .dockerignore       # 构建上下文排除项
```

## 运行限制

- 当前接口未配置认证、上传大小限制、请求超时和并发队列，只适合受控内网或本地环境。
- PDF 会在内存中转换为图片，大文件可能占用较多内存和处理时间。
- 成功结果直接拼接 OCR 文本，不保留版面、页码和坐标信息。
- 当前 `500` 响应包含 traceback；对外部署前需要关闭详细错误返回并接入统一日志。
- 反向代理对外暴露时需要增加认证、限流、文件大小限制、超时和 HTTPS。
