# 知衡 AI 阅卷台

这是一个可本地运行的 AI 阅卷产品 MVP，包含阅卷工作台、分步文件上传、基础文件解析和任务存储。

## 启动

在项目目录运行：

```powershell
python server.py
```

然后打开 `http://127.0.0.1:8000`。不要直接双击 `index.html`，因为直接打开时浏览器无法调用本地上传接口。

## 当前支持

- 标准试卷：PDF、DOCX、TXT
- 参考答案：PDF、DOCX、TXT、JSON
- 学生答卷：PDF、DOCX、TXT、JPG、PNG
- DOCX/TXT 文字提取
- 文本型 PDF 初步提取
- 上传文件按任务保存在 `data/uploads/<任务编号>/`
- 任务及解析结果保存在 `data/tasks.json`

扫描 PDF 和图片会被标记为“需要 OCR”，当前版本暂不进行图像文字识别。
