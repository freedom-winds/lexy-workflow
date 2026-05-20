"""Skill Registry with all 9 MVP built-in skills (req.md §11.2)."""

from __future__ import annotations

from typing import Any

from app.skills.base import Skill


class SkillRegistry:
    """Central registry of all available skills."""

    def __init__(self) -> None:
        self._skills: dict[str, Skill] = {}

    def register(self, skill: Skill) -> None:
        self._skills[skill.id] = skill

    def get(self, skill_id: str) -> Skill | None:
        return self._skills.get(skill_id)

    def list_all(self) -> list[Skill]:
        return list(self._skills.values())


_registry: SkillRegistry | None = None


def get_skill_registry() -> SkillRegistry:
    """Get or create the global skill registry with all built-in skills."""
    global _registry
    if _registry is not None:
        return _registry

    _registry = SkillRegistry()
    _register_builtin_skills(_registry)
    return _registry


def _register_builtin_skills(reg: SkillRegistry) -> None:
    """Register all 9 MVP built-in skills."""

    reg.register(Skill(
        id="task_understanding",
        name="任务理解",
        description="从用户输入中提取任务目标、约束条件、期望输出格式和关键信息。",
        default_system_prompt="你是一个专业的任务分析助手。你的职责是从用户的输入中精确提取任务目标、约束条件、期望输出格式和关键信息。",
        default_user_prompt="请分析以下用户输入，提取结构化的任务信息：\n\n{input}",
        input_schema={
            "type": "object",
            "properties": {
                "input": {"type": "string", "description": "用户原始输入"},
            },
            "required": ["input"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "goal": {"type": "string", "description": "任务目标"},
                "constraints": {"type": "array", "items": {"type": "string"}, "description": "约束条件"},
                "expected_output": {"type": "string", "description": "期望输出格式"},
                "key_info": {"type": "object", "description": "关键信息"},
            },
            "required": ["goal"],
        },
        recommended_model_capabilities=["text", "json_mode"],
        execution_notes="输出必须为 JSON 格式，包含 goal、constraints、expected_output、key_info 字段。",
    ))

    reg.register(Skill(
        id="task_decomposition",
        name="任务分解",
        description="将复杂任务分解为可执行的子任务序列，确定依赖关系和执行顺序。",
        default_system_prompt="你是一个专业的项目规划师。你的职责是将复杂任务分解为清晰、可执行的子任务序列。",
        default_user_prompt="请将以下任务分解为子任务序列：\n\n任务目标：{goal}\n约束条件：{constraints}",
        input_schema={
            "type": "object",
            "properties": {
                "goal": {"type": "string"},
                "constraints": {"type": "array", "items": {"type": "string"}},
                "context": {"type": "string"},
            },
            "required": ["goal"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "subtasks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "name": {"type": "string"},
                            "description": {"type": "string"},
                            "depends_on": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                },
            },
            "required": ["subtasks"],
        },
        recommended_model_capabilities=["text", "json_mode"],
        execution_notes="每个子任务必须有唯一 id、名称、描述和依赖列表。",
    ))

    reg.register(Skill(
        id="web_research",
        name="网络调研",
        description="根据研究主题进行网络搜索，收集和整理相关信息。",
        default_system_prompt="你是一个专业的网络调研员。使用搜索工具收集信息，并整理为结构化的调研报告。",
        default_user_prompt="请对以下主题进行网络调研：\n\n主题：{topic}\n要求：{requirements}",
        input_schema={
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "requirements": {"type": "string"},
                "max_sources": {"type": "integer", "default": 5},
            },
            "required": ["topic"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "findings": {"type": "array", "items": {"type": "object", "properties": {"source": {"type": "string"}, "title": {"type": "string"}, "summary": {"type": "string"}}}},
                "summary": {"type": "string"},
            },
            "required": ["findings", "summary"],
        },
        recommended_mcp_tools=["browser.search", "browser.open", "browser.get_text"],
        recommended_model_capabilities=["text", "tool_calling"],
        execution_notes="必须使用 browser.search 搜索，browser.open + browser.get_text 获取详情。",
    ))

    reg.register(Skill(
        id="research_summarization",
        name="调研总结",
        description="将调研收集的多源信息整合为结构化的总结报告。",
        default_system_prompt="你是一个专业的信息分析师。将多个来源的信息整合为清晰、结构化的总结。",
        default_user_prompt="请将以下调研结果整合为总结报告：\n\n{findings}",
        input_schema={
            "type": "object",
            "properties": {
                "findings": {"type": "array", "items": {"type": "object"}},
                "focus": {"type": "string"},
            },
            "required": ["findings"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "key_points": {"type": "array", "items": {"type": "string"}},
                "recommendations": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["summary", "key_points"],
        },
        recommended_model_capabilities=["text", "json_mode"],
        execution_notes="输出必须包含总结、关键要点和建议。",
    ))

    reg.register(Skill(
        id="video_script_writing",
        name="视频文稿撰写",
        description="根据任务要求、资料和时长生成视频旁白文稿。",
        default_system_prompt="你是专业视频文案创作者。根据提供的信息创作引人入胜的视频旁白文稿。",
        default_user_prompt="请根据以下信息生成视频旁白文稿：\n\n主题：{topic}\n时长：{duration}秒\n风格：{style}\n资料：{research}",
        input_schema={
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "duration": {"type": "integer", "description": "目标时长（秒）"},
                "style": {"type": "string", "default": "informative"},
                "research": {"type": "string"},
            },
            "required": ["topic", "duration"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "segments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "narration": {"type": "string"},
                            "duration_seconds": {"type": "number"},
                        },
                    },
                },
                "total_duration": {"type": "number"},
            },
            "required": ["segments"],
        },
        recommended_model_capabilities=["text", "json_mode"],
        execution_notes="输出必须包含分段标题、旁白文本、预计时长。总时长应接近目标时长。",
    ))

    reg.register(Skill(
        id="storyboard_design",
        name="分镜设计",
        description="根据视频文稿设计分镜头脚本，描述每个镜头的画面内容。",
        default_system_prompt="你是专业的分镜设计师。根据视频文稿为每个段落设计画面描述。",
        default_user_prompt="请根据以下视频文稿设计分镜：\n\n{script}",
        input_schema={
            "type": "object",
            "properties": {
                "script": {"type": "object", "description": "视频文稿（segments 数组）"},
                "style": {"type": "string", "default": "realistic"},
            },
            "required": ["script"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "shots": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "segment_index": {"type": "integer"},
                            "visual_description": {"type": "string"},
                            "camera_angle": {"type": "string"},
                            "duration_seconds": {"type": "number"},
                        },
                    },
                },
            },
            "required": ["shots"],
        },
        recommended_model_capabilities=["text", "json_mode"],
        execution_notes="每个分镜必须有画面描述、镜头角度和时长。",
    ))

    reg.register(Skill(
        id="image_prompt_writing",
        name="图片 Prompt 撰写",
        description="根据分镜描述生成适合 AI 图片生成模型的 prompt。",
        default_system_prompt="你是 AI 图片生成 prompt 专家。将画面描述转换为高质量的图片生成 prompt。",
        default_user_prompt="请将以下画面描述转换为图片生成 prompt：\n\n{visual_description}\n风格：{style}",
        input_schema={
            "type": "object",
            "properties": {
                "visual_description": {"type": "string"},
                "style": {"type": "string", "default": "photorealistic"},
                "aspect_ratio": {"type": "string", "default": "16:9"},
            },
            "required": ["visual_description"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "prompt": {"type": "string"},
                "negative_prompt": {"type": "string"},
            },
            "required": ["prompt"],
        },
        recommended_model_capabilities=["text"],
        execution_notes="Prompt 应详细描述画面元素、光线、构图、风格。",
    ))

    reg.register(Skill(
        id="subtitle_generation",
        name="字幕生成",
        description="根据视频文稿生成 SRT 格式字幕文件。",
        default_system_prompt="你是字幕制作专家。根据视频文稿生成精确时间轴的 SRT 字幕。",
        default_user_prompt="请根据以下文稿生成 SRT 字幕：\n\n{segments}",
        input_schema={
            "type": "object",
            "properties": {
                "segments": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["segments"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "srt_content": {"type": "string", "description": "SRT 格式字幕内容"},
                "subtitle_count": {"type": "integer"},
            },
            "required": ["srt_content"],
        },
        recommended_model_capabilities=["text"],
        execution_notes="输出标准 SRT 格式，时间轴必须与段落时长匹配。",
    ))

    reg.register(Skill(
        id="video_editing_plan",
        name="视频剪辑方案",
        description="根据所有素材（图片、音频、字幕）生成 FFmpeg 剪辑执行计划。",
        default_system_prompt="你是视频后期制作专家。根据素材列表生成 FFmpeg 命令执行计划。",
        default_user_prompt="请根据以下素材生成视频剪辑方案：\n\n图片：{images}\n音频：{audio}\n字幕：{subtitles}",
        input_schema={
            "type": "object",
            "properties": {
                "images": {"type": "array", "items": {"type": "object"}},
                "audio": {"type": "object"},
                "subtitles": {"type": "object"},
                "output_format": {"type": "string", "default": "mp4"},
            },
            "required": ["images", "audio"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "steps": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "tool": {"type": "string"},
                            "params": {"type": "object"},
                            "description": {"type": "string"},
                        },
                    },
                },
            },
            "required": ["steps"],
        },
        recommended_mcp_tools=["video.ffmpeg_concat", "video.ffmpeg_add_subtitles", "video.ffmpeg_export"],
        recommended_model_capabilities=["text", "json_mode", "tool_calling"],
        execution_notes="输出的 steps 中每个 tool 必须是有效的 MCP 工具 ID。",
    ))


__all__ = ["SkillRegistry", "get_skill_registry"]
