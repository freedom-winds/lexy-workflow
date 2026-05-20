"""AI Video Creation template (req.md §15).

A 15-node workflow template that produces a video from a text topic:
1. Input (topic + duration)
2. Task Understanding (agent + skill)
3. Task Decomposition (agent + skill)
4. Web Research (agent + skill + browser tools)
5. Research Summarization (agent + skill)
6. Video Script Writing (agent + skill)
7. Storyboard Design (agent + skill)
8. Image Prompt Writing (loop + agent + skill)
9. Image Generation (loop + image.generate tool)
10. TTS Generation (agent + tts.generate tool)
11. Subtitle Generation (agent + skill)
12. Video Concat (transform + video.ffmpeg_concat)
13. Add Subtitles (transform + video.ffmpeg_add_subtitles)
14. Video Export (transform + video.ffmpeg_export)
15. Output (final MP4 path)
"""

VIDEO_CREATION_TEMPLATE: dict = {
    "name": "AI 视频创作",
    "description": "从文字主题自动生成完整视频：调研→文稿→分镜→图片→配音→字幕→合成",
    "nodes": [
        {
            "id": "input_1",
            "type": "input",
            "name": "视频主题输入",
            "position": {"x": 100, "y": 300},
            "config": {
                "fields": [
                    {"name": "topic", "type": "string", "label": "视频主题", "required": True},
                    {"name": "duration", "type": "integer", "label": "目标时长(秒)", "default": 60},
                    {"name": "style", "type": "string", "label": "风格", "default": "informative"},
                ],
            },
        },
        {
            "id": "agent_task_understanding",
            "type": "agent",
            "name": "任务理解",
            "position": {"x": 350, "y": 300},
            "skills": ["task_understanding"],
            "model": "",
            "input_mapping": {"input": "{{input_1.topic}}"},
        },
        {
            "id": "agent_task_decomposition",
            "type": "agent",
            "name": "任务分解",
            "position": {"x": 600, "y": 300},
            "skills": ["task_decomposition"],
            "model": "",
            "input_mapping": {
                "goal": "{{agent_task_understanding.goal}}",
                "constraints": "{{agent_task_understanding.constraints}}",
            },
        },
        {
            "id": "agent_web_research",
            "type": "agent",
            "name": "网络调研",
            "position": {"x": 850, "y": 300},
            "skills": ["web_research"],
            "model": "",
            "mcp_permissions": {"allow": ["browser.search", "browser.open", "browser.get_text"]},
            "input_mapping": {
                "topic": "{{input_1.topic}}",
                "requirements": "{{agent_task_understanding.goal}}",
            },
        },
        {
            "id": "agent_research_summary",
            "type": "agent",
            "name": "调研总结",
            "position": {"x": 1100, "y": 300},
            "skills": ["research_summarization"],
            "model": "",
            "input_mapping": {"findings": "{{agent_web_research.findings}}"},
        },
        {
            "id": "agent_script_writing",
            "type": "agent",
            "name": "视频文稿撰写",
            "position": {"x": 1350, "y": 300},
            "skills": ["video_script_writing"],
            "model": "",
            "input_mapping": {
                "topic": "{{input_1.topic}}",
                "duration": "{{input_1.duration}}",
                "style": "{{input_1.style}}",
                "research": "{{agent_research_summary.summary}}",
            },
        },
        {
            "id": "agent_storyboard",
            "type": "agent",
            "name": "分镜设计",
            "position": {"x": 1600, "y": 300},
            "skills": ["storyboard_design"],
            "model": "",
            "input_mapping": {"script": "{{agent_script_writing}}"},
        },
        {
            "id": "loop_image_prompts",
            "type": "loop",
            "name": "生成图片 Prompt",
            "position": {"x": 1850, "y": 200},
            "config": {
                "items_path": "{{agent_storyboard.shots}}",
                "loop_variable": "shot",
                "sub_workflow": {
                    "nodes": [
                        {
                            "id": "agent_img_prompt",
                            "type": "agent",
                            "skills": ["image_prompt_writing"],
                            "input_mapping": {
                                "visual_description": "{{shot.visual_description}}",
                                "style": "{{input_1.style}}",
                            },
                        },
                    ],
                },
            },
        },
        {
            "id": "loop_image_gen",
            "type": "loop",
            "name": "生成图片",
            "position": {"x": 2100, "y": 200},
            "config": {
                "items_path": "{{loop_image_prompts.results}}",
                "loop_variable": "img_prompt",
                "mcp_tool": "image.generate",
                "tool_params": {
                    "prompt": "{{img_prompt.prompt}}",
                    "width": 1280,
                    "height": 720,
                },
            },
        },
        {
            "id": "agent_tts",
            "type": "agent",
            "name": "语音合成",
            "position": {"x": 1850, "y": 450},
            "skills": [],
            "model": "",
            "mcp_permissions": {"allow": ["tts.generate"]},
            "system_prompt": "将视频文稿的所有旁白文本合并，调用 tts.generate 生成完整音频。",
            "input_mapping": {"segments": "{{agent_script_writing.segments}}"},
        },
        {
            "id": "agent_subtitles",
            "type": "agent",
            "name": "字幕生成",
            "position": {"x": 2100, "y": 450},
            "skills": ["subtitle_generation"],
            "model": "",
            "input_mapping": {"segments": "{{agent_script_writing.segments}}"},
        },
        {
            "id": "transform_concat",
            "type": "transform",
            "name": "视频拼接",
            "position": {"x": 2350, "y": 300},
            "config": {
                "mcp_tool": "video.ffmpeg_concat",
                "params": {
                    "segments": "{{loop_image_gen.results}}",
                    "output": "concat_video.mp4",
                },
            },
        },
        {
            "id": "transform_subtitles",
            "type": "transform",
            "name": "添加字幕",
            "position": {"x": 2600, "y": 300},
            "config": {
                "mcp_tool": "video.ffmpeg_add_subtitles",
                "params": {
                    "video_path": "{{transform_concat.path}}",
                    "subtitle_path": "{{agent_subtitles.srt_path}}",
                    "output": "subtitled_video.mp4",
                },
            },
        },
        {
            "id": "transform_export",
            "type": "transform",
            "name": "视频导出",
            "position": {"x": 2850, "y": 300},
            "config": {
                "mcp_tool": "video.ffmpeg_export",
                "params": {
                    "video_path": "{{transform_subtitles.path}}",
                    "audio_path": "{{agent_tts.audio_path}}",
                    "output": "final_video.mp4",
                },
            },
        },
        {
            "id": "output_1",
            "type": "output",
            "name": "最终视频",
            "position": {"x": 3100, "y": 300},
            "config": {
                "output_mapping": {
                    "video_path": "{{transform_export.path}}",
                    "duration": "{{transform_export.duration_seconds}}",
                    "size": "{{transform_export.size_bytes}}",
                },
            },
        },
    ],
    "edges": [
        {"source": "input_1", "target": "agent_task_understanding"},
        {"source": "agent_task_understanding", "target": "agent_task_decomposition"},
        {"source": "agent_task_decomposition", "target": "agent_web_research"},
        {"source": "agent_web_research", "target": "agent_research_summary"},
        {"source": "agent_research_summary", "target": "agent_script_writing"},
        {"source": "agent_script_writing", "target": "agent_storyboard"},
        {"source": "agent_storyboard", "target": "loop_image_prompts"},
        {"source": "loop_image_prompts", "target": "loop_image_gen"},
        {"source": "loop_image_gen", "target": "transform_concat"},
        {"source": "agent_script_writing", "target": "agent_tts"},
        {"source": "agent_script_writing", "target": "agent_subtitles"},
        {"source": "agent_tts", "target": "transform_export"},
        {"source": "agent_subtitles", "target": "transform_subtitles"},
        {"source": "transform_concat", "target": "transform_subtitles"},
        {"source": "transform_subtitles", "target": "transform_export"},
        {"source": "transform_export", "target": "output_1"},
    ],
    "variables": {
        "default_model": "",
        "workspace_subdir": "video_output",
    },
}

__all__ = ["VIDEO_CREATION_TEMPLATE"]
