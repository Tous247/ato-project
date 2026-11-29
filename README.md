# 学卡 AI（StudyCard AI）

> 课程作业：生成式人工智能应用基础二 · 综合项目
> 一句话介绍：粘贴课堂笔记 → DeepSeek 自动抽取问答卡片 → SM-2 间隔重复排期复习 → 统计复盘。

## 一、项目用途与适用用户

- **用途**：解决"手工做卡片太慢""不知道该复习哪些""复习效果无法量化"三个问题。
- **适用用户**：需要背诵概念、定义、公式、易错点的在校学生（期末复习场景）；自学备考人群。
- **核心价值**：把"整理笔记"交给 AI，把"今天该背什么"交给 SM-2 算法，把"背得怎么样"交给统计看板。

## 二、主要功能

| 模块 | 功能 | 状态 |
|---|---|---|
| 账号 | 注册、登录、令牌鉴权、数据按用户隔离 | ✅ |
| 卡组 | 新建 / 列表（含卡片数、今日待复习数）/ 详情 / 重命名 / 删除（级联删卡片） | ✅ |
| 卡片 | 增删改查、关键词与标签搜索、编辑、来源标记（手动 / AI / CSV） | ✅ |
| 复习 | 今日到期队列、卡片翻转、4 档评价（忘记/模糊/记得/简单）、会话小结、键盘快捷键（空格翻面，1-4 评价） | ✅ |
| AI 生成 | 粘贴材料 → DeepSeek 生成问答卡 → 预览可编辑 → 勾选批量入库；无 Key 或调用失败自动降级为本地规则拆卡 | ✅ |
| 导入导出 | CSV 导出（UTF-8 BOM，Excel 中文不乱码）、CSV 导入（支持中文表头） | ✅ |
| 统计 | 今日复习次数、累计次数、正确率、掌握数、连续打卡、近 7 日柱状图、各卡组掌握度与平均 EF | ✅ |
| 多用户 | 每个账号只能看到自己的卡组/卡片/记录（越权访问返回 404） | ✅ |

**未实现（已列入"后续改进"）**：PDF/图片解析、原生 App、云同步与多端、选择题自测、每日目标提醒、卡组分享。

## 三、运行环境

| 项 | 要求 | 本机实测 |
|---|---|---|
| 操作系统 | Windows / macOS / Linux | Windows |
| Python | 3.11+ | 3.13.15（`D:\Python`） |
| Node.js | 18+（仅构建前端需要） | v26.13.1（`D:\browserDownload\nodeJs`） |
| 数据库 | SQLite（Python 自带，无需安装） | — |
| 浏览器 | Chrome / Edge 最新版 | — |
| 外部服务 | DeepSeek API（可选，不配置也能运行） | `deepseek-chat` |

## 四、安装与启动

### 方式 A：一键启动（推荐，Windows）

```bat
:: 在项目根目录双击或执行
start.bat
```

脚本会自动：复制 `.env.example → .env`（若不存在）、在缺少 `dist` 时构建前端、启动后端。
浏览器打开 <http://127.0.0.1:8000>，接口文档 <http://127.0.0.1:8000/docs>。

### 方式 B：手动启动（后端 + 已构建前端）

```bash
# 1) 安装后端依赖
cd backend
pip install -r requirements.txt

# 2) 配置（可选，不配置则 AI 生成降级为本地规则拆卡）
copy .env.example .env      # Windows
# 编辑 .env，填入 DEEPSEEK_API_KEY

# 3) 启动（首次运行自动建表）
python run.py               # 等价于 uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 方式 C：前端开发模式（热更新）

```bash
cd frontend
npm install
npm run dev        # http://127.0.0.1:5173 ，/api 由 Vite 代理到 8000
```

> 生产构建：`cd frontend && npm run build`，产物在 `frontend/dist/`，由 FastAPI 同源托管。

### 使用流程

1. 打开首页 → **注册**（用户名 2-32 字符，密码 ≥6 位）→ 自动登录；
2. 进入"我的卡组" → **新建卡组**（如"计算机网络-第3章"）→ 点击进入；
3. 手动添加卡片，或展开 **AI 生成卡片**：粘贴笔记 → 生成 → 编辑 → 勾选入库；
4. 点击 **复习本卡组 / 复习** → 翻面 → 按真实感受选择档位 → 结束查看本轮小结；
5. 打开 **统计** 查看复习量与掌握度。

## 五、数据库与初始化

- 使用 SQLite，首次启动自动 `CREATE TABLE`（见 `backend/app/models.py`），**无需手工建表**。
- 默认数据库文件：`backend/studycard.db`；可用环境变量 `STUDYCARD_DB` 指定其他位置。
- 表结构：`users` / `decks` / `cards` / `reviews`，关系与索引见 `models.py`，
  其中 `cards` 保存 SM-2 状态（`ef`、`interval_days`、`repetitions`、`lapses`、`due_date`），`reviews` 保存每次评价的变更前后值。
- 重置数据：停止服务后删除 `backend/studycard.db` 即可。

## 六、DeepSeek 与 TRAE 使用说明

| 工具 | 使用位置 | 说明 |
|---|---|---|
| TRAE | 开发全过程 | 生成脚手架、按文件引用改代码、读报错定位问题、生成测试与 README；对话截图见 `docs/evidence/` |
| Cline（VS Code 扩展） | 开发全过程 | 以 `OpenAI Compatible` 接入 DeepSeek，对话式主力开发；配置截图见 `docs/evidence/` |
| DeepSeek API | 开发期 + 产品运行时 | 开发期使用 `deepseek-flash`（累计 228 次请求 / 57,592,313 tokens）；产品运行时由 `DEEPSEEK_MODEL` 决定（默认 `deepseek-chat`） |

**详细说明**：`docs/工具使用说明.md`（含四条工具要求逐条对应、配置表、调用链、脱敏清单）。

**密钥安全**：Key 只从服务端 `.env` 读取，前端永不接触；`.env` 已被 `.gitignore` 忽略；
`/api/ai/status` 与日志只输出掩码（如 `sk-abc1****wxyz`）；仓库仅提供 `.env.example`。

## 七、测试

```bash
# 单元 + 接口测试（48 个用例，覆盖 SM-2 排期、鉴权、AI 解析降级、CSV、验收项 AC-01~AC-11）
cd backend
python -m pytest -q

