# AcademicHub

面向计算机视觉、机器学习、自然语言处理与机器人顶会的个人/团队论文采集、AI 主题筛选、Google Drive 自动归档与在线阅读管理平台。

**跨平台支持**：完整支持 **Windows**、**Linux** 与 **macOS**（前后端均基于跨平台技术栈，自动处理路径与代理适配）。

---

## 核心功能

- **多顶会论文采集（13 个会议）**：支持仅导入元数据、同步抓取官方摘要，或批量下载终稿 PDF 并上传至 Google Drive。
  - **CV**：`CVPR`、`ICCV`、`WACV`（CVF Open Access）、`ECCV`（ECVA / ECCV Virtual）
  - **ML & Theory**：`ICLR`、`NeurIPS`、`ICML`（PMLR）、`COLT`（PMLR）
  - **NLP**：`ACL`、`EMNLP`、`NAACL`（ACL Anthology）
  - **Robotics**：`ICRA`、`IROS`（OpenAlex）
- **两阶段 AI 主题筛选**：对接任意 OpenAI 兼容接口（DeepSeek、Gemini、OpenAI、Ollama 等），支持标题初筛 → 摘要补全 → 0–10 打分与中文推荐理由，按分数一键批量同步精选论文至 Google Drive。
- **论文库与在线阅读**：关键词/会议/年份/阅读状态多维筛选、星标与标签、一键复制 BibTeX、内置分屏 PDF 阅读器与 Markdown 笔记编辑。
- **Google Drive 云归档**：自动按 `/AcademicHub/Papers/{Venue}/{Year}/` 分目录上传并去重，支持在线流式预览。

---

## 技术栈

- **后端**：Python 3.11+、FastAPI、SQLAlchemy 2、SQLite、httpx、BeautifulSoup4/lxml
- **前端**：Node.js 20/22 LTS、React 19、TypeScript、Vite 6、Tailwind CSS v4、Lucide Icons

---

## 环境要求

| 组件 | 推荐版本 |
| --- | --- |
| Python | **3.11**（推荐 3.11.x，兼容 3.10–3.12） |
| Node.js | **20 LTS** 或 **22 LTS**（自带 npm） |
| Git | 任意较新版本 |

---

## 快速部署与启动

### 1. 克隆仓库

```bash
git clone https://github.com/rochelimityx/academic_hub.git
cd academic_hub
```

---

### 2. Linux / macOS 部署

#### （1）配置后端虚拟环境
推荐使用 Python 3.11（如已安装 Miniconda/Conda，可先创建独立 3.11 环境）：

```bash
# 如系统自带 python3.11，可直接跳过 conda 步骤
conda create -n academic_hub --override-channels -c conda-forge python=3.11 pip -y

# 在 backend/.venv 下创建项目虚拟环境并安装依赖
cd backend
$(conda info --base)/envs/academic_hub/bin/python -m venv .venv
# 若使用系统 python3.11，替换为：python3.11 -m venv .venv

./.venv/bin/pip install --upgrade pip
./.venv/bin/pip install -r requirements.txt
cd ..
```

#### （2）配置前端依赖
```bash
cd frontend
npm ci
cd ..
```

#### （3）启动服务
打开两个终端分别运行：

```bash
# 终端 1：启动后端（默认 http://127.0.0.1:8000）
./start-backend.sh
# 或手动运行：
# cd backend && ./.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 终端 2：启动前端（默认 http://localhost:5173）
./start-frontend.sh
# 或手动运行：
# cd frontend && npm run dev
```

---

### 3. Windows 部署（PowerShell）

#### （1）配置后端虚拟环境
```powershell
cd backend

# 使用 Python 3.11 创建虚拟环境（若使用 Conda base 的 Python 3.11，可用：conda run -n base python -m venv .venv）
python -m venv .venv

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
cd ..
```

#### （2）配置前端依赖
```powershell
cd frontend
npm ci
cd ..
```

#### （3）启动服务
打开两个 PowerShell 窗口分别运行：

```powershell
# 窗口 1：启动后端（默认 http://127.0.0.1:8000）
.\start-backend.ps1
# 或手动运行：
# cd backend; .\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000

# 窗口 2：启动前端（默认 http://localhost:5173）
.\start-frontend.ps1
# 或手动运行：
# cd frontend; npm run dev
```

---

### 4. 访问地址

- **Web 界面**：`http://localhost:5173`（前端 Vite 已将 `/api` 代理至 `http://127.0.0.1:8000`）
- **后端 API 文档（Swagger UI）**：`http://127.0.0.1:8000/docs`

---

## 可选配置

### 1. 环境变量（`.env`）
默认配置已可直接运行（SQLite 数据库自动生成于 `data/academic_hub.db`）。如需自定义路径、并发数或端口，可复制模板：

```bash
cp backend/.env.example backend/.env
```

### 2. Google Drive 同步（一次性配置）
> 不配置 Google Drive 也可直接使用论文采集（仅元数据/摘要）、AI 主题筛选、BibTeX 复制及官方 PDF 在线预览。

1. 前往 [Google Cloud Console](https://console.cloud.google.com/) 创建项目并启用 **Google Drive API**。
2. 在 **OAuth 同意屏幕** 中将你的 Google 邮箱添加为测试用户。
3. 在 **凭据** 中创建 **OAuth 2.0 客户端 ID**（应用类型选 **Web 应用**），添加已授权的重定向 URI：
   `http://127.0.0.1:8000/api/drive/callback`
4. 下载 JSON 凭据并保存为项目根目录下的 `secrets/credentials.json`。
5. 在网页端进入 **云盘与设置** 页面，点击 **连接 Google Drive** 完成授权。

### 3. 大模型 API 配置（AI 主题筛选）
在网页端 **云盘与设置** 页面直接填写兼容 OpenAI 协议的 `Base URL`、`Model` 与 `API Key`（支持 DeepSeek、Gemini、OpenAI、Ollama 等），配置会安全保存在本地 `secrets/llm_config.json`（已被 `.gitignore` 忽略，不会提交到 Git）。

### 4. 网络代理说明
- **Windows**：自动读取环境变量（`HTTP_PROXY` / `HTTPS_PROXY`）与系统代理（WinINet）。
- **Linux / macOS**：自动读取 `HTTP_PROXY` / `HTTPS_PROXY` / `ALL_PROXY`，并已内置兼容 Ubuntu/GNOME 桌面自动生成的 `socks://` 代理格式。

---

## 开发测试与协同规范

### 运行测试与构建
```bash
# 后端单元测试（Linux/macOS）
cd backend && ./.venv/bin/pytest -v

# 后端单元测试（Windows PowerShell）
cd backend; .\.venv\Scripts\pytest.exe -v

# 前端类型检查与生产构建
cd frontend && npm run build
```

### 协同开发约定
- **隐私与密钥**：切勿提交 `secrets/`、`data/`、`*.db` 或 `.env`（均已写入 `.gitignore`），每位协作者在本地维护自己的凭据与数据库。
- **接口契约同步**：修改后端 `backend/app/schemas/` 时，需在同一次提交中同步更新 `frontend/src/types/index.ts`。
- **更多文档**：
  - `AGENTS.md`：工程规范与 AI 协同协议
  - `docs/ARCHITECTURE.md`：系统架构与接口设计
  - `docs/HANDOFF.md`：开发交接日志
