# 月之暗面 OCR 工具

`moonshot_ocr` 将运行时存储中的图片或文档上传到 Moonshot 文件提取 API，并返回识别出的文本。

## 配置

必填环境变量：

```dotenv
MOONSHOT_API_KEY=your-api-key
```

文件读取使用当前 Runtime Profile 选中的存储服务。`local` Profile 使用本地文件存储；MinIO 或 COS Profile 需要配置各自的存储变量。

## 输入

工具参数为 `file_key`。支持直接传入文件 Key，也支持包含以下字段之一的文件对象或字符串化对象：

- `key`
- `file_key`
- `path`
- `url`
- `file_path`

工作流连接示例：

```text
开始节点的文件变量 → 月之暗面 OCR.file_key → 文本结果
```

## 执行流程

1. 从输入中解析文件 Key。
2. 通过运行时存储服务下载到临时目录。
3. 调用 `https://api.moonshot.cn/v1` 的 `file-extract` 接口。
4. 读取提取结果并删除 Moonshot 临时文件对象。
5. 返回纯文本或明确的错误信息。

## 常见错误

| 信息 | 检查项 |
| --- | --- |
| `月之暗面API未配置` | `.env` 中是否存在有效的 `MOONSHOT_API_KEY` |
| `未提供文件参数` | 工具节点是否将文件变量绑定到 `file_key` |
| `无法从参数中提取有效的文件key` | 输入对象是否包含受支持的 Key 字段 |
| `无法从存储中下载文件` | 文件是否存在、账号范围是否正确、当前存储 Provider 是否可用 |
| `月之暗面API调用出错` | API Key、网络、文件大小、格式和供应商限额 |
| `未能从文件中提取到文本内容` | 文件是否清晰、未加密并包含可识别内容 |

## 安全与限制

- 文件会发送到 Moonshot API，敏感文件需要符合数据处理要求。
- 大文件和低质量扫描件会增加处理时间并降低识别质量。
- API 调用受供应商的格式、大小、频率和账户额度限制。
- `.env` 和 API Key 不得提交到仓库。
