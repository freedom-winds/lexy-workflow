# Lexy AI Workflow Platform

本地运行的可视化 AI 工作流编排平台。通过拖拽节点构建 AI Agent 工作流，支持多模型 Provider、MCP 工具调用、Skill 系统和内置视频创作模板。

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | React 18 + TypeScript + Vite + Tailwind CSS + Zustand + ReactFlow |
| 后端 | Python 3.11 + FastAPI + SQLAlchemy + SQLite + Fernet 加密 |
| 工具 | 18 个 MCP 工具（浏览器/文件系统/网络/Shell/图片/TTS/视频） |
| 技能 | 9 个内置 Skill（任务理解/分解/调研/文稿/分镜/图片提示/字幕等） |

## 环境要求

- **Python** 3.11+
- **Node.js** 18+
- **FFmpeg**（可选，用于真实视频合成；无 FFmpeg 时使用占位 MP4）

## 快速开始

### 1. 克隆项目

```bash
git clone <repo-url> lexy_workflow
cd lexy_workflow
```

### 2. 安装后端依赖

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\pip install -r requirements.txt

# Linux/macOS
.venv/bin/pip install -r requirements.txt
```

### 3. 初始化数据库

```bash
# Windows
.venv\Scripts\python -m alembic upgrade head

# Linux/macOS
.venv/bin/python -m alembic upgrade head
```

### 4. 安装前端依赖

```bash
cd ../frontend
npm install
```

### 5. 启动开发服务器

**Windows（推荐）：**

```bash
cd ..
dev.bat
```

这会同时启动：
- 后端：http://127.0.0.1:8000（API 文档：http://127.0.0.1:8000/docs）
- 前端：http://127.0.0.1:5173

**手动启动：**

```bash
# 终端 1 - 后端
cd backend
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# 终端 2 - 前端
cd frontend
npm run dev
```

### 6. 停止服务

```bash
dev.bat stop
```

## 项目结构

```
lexy_workflow/
├── backend/
│   ├── app/
│   │   ├── adapters/          # Provider 适配器（OpenAI/Anthropic）
│   │   ├── api/               # FastAPI 路由
│   │   ├── core/              # 配置、加密、workspace
│   │   ├── db/                # 数据库会话
│   │   ├── executor/          # 工作流执行引擎（DAG/节点/Agent）
│   │   ├── mcp/               # MCP 工具框架 + 18 个工具实现
│   │   ├── models/            # SQLAlchemy ORM 模型
│   │   ├── schemas/           # Pydantic 请求/响应模型
│   │   ├── services/          # 业务逻辑层
│   │   ├── skills/            # Skill 注册表 + 9 个内置 Skill
│   │   └── templates/         # 工作流模板（视频创作）
│   ├── alembic/               # 数据库迁移
│   ├── requirements.txt
│   └── config.yaml
├── frontend/
│   └── src/
│       ├── api/               # API 客户端 + 类型定义
│       ├── components/        # React 组件
│       ├── pages/             # 页面（Home/Canvas/Runs/Tools/Skills）
│       └── store/             # Zustand 状态管理
├── workspace/                 # 工具输出目录（沙箱）
├── data/                      # SQLite 数据库文件
├── dev.bat                    # Windows 一键启动脚本
└── dev.sh                     # Linux/macOS 一键启动脚本
```

## 使用示例

### 示例 1：配置 Provider

1. 打开 http://127.0.0.1:5173
2. 进入「设置」页面
3. 点击「添加 Provider」
4. 选择类型：`OpenAI Compatible`
5. 填写：
   - 名称：`My OpenAI`
   - Base URL：`https://api.openai.com/v1`（或兼容 API 地址）
   - API Key：`sk-xxxxx`
6. 点击「测试连接」确认成功
7. 点击「拉取模型」获取可用模型列表

### 示例 2：创建并运行简单工作流

1. 在首页点击「新建工作流」
2. 从左侧节点库拖入：
   - **输入节点** → 配置字段 `topic`（字符串）
   - **AI Agent 节点** → 选择模型，写 Prompt：`请根据主题写一段 100 字的介绍：{input.topic}`
   - **输出节点** → 映射 Agent 输出
3. 连线：输入 → Agent → 输出
4. 点击「保存」
5. 点击「运行」，输入 topic = "人工智能的未来"
6. 查看运行结果和日志