# 端到端冒烟（自动启动服务 → 走完整业务流程 → 输出 docs/smoke_result.txt）
cd ..
python docs/smoke_live.py
```

## 八、已知限制

1. 单机部署，账号数据存于本地 SQLite，不支持多端同步；
2. 未做 PDF / 图片 OCR，需先从文档中复制文本再粘贴；
3. AI 生成质量依赖材料质量与 Key，配额不足或无网络时自动降级为规则拆卡（质量较低，界面会提示）；
4. 统计中的"正确率"定义为（记得 + 简单）/ 总复习次数，"已掌握"定义为连续答对 ≥3 次或间隔 ≥21 天；
5. 未实现密码找回、验证码、HTTPS 部署等生产级能力。

## 九、目录结构

```
Ato/
├─ backend/
│  ├─ app/
│  │  ├─ main.py          应用入口、中文校验提示、静态托管
│  │  ├─ config.py        .env 读取（零额外依赖）
│  │  ├─ db.py            SQLite 引擎/会话、自动建表
│  │  ├─ models.py        User / Deck / Card / Review
│  │  ├─ schemas.py       pydantic 入参校验
│  │  ├─ security.py      scrypt 密码哈希 + HMAC 令牌
│  │  ├─ srs.py           SM-2 算法（纯函数）
│  │  ├─ ai_client.py     DeepSeek 调用、JSON 三层兜底、规则降级
│  │  ├─ csv_io.py        CSV 导入导出
│  │  └─ api/             auth / decks / cards / review / ai / stats
│  ├─ tests/              48 个 pytest 用例
│  ├─ requirements.txt
│  ├─ .env.example
│  └─ run.py
├─ frontend/              Vue3 + Vite（登录/卡组/详情/复习/统计）
├─ docs/
│  ├─ 报告正文.md          报告正文（段落为主，表格仅用于必要处）
│  ├─ 学号_姓名_学卡AI智能学习卡片系统.docx  生成的 WPS/Word 报告（22 张截图 + 4 处插图位）
│  ├─ 项目书.md            需求、方案、验收与问题记录
│  ├─ 工具使用说明.md      对应作业「工具使用要求」四条
│  ├─ 测试用例表.md
│  ├─ 证据索引.md
│  ├─ 提交清单.md          按评分标准逐条自检
│  ├─ make_report_docx.py  md → docx 生成脚本
│  ├─ ui_capture.py        Playwright 自动截图
│  ├─ seed_demo.py         演示数据
│  ├─ ai_smoke.py          一次真实 DeepSeek 调用记录
│  ├─ smoke_live.py        端到端冒烟脚本
│  └─ smoke_result.txt     最近一次冒烟结果
├─ start.bat
└─ README.md
```

## 十、版本与仓库

- 当前版本：`v1.0`（Git tag `v1.0`，tag 指向最终提交；具体提交号以仓库页面/`git log` 为准，分支 `master`）
- 已配置远程：`origin` → `git@github.com:Tous247/ato-project.git`
- **Gitee 仓库（作业要求，需手动创建后推送）**：`（待填写）https://gitee.com/你的账号/ato-project`

推送到 Gitee 的步骤（在项目根目录执行）：

```bash
# 1) 先在 gitee.com 新建一个空仓库（不要勾选自动生成 README）
git remote add gitee https://gitee.com/你的账号/ato-project.git
git push gitee master
git push gitee --tags          # 推送 v1.0 标签
```

> 若希望分支名为 `main`：`git branch -M main && git push gitee main`，报告中的提交号与分支名需保持一致。

## 十一、注意事项

1. 首次运行会自动创建 `backend/studycard.db`，请勿把它提交到仓库（已在 `.gitignore` 中）；
2. 演示前建议执行一次 `python docs/smoke_live.py`，确认 14 项冒烟全部 PASS；
3. 截图时请对 `.env`、Key、账号信息打码；
4. 若 8000 端口被占用，可修改 `backend/run.py` 中的端口，并同步修改 `frontend/vite.config.js` 的代理地址；
5. 仓库 `.gitignore` 已排除 `.env`、`*.db`、`node_modules/`、`frontend/dist/`，提交前可用 `git status` 复核；
6. 本机 Git 位于 `D:\browserDownload\git\Git\cmd\git.exe`（未加入全局 PATH 时需用完整路径调用）。

