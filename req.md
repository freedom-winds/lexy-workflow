# 本地 AI 工作流编排平台需求文档

## 0. 文档用途

本文档用于指导你完成本地 AI 工作流编排平台的开发。实现时必须以本文档为准，优先完成 MVP 范围，避免实现未定义功能。

---

## 1. 项目目标

开发一套本地运行的 AI 工作流编排平台。用户可以通过可视化画布拖拽组件，组合出复杂 AI 自动化流程。每个组件都可以配置模型、Prompt、输入输出格式、允许调用的 MCP 工具、允许使用的内置 Skill 和运行策略。

平台必须支持用户创建如下视频创作工作流：

```text
输入视频需求
→ 理解任务
→ 拆分创作步骤
→ 查找资料
→ 整理资料
→ 撰写视频文稿
→ 生成分镜
→ 生成图像 Prompt
→ 批量生成图像
→ 生成配音
→ 生成字幕
→ 剪辑视频
→ 导出成片
```

该工作流中的每一个步骤都应是可配置的 AI 组件，而不是写死逻辑。

---

## 2. 核心原则

1. 平台必须本地部署。
2. 平台必须提供 Web 可视化界面。
3. 工作流必须通过拖拽节点和连线完成。
4. 每个 AI 节点必须支持自定义 Prompt。
5. 每个 AI 节点必须支持单独选择模型。
6. 每个 AI 节点必须支持单独配置可调用 MCP 工具。
7. 每个 AI 节点必须支持单独启用内置 Skill。
8. 每个 AI 节点必须支持结构化输入和结构化输出。
9. 每次运行必须记录完整日志。
10. 所有 API Key 必须加密存储。
11. 高风险工具必须支持权限控制。
12. MVP 必须能跑通一个完整的视频创作工作流。

---

## 3. 非目标

MVP 阶段不实现以下内容：

1. 多用户协作编辑。
2. 云端同步。
3. 插件市场。
4. 手机端 App。
5. 企业级权限系统。
6. 远程分布式 Worker。
7. 商业计费系统。
8. 复杂团队空间。
9. 在线模板商店。
10. 第三方 OAuth 登录。

---

## 4. 技术建议

Agent 可根据项目情况调整，但必须满足本地部署和可维护性要求。

推荐技术栈：

```text
前端：React + TypeScript + Vite + React Flow + Zustand + Tailwind CSS
后端：Python 3.11 + FastAPI + SQLAlchemy + Pydantic
数据库：SQLite，后续可切换 PostgreSQL
队列：本地 asyncio 队列，后续可切换 Redis
浏览器自动化：Playwright
视频处理：FFmpeg
配置文件：YAML 或 JSON
本地启动：Docker Compose + 本地开发脚本
```

MVP 可以使用 SQLite 和本地文件系统，避免过早引入复杂基础设施。

---

## 5. 核心概念

### 5.1 Workflow

Workflow 是用户创建的一条完整流程。它由多个节点和节点之间的连线组成。

### 5.2 Node

Node 是工作流中的组件。节点可以是 AI Agent 节点、MCP 工具节点、Skill 节点、条件节点、循环节点、人工确认节点或输出节点。

### 5.3 AI Agent Node

AI Agent Node 是核心节点。它通过 Prompt 调用模型，并可根据权限调用 MCP 工具和 Skill。

### 5.4 Skill

Skill 是平台内置的能力包。它包含默认 Prompt、输入 Schema、输出 Schema、推荐模型能力、推荐 MCP 权限和执行说明。

Skill 不等同于 MCP。Skill 是方法论和模板，MCP 是外部工具调用能力。

### 5.5 MCP Tool

MCP Tool 是模型或节点可调用的外部工具。MVP 中由平台提供内置工具封装，不要求完全依赖外部 MCP Server，但接口设计必须兼容 MCP 思路。

### 5.6 Provider

Provider 是模型 API 来源。平台必须支持 OpenAI Compatible 和 Anthropic Compatible 两种 Provider。

### 5.7 Run

Run 是一次工作流运行记录。Run 必须保存每个节点的输入、输出、Prompt、模型请求、模型响应、工具调用和错误信息。

---

## 6. 页面需求

## 6.1 首页

首页必须显示：

1. 工作流列表。
2. 新建工作流按钮。
3. 最近 10 次运行记录。
4. Provider 配置入口。
5. MCP 工具管理入口。
6. Skill 管理入口。
7. 系统设置入口。

每个工作流卡片显示：

```text
工作流名称
工作流描述
创建时间
更新时间
最近运行状态
编辑按钮
运行按钮
删除按钮
```

---

## 6.2 工作流编辑页

页面布局：

```text
左侧：节点库
中间：画布
右侧：节点配置面板
底部：运行日志面板
顶部：保存、运行、调试、导入、导出按钮
```

### 6.2.1 画布能力

