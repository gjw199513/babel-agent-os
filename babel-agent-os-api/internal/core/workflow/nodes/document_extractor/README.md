# 文档提取器节点

`DocumentExtractorNode` 从工作流输入的文件对象中提取文本，并将结果作为字符串列表写入节点输出。

## 输入

节点读取名为 `files` 的输入变量，支持：

- 单个文件对象或 `UploadFile` 模型
- 文件对象数组
- 文件 Key 或路径字符串
- JSON/Python 字典字符串
- JSON/Python 数组字符串

文件对象可以使用 `key`、`file_key`、`path`、`url` 或 `file_path` 字段传递存储 Key。

## 配置

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `is_array_file` | `bool` | `false` | 标记输入是否按文件数组配置 |
| `output_var_name` | `str` | `contents` | 文档提取输出名称 |
| `inputs` | `VariableEntity[]` | `files` | 输入变量定义 |
| `outputs` | `VariableEntity[]` | `contents` | `LIST_STRING` 输出定义 |

## 输出

```json
{
  "contents": ["第一个文档的文本", "第二个文档的文本"],
  "metadata": {
    "total_documents": 2,
    "processed_count": 2,
    "failed_count": 0
  }
}
```

无法处理的单个文件会计入 `failed_count`，其他文件继续执行。节点级异常会将本次节点结果标记为 `FAILED`。

## 处理流程

1. 从工作流状态解析 `files`。
2. 将单文件、数组和字符串形式统一为文件列表。
3. 通过当前运行时存储服务将文件下载到临时目录。
4. 调用 `FileExtractor.load_from_file()` 提取文本。
5. 汇总 `contents` 与处理统计并写入节点结果。

`FileExtractor` 当前覆盖 Excel、PDF、TXT、Markdown、HTML、CSV、PowerPoint、XML 和 Word 等格式；最终可用性取决于对应解析依赖和文件内容。

## 工作流连接

```text
开始节点的文件输入 → 文档提取器 → LLM / 代码 / 模板节点
```

下游节点通常引用 `文档提取器节点ID.contents`。