### 示例 3：使用视频创作模板

```bash
# 通过 API 从模板创建工作流
curl -X POST http://127.0.0.1:8000/api/workflows/from-template \
  -H "Content-Type: application/json" \
  -d '{"template_id": "ai_video_creation", "name": "我的视频项目"}'
```

或在前端：
1. 首页点击「从模板创建」
2. 选择「AI 视频创作」模板
3. 自动生成 15 节点工作流（调研→文稿→分镜→图片→配音→字幕→合成）

### 示例 4：运行视频管线端到端测试

```bash
cd backend
.venv\Scripts\python test_video_pipeline_e2e.py
```

输出：
```
[Step 1] Generating placeholder images...
[Step 2] Generating TTS audio...
[Step 3] Generating subtitles...
[Step 4] Concatenating images into video...
[Step 5] Adding subtitles to video...
[Step 6] Exporting final video with audio...

[PASS] SUCCESS: Pipeline produced a valid MP4 file!
```

### 示例 5：导入/导出工作流

```bash
# 导出
curl http://127.0.0.1:8000/api/workflows/{workflow_id}/export > my_workflow.json

# 导入
curl -X POST http://127.0.0.1:8000/api/workflows/import \
  -H "Content-Type: application/json" \
  -d @my_workflow.json
```

导出时自动清除 API Key 和本地路径信息，可安全分享。

## API 文档

启动后端后访问：http://127.0.0.1:8000/docs

主要端点：

| 端点 | 说明 |
|---|---|
| `GET /api/health` | 健康检查 |
| `GET/POST /api/providers` | Provider CRUD |
| `GET/POST /api/workflows` | 工作流 CRUD |
| `POST /api/workflows/{id}/run` | 运行工作流 |
| `POST /api/workflows/{id}/debug-node` | 单节点调试 |
| `GET/POST /api/workflows/from-template` | 从模板创建 |
| `GET /api/workflows/{id}/export` | 导出工作流 |
| `POST /api/workflows/import` | 导入工作流 |
| `GET /api/mcp/tools` | MCP 工具列表 |
| `GET /api/skills` | Skill 列表 |
| `GET /api/runs` | 运行记录列表 |

## MCP 工具清单

| 类别 | 工具 ID | 说明 | 高风险 |
|---|---|---|---|
| browser | `browser.search` | 搜索引擎搜索 | - |
| browser | `browser.open` | 打开网页 | - |
| browser | `browser.get_text` | 获取页面文本 | - |
| browser | `browser.screenshot` | 网页截图 | - |
| filesystem | `filesystem.read_file` | 读取文件 | - |
| filesystem | `filesystem.write_file` | 写入文件 | Yes |
| filesystem | `filesystem.edit_file` | 编辑文件 | Yes |
| filesystem | `filesystem.list_dir` | 列出目录 | - |
| filesystem | `filesystem.create_dir` | 创建目录 | - |
| http | `http.get` | HTTP GET 请求 | - |
| http | `http.post` | HTTP POST 请求 | Yes |
| shell | `shell.exec` | 执行 Shell 命令 | Yes |
| code | `code.run_python` | 运行 Python 代码 | - |
| image | `image.generate` | 生成图片 | - |
| tts | `tts.generate` | 文字转语音 | - |
| video | `video.ffmpeg_concat` | 视频拼接 | - |
| video | `video.ffmpeg_add_subtitles` | 添加字幕 | - |
| video | `video.ffmpeg_export` | 视频导出 | Yes |

标记为「高风险」的工具在执行前需要人工确认。

## 安全特性

- **API Key 加密**：使用 Fernet (AES-128-CBC + HMAC-SHA256) 加密存储
- **前端脱敏**：API 响应只返回 `api_key_hint`（如 `sk-****abcd`）
- **文件系统沙箱**：所有文件操作限制在 `workspace/` 目录内
- **Shell 沙箱**：命令执行限制工作目录 + 超时保护
- **导出清洗**：导出 JSON 自动移除 API Key 和本地用户路径
- **日志安全**：日志中不记录明文密钥

## 开发

```bash
# 运行后端测试
cd backend
.venv\Scripts\python -m pytest

# 前端类型检查
cd frontend
npx tsc --noEmit

# 前端构建
npm run build
```

## License

MIT