必须支持：

1. 拖拽添加节点。
2. 节点之间连线。
3. 删除节点。
4. 删除连线。
5. 复制节点。
6. 移动节点。
7. 缩放画布。
8. 拖动画布。
9. 保存节点位置。
10. 自动布局。
11. 从 JSON 导入工作流。
12. 导出工作流为 JSON。

### 6.2.2 节点库

左侧节点库必须包含以下节点：

```text
输入节点
AI Agent 节点
Skill 节点
MCP 工具节点
条件节点
循环节点
数据转换节点
人工确认节点
文件输出节点
最终输出节点
```

### 6.2.3 节点配置面板

点击节点后，右侧显示该节点配置。AI Agent 节点必须显示以下配置项：

```text
节点名称
节点描述
启用状态
输入字段配置
输出 Schema 配置
System Prompt
User Prompt 模板
负面约束 Prompt
模型 Provider
模型名称
temperature
top_p
max_tokens
stream
reasoning_enabled
reasoning_effort
thinking_budget_tokens
允许调用的 MCP 工具
启用的 Skill
最大工具调用次数
节点超时时间
失败重试次数
失败处理策略
单节点测试按钮
最近一次运行输入
最近一次运行输出
最近一次运行错误
```
应自动探测API Provider是否支持上述配置项。若不支持，应有标识。

---

## 6.3 Provider 设置页

Provider 设置页必须支持：

1. 新增 Provider。
2. 编辑 Provider。
3. 删除 Provider。
4. 测试 Provider 连接。
5. 自动获取模型列表。
6. 手动添加模型。
7. 设置默认模型。
8. 设置模型能力标签。

Provider 表单字段：

```text
name: Provider 显示名称
type: openai_compatible | anthropic_compatible
base_url: API 基础地址
api_key: API Key
default_model: 默认模型
model_list_endpoint: 模型列表接口路径
enabled: 是否启用
timeout_seconds: 请求超时时间
max_retries: 最大重试次数
```

OpenAI Compatible 默认模型列表接口：

```text
GET {base_url}/models
Authorization: Bearer {api_key}
```

Anthropic Compatible 如果模型列表接口不可用，必须允许用户手动添加模型。

---

## 6.4 MCP 工具管理页

MCP 工具管理页必须显示内置工具列表。

每个工具显示：

```text
工具 ID
工具名称
工具描述
启用状态
输入 Schema
输出 Schema
是否高风险
是否需要确认
测试调用按钮
最近调用记录
```

MVP 必须内置以下 MCP 工具：

```text
browser.open
browser.search
browser.get_text
browser.screenshot
filesystem.read_file
filesystem.write_file
filesystem.edit_file
filesystem.list_dir
filesystem.create_dir
http.get
http.post
shell.exec
image.generate
tts.generate
video.ffmpeg_concat
video.ffmpeg_add_subtitles
video.ffmpeg_export
code.run_python
```

高风险工具：

```text
shell.exec
filesystem.write_file
video.ffmpeg_export
http.post
```

高风险工具默认需要人工确认。

---

## 6.5 Skill 管理页

Skill 管理页必须显示内置 Skill 列表。

每个 Skill 显示：

```text
Skill ID
Skill 名称
Skill 描述
输入 Schema
输出 Schema
默认 System Prompt
默认 User Prompt
推荐 MCP 工具
推荐模型能力
测试按钮
```

MVP 中 Skill 可以只读，不要求用户新建 Skill。后续可以增加自定义 Skill。

---

## 6.6 运行记录页

运行记录页必须显示：

```text
Run ID
工作流名称
工作流版本
运行状态
开始时间
结束时间
耗时
成功节点数
失败节点数
总 token 输入
总 token 输出
总工具调用次数
错误摘要
查看详情按钮
```

运行详情页必须显示每个节点的完整运行信息。

---

## 7. 数据模型

## 7.1 Provider 数据结构

```json
{
  "id": "provider_001",
  "name": "My OpenAI Compatible API",
  "type": "openai_compatible",
  "base_url": "https://api.example.com/v1",
  "api_key_encrypted": "encrypted_value",
  "model_list_endpoint": "/models",
  "default_model": "gpt-example",
  "enabled": true,
  "timeout_seconds": 120,
  "max_retries": 2,
  "created_at": "2026-01-01T00:00:00Z",
  "updated_at": "2026-01-01T00:00:00Z"
}
```

---

## 7.2 Model 数据结构

```json
{
  "id": "model_001",
  "provider_id": "provider_001",
  "name": "gpt-example",
  "display_name": "GPT Example",
  "capabilities": {
    "text": true,
    "vision": false,
    "tool_calling": true,
    "json_mode": true,
    "reasoning": true,
    "streaming": true,
    "image_generation": false,
    "audio_generation": false,
    "video_generation": false
  },
  "default_parameters": {
    "temperature": 0.7,
    "top_p": 1,
    "max_tokens": 4096,
    "reasoning_enabled": false,
    "reasoning_effort": "medium",
    "thinking_budget_tokens": 0
  }
}
```

