此目录存放「工具使用要求」相关截图（对应报告第三章 图3-01 ~ 图3-05）。

需要的文件（请把对应截图另存到本目录，文件名保持一致）：

| 文件名 | 内容 | 状态 |
|---|---|---|
| 03-01-Cline对话-课后作业任务.png | Cline 对话：课后作业任务与执行命令 | ✅ 已放入 |
| 03-02-DeepSeek配置.png | Cline 设置页：Provider=OpenAI Compatible、Base URL=api.deepseek.com、Model=deepseek-flash、Key 掩码 | ⏳ 待另存 |
| 03-03-DeepSeek用量.png | DeepSeek 平台用量：API 请求 228 次、Tokens 57,592,313 | ⏳ 待另存 |
| 03-04-Cline对话-需求确认.png | 对话：确认技术栈与项目路径（Vue3+FastAPI+SQLite，D:\browserDownload\Ato） | ⏳ 待另存 |
| 03-05-Cline对话-权限询问.png | 对话：询问项目权限与外部访问 | ⏳ 待另存 |

放好后执行：
    python docs\make_report_docx.py
报告会自动按编号插入这些图，无需手工排版。

脱敏要求：03-02 中 Key 必须保持掩码；03-03 中遮挡账户邮箱等敏感信息。
