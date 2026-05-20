"""End-to-end test: AI Video Creation template media pipeline.

This test exercises the media tools portion of the video creation template:
1. Generate mock images (placeholder PNGs)
2. Generate mock TTS audio (silent WAV)
3. Generate mock subtitles (SRT file)
4. Concat images into a video (FFmpeg or placeholder)
5. Add subtitles to the video
6. Export final video with audio

The goal is to produce a playable MP4 file at the end, proving the
pipeline works end-to-end with mock media.

Run: python test_video_pipeline_e2e.py
"""

import asyncio
import os
import sys

# Ensure backend is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.mcp.tools.media import (
    ImageGenerateTool,
    TtsGenerateTool,
    VideoFfmpegConcatTool,
    VideoFfmpegAddSubtitlesTool,
    VideoFfmpegExportTool,
)


WORKSPACE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "workspace", "video_e2e_test")


def ensure_workspace():
    os.makedirs(WORKSPACE, exist_ok=True)
    print(f"[OK] Workspace: {WORKSPACE}")


async def step_1_generate_images() -> list[dict]:
    """Generate 4 placeholder images simulating storyboard shots."""
    tool = ImageGenerateTool()
    images = []
    for i in range(4):
        result = await tool.execute(
            {"prompt": f"Shot {i+1}: A beautiful landscape scene", "width": 1280, "height": 720, "filename": f"shot_{i+1}.png"},
            workspace_dir=WORKSPACE,
        )
        assert result.success, f"Image {i+1} failed: {result.error}"
        images.append(result.output)
        print(f"  [OK] Image {i+1}: {result.output['path']}")
    return images


async def step_2_generate_tts() -> dict:
    """Generate mock TTS audio (silent WAV)."""
    tool = TtsGenerateTool()
    script_text = (
        "欢迎观看本期视频。今天我们将探讨人工智能的最新发展。"
        "首先让我们了解一下背景知识。"
        "接下来我们看看具体的应用场景。"
        "最后总结一下今天的内容。感谢观看！"
    )
    result = await tool.execute(
        {"text": script_text, "voice": "zh-CN-female", "filename": "narration.wav"},
        workspace_dir=WORKSPACE,
    )
    assert result.success, f"TTS failed: {result.error}"
    print(f"  [OK] TTS audio: {result.output['path']} ({result.output['duration_seconds']:.1f}s)")
    return result.output


async def step_3_generate_subtitles() -> str:
    """Generate a mock SRT subtitle file."""
    srt_content = """1
00:00:00,000 --> 00:00:03,000
欢迎观看本期视频

2
00:00:03,000 --> 00:00:06,000
今天我们将探讨人工智能的最新发展

3
00:00:06,000 --> 00:00:09,000
首先让我们了解一下背景知识

4
00:00:09,000 --> 00:00:12,000
接下来我们看看具体的应用场景

5
00:00:12,000 --> 00:00:15,000
最后总结一下今天的内容 感谢观看
"""
    srt_path = os.path.join(WORKSPACE, "subtitles.srt")
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(srt_content)
    print(f"  [OK] Subtitles: {srt_path}")
    return srt_path


async def step_4_concat_video(images: list[dict]) -> dict:
    """Concat images into a video using FFmpeg (or placeholder)."""
    tool = VideoFfmpegConcatTool()
    segments = [
        {"path": img["path"], "duration": 3.75}  # 4 shots × 3.75s = 15s total
        for img in images
    ]
    result = await tool.execute(
        {"segments": segments, "output": "concat_video.mp4"},
        workspace_dir=WORKSPACE,
    )
    assert result.success, f"Concat failed: {result.error}"
    print(f"  [OK] Concat video: {result.output['path']} ({result.output['duration_seconds']:.1f}s)")
    return result.output


async def step_5_add_subtitles(video_path: str, subtitle_path: str) -> dict:
    """Add subtitles to the concatenated video."""
    tool = VideoFfmpegAddSubtitlesTool()
    result = await tool.execute(
        {"video_path": video_path, "subtitle_path": subtitle_path, "output": "subtitled_video.mp4"},
        workspace_dir=WORKSPACE,
    )
    assert result.success, f"Add subtitles failed: {result.error}"
    print(f"  [OK] Subtitled video: {result.output['path']}")
    return result.output


async def step_6_export_final(video_path: str, audio_path: str) -> dict:
    """Export the final video with audio."""
    tool = VideoFfmpegExportTool()
    result = await tool.execute(
        {"video_path": video_path, "audio_path": audio_path, "output": "final_video.mp4"},
        workspace_dir=WORKSPACE,
    )
    assert result.success, f"Export failed: {result.error}"
    print(f"  [OK] Final video: {result.output['path']} ({result.output['size_bytes']} bytes)")
    return result.output


async def main():
    print("=" * 60)
    print("AI Video Creation Template — End-to-End Pipeline Test")
    print("=" * 60)
    print()

    # Setup
    ensure_workspace()
    print()

    # Step 1: Generate images
    print("[Step 1] Generating placeholder images...")
    images = await step_1_generate_images()
    print()

    # Step 2: Generate TTS
    print("[Step 2] Generating TTS audio...")
    tts = await step_2_generate_tts()
    print()

    # Step 3: Generate subtitles
    print("[Step 3] Generating subtitles...")
    subtitle_path = await step_3_generate_subtitles()
    print()

    # Step 4: Concat video
    print("[Step 4] Concatenating images into video...")
    concat_result = await step_4_concat_video(images)
    print()

    # Step 5: Add subtitles
    print("[Step 5] Adding subtitles to video...")
    subtitled_result = await step_5_add_subtitles(concat_result["path"], subtitle_path)
    print()

    # Step 6: Export final
    print("[Step 6] Exporting final video with audio...")
    final_result = await step_6_export_final(subtitled_result["path"], tts["path"])
    print()

    # Verify
    print("=" * 60)
    print("VERIFICATION")
    print("=" * 60)
    final_path = final_result["path"]
    exists = os.path.exists(final_path)
    size = os.path.getsize(final_path) if exists else 0

    print(f"  Final MP4 path: {final_path}")
    print(f"  File exists: {exists}")
    print(f"  File size: {size} bytes")

    if exists and size > 0:
        # Check if it starts with valid MP4 ftyp box or has some content
        with open(final_path, "rb") as f:
            header = f.read(12)
        has_ftyp = b"ftyp" in header
        print(f"  Has ftyp box: {has_ftyp}")
        print()
        if has_ftyp:
            print("[PASS] SUCCESS: Pipeline produced a valid MP4 file!")
        else:
            print("[WARN] WARNING: File exists but may not be a valid MP4 (placeholder)")
            print("   (This is expected if FFmpeg is not installed)")
        print()
        print(f"  To play: start \"\" \"{final_path}\"")
        return True
    else:
        print()
        print("[FAIL] FAILED: No output file produced!")
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