---

## 7.3 Workflow 数据结构

```json
{
  "id": "workflow_001",
  "name": "AI 视频创作工作流",
  "description": "从主题生成文稿、分镜、图像、配音、字幕和视频。",
  "version": 1,
  "nodes": [],
  "edges": [],
  "created_at": "2026-01-01T00:00:00Z",
  "updated_at": "2026-01-01T00:00:00Z"
}
```

---

## 7.4 Node 数据结构

```json
{
  "id": "node_script_writer",
  "type": "agent",
  "name": "撰写视频文稿",
  "description": "根据任务要求和资料生成旁白文稿。",
  "position": {
    "x": 320,
    "y": 180
  },
  "enabled": true,
  "input_mapping": {
    "task": "{{node_task_understanding.output}}",
    "research": "{{node_research.output}}"
  },
  "prompt": {
    "system": "你是专业视频文案创作者。",
    "user_template": "请根据任务信息和资料生成视频旁白文稿。任务：{{task}}。资料：{{research}}。",
    "negative": "不要写成论文，不要输出空泛口号，不要编造未提供的事实。"
  },
  "model_config": {
    "provider_id": "provider_001",
    "model": "gpt-example",
    "temperature": 0.6,
    "top_p": 1,
    "max_tokens": 4096,
    "stream": true,
    "reasoning_enabled": true,
    "reasoning_effort": "medium",
    "thinking_budget_tokens": 4096
  },
  "skills": [
    "video_script_writing"
  ],
  "mcp_permissions": {
    "allow": [],
    "require_confirmation": [],
    "max_tool_calls": 0
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "sections": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "title": { "type": "string" },
            "voiceover": { "type": "string" },
            "duration_seconds": { "type": "number" }
          },
          "required": ["title", "voiceover", "duration_seconds"]
        }
      }
    },
    "required": ["sections"]
  },
  "execution": {
    "timeout_seconds": 300,
    "retry_count": 1,
    "on_error": "stop_workflow"
  }
}
```

---

## 7.5 Edge 数据结构

```json
{
  "id": "edge_001",
  "source": "node_research",
  "target": "node_script_writer"
}
```

---

## 7.6 Run 数据结构

```json
{
  "id": "run_001",
  "workflow_id": "workflow_001",
  "workflow_version": 1,
  "status": "success",
  "started_at": "2026-01-01T00:00:00Z",
  "ended_at": "2026-01-01T00:05:00Z",
  "node_runs": [],
  "total_input_tokens": 12000,
  "total_output_tokens": 6000,
  "total_tool_calls": 8,
  "error": null
}
```

---

## 7.7 NodeRun 数据结构

```json
{
  "id": "node_run_001",
  "run_id": "run_001",
  "node_id": "node_script_writer",
  "status": "success",
  "input": {},
  "rendered_prompt": {
    "system": "最终渲染后的 System Prompt",
    "user": "最终渲染后的 User Prompt"
  },
  "model_request": {},
  "model_response": {},
  "tool_calls": [],
  "output": {},
  "started_at": "2026-01-01T00:01:00Z",
  "ended_at": "2026-01-01T00:02:00Z",
  "error": null
}
```

---

## 8. API 设计

## 8.1 Provider API

```text
GET    /api/providers
POST   /api/providers
GET    /api/providers/{provider_id}
PUT    /api/providers/{provider_id}
DELETE /api/providers/{provider_id}
POST   /api/providers/{provider_id}/test
POST   /api/providers/{provider_id}/fetch-models
```

---

## 8.2 Model API

```text
GET    /api/models
POST   /api/models
GET    /api/models/{model_id}
PUT    /api/models/{model_id}
DELETE /api/models/{model_id}
```

---

## 8.3 Workflow API

```text
GET    /api/workflows
POST   /api/workflows
GET    /api/workflows/{workflow_id}
PUT    /api/workflows/{workflow_id}
DELETE /api/workflows/{workflow_id}
POST   /api/workflows/{workflow_id}/run
POST   /api/workflows/{workflow_id}/debug-node
POST   /api/workflows/import
GET    /api/workflows/{workflow_id}/export
```

---

## 8.4 Run API

```text
GET    /api/runs
GET    /api/runs/{run_id}
POST   /api/runs/{run_id}/cancel
POST   /api/runs/{run_id}/retry-failed-node
GET    /api/runs/{run_id}/logs
```

---

## 8.5 MCP API

```text
GET    /api/mcp/tools
GET    /api/mcp/tools/{tool_id}
POST   /api/mcp/tools/{tool_id}/test
GET    /api/mcp/calls
```

---

## 8.6 Skill API

