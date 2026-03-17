---
name: docx2pdf
description: 将 DOCX 格式的 Word 文档转换为 PDF 格式，支持批量转换和自定义输出路径，将docx转换成pdf
homepage: https://github.com/python-openxml/python-docx
---

# DOCX 转 PDF 技能

## 功能说明

将 Microsoft Word 文档（.docx 格式）转换为 PDF 格式。

## 使用方法

### 基本用法
```
@技能 docx2pdf
将文档转换为 PDF
```

### 带附件使用
上传 DOCX 文件后调用：
```
@技能 docx2pdf
将上传的文档转换为 PDF 格式
```

## 输入参数

- `task`: 任务描述（可选）
- `files`: 附件文件列表，支持 .docx 格式

## 输出结果

- 转换后的 PDF 文件
- 转换状态和错误信息

## 依赖

- Python 3.8+
- docx2pdf 库
