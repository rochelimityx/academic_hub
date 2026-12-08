# AcademicHub

面向顶会论文采集、Google Drive 自动归档与在线阅读的个人学术管理工具（第一阶段优先支持 **CVPR** 终稿批量下载与同步）。

## 快速启动

### 1. 启动后端（FastAPI）
```powershell
cd D:\academic_app\backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. 启动前端（React + Vite + Tailwind）
```powershell
cd D:\academic_app\frontend
npm run dev
```
打开浏览器访问 `http://localhost:5173`。

## 配置 Google Drive 同步（一次性步骤）
1. 前往 [Google Cloud Console](https://console.cloud.google.com/) 创建一个项目并启用 **Google Drive API**。
2. 在 **OAuth 同意屏幕** 中添加你的 Google 邮箱为测试用户。
3. 在 **凭据** 中创建 **OAuth 2.0 客户端 ID**（应用类型选 **Web 应用**），添加已授权的重定向 URI：
   `http://127.0.0.1:8000/api/drive/callback`
4. 下载 JSON 凭据并保存为 `D:\academic_app\secrets\credentials.json`。
5. 在网页端进入 **云盘与设置** 页面，点击 **连接 Google Drive** 完成授权即可。

> 提示：即使暂未配置 Google Drive，你也可以先使用 **“仅导入元数据”** 模式抓取 CVPR 终稿索引、检索论文、复制 BibTeX 并直接在线预览官方 PDF。

## AI 协同开发说明
本项目同时面向 **Gemini (WindowsPCAgent)** 与 **agy** 协同维护，接管前请先阅读：
- `AGENTS.md`（项目规范与命令）
- `docs/ARCHITECTURE.md`（架构与接口设计）
- `docs/HANDOFF.md`（最新会话交接状态与待办）