```text
GET    /api/skills
GET    /api/skills/{skill_id}
POST   /api/skills/{skill_id}/test
```

---

## 9. Provider 适配要求

## 9.1 OpenAI Compatible

必须支持 Chat Completions 风格调用：

```text
POST {base_url}/chat/completions
Authorization: Bearer {api_key}
Content-Type: application/json
```

请求体至少支持：

```json
{
  "model": "model-name",
  "messages": [],
  "temperature": 0.7,
  "top_p": 1,
  "max_tokens": 4096,
  "stream": false,
  "tools": [],
  "tool_choice": "auto"
}
```

如果用户开启 reasoning_enabled，Adapter 应根据模型配置尝试传入以下字段之一：

```json
{
  "reasoning_effort": "medium"
}
```

或：

```json
{
  "thinking": {
    "type": "enabled",
    "budget_tokens": 4096
  }
}
```

具体传哪个字段由模型配置中的 provider_parameter_mapping 决定。不要硬编码所有 Provider 使用同一个思考参数。

---

## 9.2 Anthropic Compatible

必须支持 Messages API 风格调用：

```text
POST {base_url}/messages
x-api-key: {api_key}
anthropic-version: 2023-06-01
Content-Type: application/json
```

请求体至少支持：

```json
{
  "model": "model-name",
  "max_tokens": 4096,
  "temperature": 0.7,
  "system": "system prompt",
  "messages": [],
  "tools": []
}
```

如果启用 thinking_budget_tokens，Adapter 应支持传入：

```json
{
  "thinking": {
    "type": "enabled",
    "budget_tokens": 4096
  }
}
```

如果 Provider 不支持该字段，必须在节点运行日志中记录 Provider 返回的错误。

---

## 9.3 模型列表获取

OpenAI Compatible：

```text
GET {base_url}/models
```

Anthropic Compatible：

1. 优先尝试用户配置的 model_list_endpoint。
2. 如果未配置或请求失败，显示错误。
3. 允许用户手动添加模型。
4. 不得因为无法自动获取模型列表而阻止用户保存 Provider。

---

## 10. Prompt 模板系统

## 10.1 变量语法

Prompt 模板必须支持如下变量语法：

```text
{{input.user_request}}
{{node_task_understanding.output.topic}}
{{node_research.output.summary}}
{{workflow.variables.style}}
```

## 10.2 渲染规则

1. 运行节点前必须先渲染 Prompt。
2. 渲染失败必须停止当前节点。
3. 渲染后的 Prompt 必须写入 NodeRun。
4. 未找到变量时必须给出明确错误路径。
5. Prompt 预览功能必须显示渲染结果。

---

## 11. Skill 系统

## 11.1 Skill 数据结构

```json
{
  "id": "video_script_writing",
  "name": "视频文稿撰写",
  "description": "根据任务要求、资料和时长生成视频旁白文稿。",
  "default_system_prompt": "你是专业视频文案创作者。",
  "default_user_prompt": "请根据输入信息生成结构化视频旁白文稿。",
  "input_schema": {},
  "output_schema": {},
  "recommended_mcp_tools": [],
  "recommended_model_capabilities": ["text", "json_mode"],
  "execution_notes": "输出必须包含分段标题、旁白文本、预计时长。"
}
```

---

## 11.2 MVP 必须内置的 Skill

### 11.2.1 task_understanding

名称：任务理解

用途：从用户输入中提取任务目标、主题、风格、受众、时长和硬性要求。

输入 Schema：

```json
{
  "type": "object",
  "properties": {
    "user_request": { "type": "string" }
  },
  "required": ["user_request"]
}
```

输出 Schema：

```json
{
  "type": "object",
  "properties": {
    "task_type": { "type": "string" },
    "topic": { "type": "string" },
    "audience": { "type": "string" },
    "style": { "type": "string" },
    "duration_seconds": { "type": "number" },
    "hard_requirements": {
      "type": "array",
      "items": { "type": "string" }
    }
  },
  "required": ["task_type", "topic", "audience", "style", "duration_seconds", "hard_requirements"]
}
```

推荐 MCP 工具：无。

---

### 11.2.2 task_decomposition

名称：任务拆分

用途：将复杂任务拆分成有序步骤。

输出 Schema：

```json
{
  "type": "object",
  "properties": {
    "steps": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "step_id": { "type": "string" },
          "name": { "type": "string" },
          "goal": { "type": "string" },
          "expected_output": { "type": "string" }
        },
        "required": ["step_id", "name", "goal", "expected_output"]
      }
    }
  },
  "required": ["steps"]
}
```

推荐 MCP 工具：无。

---

### 11.2.3 web_research

名称：资料查找

用途：生成搜索关键词，调用搜索和浏览器工具，提取资料来源和要点。

推荐 MCP 工具：

```text
browser.search
browser.open
browser.get_text
browser.screenshot
http.get
```

输出 Schema：

```json
{
  "type": "object",
  "properties": {
    "queries": {
      "type": "array",
      "items": { "type": "string" }
    },
    "sources": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "title": { "type": "string" },
          "url": { "type": "string" },
          "publisher": { "type": "string" },
          "summary": { "type": "string" },
          "relevance_score": { "type": "number" }
        },
        "required": ["title", "url", "summary", "relevance_score"]
      }
    },
    "key_points": {
      "type": "array",
      "items": { "type": "string" }
    }
  },
  "required": ["queries", "sources", "key_points"]
}
```

---

### 11.2.4 research_summarization

名称：资料整理

用途：将资料来源整理为视频创作可用的事实摘要。

输出 Schema：

```json
{
  "type": "object",
  "properties": {
    "summary": { "type": "string" },
    "facts": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "claim": { "type": "string" },
          "source_url": { "type": "string" }
        },
        "required": ["claim", "source_url"]
      }
    },
    "usable_angles": {
      "type": "array",
      "items": { "type": "string" }
    }
  },
  "required": ["summary", "facts", "usable_angles"]
}
```

---

### 11.2.5 video_script_writing

名称：视频文稿撰写

用途：生成适合配音的视频旁白文稿。

输出 Schema：

```json
{
  "type": "object",
  "properties": {
    "sections": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "section_id": { "type": "string" },
          "title": { "type": "string" },
          "voiceover": { "type": "string" },
          "duration_seconds": { "type": "number" }
        },
        "required": ["section_id", "title", "voiceover", "duration_seconds"]
      }
    }
  },
  "required": ["sections"]
}
```

---

### 11.2.6 storyboard_design

名称：分镜设计

用途：将视频文稿拆分为镜头。

输出 Schema：

```json
{
  "type": "object",
  "properties": {
    "shots": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "shot_id": { "type": "string" },
          "section_id": { "type": "string" },
          "duration_seconds": { "type": "number" },
          "visual_description": { "type": "string" },
          "camera_motion": { "type": "string" },
          "composition": { "type": "string" },
          "style_notes": { "type": "string" }
        },
        "required": ["shot_id", "section_id", "duration_seconds", "visual_description", "camera_motion", "composition", "style_notes"]
      }
    }
  },
  "required": ["shots"]
}
```

---

### 11.2.7 image_prompt_writing

名称：图像 Prompt 编写

用途：将分镜描述转化为图像生成 Prompt。

输出 Schema：

```json
{
  "type": "object",
  "properties": {
    "image_prompts": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "shot_id": { "type": "string" },
          "prompt": { "type": "string" },
          "negative_prompt": { "type": "string" },
          "aspect_ratio": { "type": "string" }
        },
        "required": ["shot_id", "prompt", "negative_prompt", "aspect_ratio"]
      }
    }
  },
  "required": ["image_prompts"]
}
```

---

### 11.2.8 subtitle_generation

名称：字幕生成

用途：根据旁白和音频时长生成字幕条目。

输出 Schema：

```json
{
  "type": "object",
  "properties": {
    "subtitles": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "start": { "type": "number" },
          "end": { "type": "number" },
          "text": { "type": "string" }
        },
        "required": ["start", "end", "text"]
      }
    }
  },
  "required": ["subtitles"]
}
```

---

### 11.2.9 video_editing_plan

名称：视频剪辑规划

用途：根据图片、音频和字幕生成剪辑计划。

推荐 MCP 工具：

```text
filesystem.read_file
filesystem.write_file
video.ffmpeg_concat
video.ffmpeg_add_subtitles
video.ffmpeg_export
```

输出 Schema：

```json
{
  "type": "object",
  "properties": {
    "timeline": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "shot_id": { "type": "string" },
          "image_path": { "type": "string" },
          "audio_path": { "type": "string" },
          "start": { "type": "number" },
          "end": { "type": "number" },
          "transition": { "type": "string" }
        },
        "required": ["shot_id", "image_path", "audio_path", "start", "end", "transition"]
      }
    },
    "output_video_path": { "type": "string" }
  },
  "required": ["timeline", "output_video_path"]
}
```

---

## 12. MCP 工具行为要求

## 12.1 browser.search

输入：

```json
{
  "query": "string",
  "max_results": 5
}
```

输出：

```json
{
  "results": [
    {
      "title": "string",
      "url": "string",
      "snippet": "string"
    }
  ]
}
```

MVP 可使用可配置搜索 API，也可先实现为手动占位工具，但 UI 和调用链必须存在。

---

## 12.2 browser.open

输入：

```json
{
  "url": "string"
}
```

输出：

```json
{
  "page_id": "string",
  "title": "string",
  "url": "string"
}
```

---

## 12.3 browser.get_text

输入：

```json
{
  "page_id": "string"
}
```

输出：

```json
{
  "text": "string"
}
```

---

## 12.4 browser.screenshot

输入：

```json
{
  "page_id": "string",
  "path": "string"
}
```

输出：

```json
{
  "file_path": "string"
}
```

---

## 12.5 filesystem.read_file

输入：

```json
{
  "path": "string"
}
```

输出：

```json
{
  "content": "string",
  "mime_type": "string"
}
```

必须限制在用户配置的工作目录内。

---

## 12.6 filesystem.write_file

输入：

```json
{
  "path": "string",
  "content": "string"
}
```

输出：

```json
{
  "file_path": "string",
  "bytes_written": 123
}
```

默认需要人工确认。

---

## 12.7 shell.exec

输入：

```json
{
  "command": "string",
  "cwd": "string",
  "timeout_seconds": 60
}
```

输出：

```json
{
  "stdout": "string",
  "stderr": "string",
  "exit_code": 0
}
```

默认需要人工确认。必须限制 cwd 在工作目录内。

---

## 12.8 image.generate

输入：

```json
{
  "prompt": "string",
  "negative_prompt": "string",
  "aspect_ratio": "16:9",
  "output_path": "string"
}
```

输出：

```json
{
  "image_path": "string"
}
```

MVP 可先实现为调用外部图像 API 的适配接口，也可提供 Mock 模式生成占位图片。必须保留真实接口配置能力。

---

## 12.9 tts.generate

输入：

```json
{
  "text": "string",
  "voice": "string",
  "speed": 1.0,
  "output_path": "string"
}
```

输出：

```json
{
  "audio_path": "string",
  "duration_seconds": 12.3
}
```

MVP 可提供 Mock 模式生成静音音频。必须保留真实 TTS Provider 配置能力。

---

## 12.10 video.ffmpeg_export

输入：

```json
{
  "timeline": [],
  "subtitles": [],
  "output_path": "string",
  "resolution": "1920x1080",
  "fps": 30
}
```

输出：

```json
{
  "video_path": "string",
  "duration_seconds": 120.0
}
```

必须使用 FFmpeg。执行前需要人工确认，除非用户在工作流权限中关闭确认。

---

## 13. 工作流执行引擎

## 13.1 执行顺序

1. 根据 edges 构建 DAG。
2. 检查是否存在环。
3. 检查所有节点引用变量是否存在。
4. 从无上游节点开始执行。
5. 节点执行完成后，将输出写入上下文。
6. 下游节点读取上下文。
7. 任一节点失败时，根据 on_error 决定停止或继续。

## 13.2 节点状态

节点运行状态必须包含：

```text
pending
running
waiting_for_confirmation
success
failed
skipped
cancelled
```

## 13.3 错误处理

每个节点支持：

```text
stop_workflow: 失败后停止整个工作流
continue: 失败后继续执行下游节点
skip_downstream: 跳过所有下游节点
retry: 按 retry_count 重试
```

## 13.4 人工确认

当节点或工具需要人工确认时，运行状态进入 waiting_for_confirmation。

用户必须可以：

```text
批准继续
拒绝并停止
编辑输入后继续
编辑输出后继续
```

---

## 14. AI Agent 节点执行流程

AI Agent 节点执行时必须按以下顺序：

1. 读取 input_mapping。
2. 从上下文解析变量。
3. 渲染 Prompt。
4. 加载启用的 Skill。
5. 将 Skill 默认 Prompt 与用户 Prompt 合并。
6. 根据 MCP 权限生成 tools 列表。
7. 调用模型。
8. 如果模型请求工具调用，执行权限检查。
9. 如果工具为高风险工具，进入人工确认。
10. 执行工具调用。
11. 将工具结果返回模型。
12. 重复工具调用循环，直到模型输出最终结果或达到 max_tool_calls。
13. 校验输出 Schema。
14. 写入 NodeRun。
15. 将结果写入工作流上下文。

---

## 15. 视频创作模板

MVP 必须内置一个名为 `AI 视频创作` 的模板。

## 15.1 模板输入

```json
{
  "user_request": "string",
  "output_dir": "string",
  "default_style": "string",
  "resolution": "1920x1080",
  "fps": 30
}
```

## 15.2 模板节点

必须包含以下节点，节点顺序固定：

```text
node_input
node_task_understanding
node_task_decomposition
node_research
node_research_summary
node_script_writer
node_human_review_script
node_storyboard
node_image_prompt
node_generate_images_loop
node_tts
node_subtitles
node_video_plan
node_video_export
node_final_output
```

## 15.3 节点配置要求

### node_task_understanding

类型：agent

Skill：

```text
task_understanding
```

MCP 权限：无。

输出：任务类型、主题、受众、风格、时长、硬性要求。

---

### node_task_decomposition

类型：agent

Skill：

```text
task_decomposition
```

MCP 权限：无。

输出：步骤列表。

---

### node_research

类型：agent

Skill：

```text
web_research
```

MCP 权限：

```text
browser.search
browser.open
browser.get_text
browser.screenshot
http.get
```

最大工具调用次数：12。

输出：搜索词、资料来源、资料要点。

---

### node_research_summary

类型：agent

Skill：

```text
research_summarization
```

MCP 权限：无。

输出：事实摘要、可用角度、来源映射。

---

### node_script_writer

类型：agent

Skill：

```text
video_script_writing
```

MCP 权限：无。

输出：分段旁白。

---

### node_human_review_script

类型：human_review

功能：显示文稿，允许用户批准、编辑或驳回。

---

### node_storyboard

类型：agent

Skill：

```text
storyboard_design
```

MCP 权限：无。

输出：镜头表。

---

### node_image_prompt

类型：agent

Skill：

```text
image_prompt_writing
```

MCP 权限：无。

输出：图像 Prompt 列表。

---

### node_generate_images_loop

类型：loop

循环对象：

```text
{{node_image_prompt.output.image_prompts}}
```

每次循环调用工具：

```text
image.generate
filesystem.write_file
```

输出：图片路径列表。

---

### node_tts

类型：loop

循环对象：

```text
{{node_script_writer.output.sections}}
```

每次循环调用工具：

```text
tts.generate
filesystem.write_file
```

输出：音频路径列表。

---

### node_subtitles

类型：agent

Skill：

```text
subtitle_generation
```

MCP 权限：

```text
filesystem.write_file
```

输出：字幕条目和字幕文件路径。

---

### node_video_plan

类型：agent

Skill：

```text
video_editing_plan
```

MCP 权限：

```text
filesystem.read_file
filesystem.write_file
```

输出：时间线和导出路径。

---

### node_video_export

类型：tool

调用工具：

```text
video.ffmpeg_export
```

输出：最终视频路径。

---

### node_final_output

类型：output

输出字段：

```text
video_path
script
storyboard
images
audio
subtitles
run_summary
```

---

## 16. 安全要求

## 16.1 API Key

1. API Key 必须加密存储。
2. 前端不得显示完整 API Key。
3. 日志不得保存完整 API Key。
4. 导出工作流时不得导出 API Key。

## 16.2 文件系统

1. 所有文件操作必须限制在用户配置的 workspace_dir 内。
2. 读取 workspace_dir 外文件必须失败。
3. 写入 workspace_dir 外文件必须失败。
4. 删除文件功能 MVP 不实现。

## 16.3 Shell

1. shell.exec 默认需要人工确认。
2. shell.exec 必须有 timeout_seconds。
3. shell.exec 的 cwd 必须在 workspace_dir 内。
4. shell.exec 日志必须记录 command、stdout、stderr、exit_code。

## 16.4 浏览器

1. 浏览器工具必须记录访问 URL。
2. browser.screenshot 必须保存到 workspace_dir。
3. 表单提交类工具 MVP 不实现。
4. Cookie 持久化可在设置中开关。

---

## 17. 日志要求

每次运行必须记录：

```text
Run ID
Workflow ID
Workflow Version
Node ID
Node Type
Node Name
Node Input
Rendered Prompt
Model Provider
Model Name
Model Request
Model Response
Tool Calls
Tool Results
Node Output
Start Time
End Time
Duration
Input Tokens
Output Tokens
Error Message
Error Stack
```

日志页面必须支持：

```text
按 Run 查看
按 Node 查看
复制 Prompt
复制模型请求
复制模型响应
复制工具调用结果
下载完整日志 JSON
```

---

## 18. 导入导出要求

## 18.1 工作流导出

导出文件必须包含：

```text
workflow name
workflow description
workflow version
nodes
edges
required skills
required mcp tools
provider placeholders
```

不得包含：

```text
api_key
api_key_encrypted
本地绝对路径中的用户名
运行日志
```

## 18.2 工作流导入

导入时必须检查：

```text
JSON 格式是否正确
节点类型是否支持
Skill 是否存在
MCP 工具是否存在
Provider 是否需要重新绑定
变量引用是否有效
```

---

## 19. MVP 验收标准

## 19.1 Provider 验收

必须完成以下操作：

1. 新增 OpenAI Compatible Provider。
2. 输入自定义 base_url。
3. 输入 API Key。
4. 点击测试连接成功。
5. 自动拉取模型列表成功，或在失败后手动添加模型。
6. 在 AI Agent 节点中选择该模型。
7. 成功运行一次文本生成。
8. 运行日志能看到模型请求和模型响应。

必须完成以下操作：

1. 新增 Anthropic Compatible Provider。
2. 输入自定义 base_url。
3. 输入 API Key。
4. 手动添加模型。
5. 在 AI Agent 节点中选择该模型。
6. 成功运行一次文本生成。
7. reasoning_enabled 参数可以被保存并出现在节点配置中。

---

## 19.2 工作流画布验收

必须完成以下操作：

1. 新建工作流。
2. 拖入输入节点。
3. 拖入 AI Agent 节点。
4. 拖入输出节点。
5. 连线。
6. 配置 Prompt。
7. 配置模型。
8. 保存工作流。
9. 运行工作流。
10. 查看节点输出。
11. 导出工作流 JSON。
12. 删除工作流。
13. 重新导入 JSON。
14. 导入后的工作流可以运行。

---

## 19.3 MCP 工具验收

必须完成以下操作：

1. 在节点中允许 browser.search。
2. 运行节点时模型可以发起 browser.search 调用。
3. 工具调用结果返回模型。
4. 工具调用写入日志。
5. 禁用 browser.search 后，模型不能调用该工具。
6. 调用 shell.exec 时出现人工确认。
7. 用户拒绝 shell.exec 后，该工具不执行。

---

## 19.4 Skill 验收

必须完成以下操作：

1. 在节点中启用 video_script_writing Skill。
2. 节点自动加载该 Skill 的默认 Prompt 和输出 Schema。
3. 用户可以覆盖默认 Prompt。
4. 用户覆盖 Prompt 后仍保留输出 Schema。
5. 节点输出不符合 Schema 时，运行状态为 failed。
6. 失败信息显示具体 Schema 校验错误。

---

## 19.5 视频创作模板验收

必须完成以下操作：

1. 从模板创建 `AI 视频创作` 工作流。
2. 输入主题：`生成一个 30 秒视频，介绍 AI 如何帮助学生学习。`
3. 运行 task_understanding 节点。
4. 运行 research 节点。
5. 运行 script_writer 节点。
6. 在 human_review_script 节点批准文稿。
7. 运行 storyboard 节点。
8. 运行 image_prompt 节点。
9. 使用 Mock 图像生成生成占位图片。
10. 使用 Mock TTS 生成静音音频。
11. 使用 FFmpeg 导出一个可播放 MP4。
12. 最终输出包含 video_path、script、storyboard、images、audio、subtitles。

---

## 20. 推荐开发顺序

### 阶段 1：基础项目搭建

1. 创建前端项目。
2. 创建后端项目。
3. 配置 SQLite。
4. 配置本地 workspace_dir。
5. 实现基础 API。
6. 实现前后端联调。

### 阶段 2：Provider 和模型管理

1. 实现 Provider CRUD。
2. 实现 API Key 加密。
3. 实现 OpenAI Compatible Adapter。
4. 实现 Anthropic Compatible Adapter。
5. 实现模型列表获取。
6. 实现手动模型添加。

### 阶段 3：工作流画布

1. 实现工作流 CRUD。
2. 实现 React Flow 画布。
3. 实现节点拖拽。
4. 实现连线。
5. 实现节点配置面板。
6. 实现工作流导入导出。

### 阶段 4：执行引擎

1. 实现 DAG 构建。
2. 实现节点上下文。
3. 实现 Prompt 渲染。
4. 实现 AI Agent 节点运行。
5. 实现 Run 和 NodeRun 日志。
6. 实现单节点测试。

### 阶段 5：MCP 工具

1. 实现工具注册表。
2. 实现 browser.search。
3. 实现 browser.open。
4. 实现 browser.get_text。
5. 实现 filesystem.read_file。
6. 实现 filesystem.write_file。
7. 实现 shell.exec。
8. 实现 image.generate Mock。
9. 实现 tts.generate Mock。
10. 实现 video.ffmpeg_export。

### 阶段 6：Skill 系统

1. 实现 Skill 注册表。
2. 实现 Skill 列表页面。
3. 实现节点启用 Skill。
4. 实现 Skill 默认 Prompt 合并。
5. 实现输出 Schema 校验。

### 阶段 7：视频创作模板

1. 创建模板 JSON。
2. 实现从模板创建工作流。
3. 跑通完整视频创作链路。
4. 修复日志、路径、权限、FFmpeg 失败问题。

---

## 21. 完成定义

项目 MVP 完成必须同时满足：

1. 本地能启动前端和后端。
2. 用户能配置至少一个 OpenAI Compatible Provider。
3. 用户能配置至少一个 Anthropic Compatible Provider。
4. 用户能创建工作流。
5. 用户能拖拽并配置 AI Agent 节点。
6. 用户能为节点写自定义 Prompt。
7. 用户能为节点选择模型。
8. 用户能为节点选择 MCP 工具权限。
9. 用户能为节点启用 Skill。
10. 用户能运行工作流。
11. 用户能查看完整运行日志。
12. 用户能导入导出工作流。
13. 内置视频创作模板可以生成一个可播放 MP4。
14. 高风险工具调用会触发人工确认。
15. API Key 不会明文出现在前端、日志和导出文件中。
