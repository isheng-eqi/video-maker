#!/usr/bin/env python3
"""AI 视频组装引擎 — 将分镜脚本 + 素材组装为 MP4 视频。

用法：
    # 图片文字卡片模式（无需 API）
    python builder.py storyboard.json -o output.mp4

    # AI 生图模式
    python builder.py storyboard.json -o output.mp4 --api kling

    # AI 生视频模式（可灵文生视频 → 拼接）
    python builder.py storyboard.json -o output.mp4 --api kling --mode video

分镜脚本 JSON 格式 (storyboard.json):
{
    "title": "视频标题",
    "resolution": [1080, 1920],
    "fps": 24,
    "scenes": [
        {
            "text": "字幕文案",
            "prompt": "可选：AI 生图/生视频的视觉描述",
            "duration": 3.0,
            "duration_sec": 5,       // 视频模式：单个 clip 时长 (5或10)
            "bg_color": "#1a1a2e",
            "text_color": "#ffffff",
            "font_size": 60,
            "image": null,           // 图片路径
            "video_clip": null       // 视频路径（视频模式）
        }
    ]
}
"""

import argparse
import json
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# 查找中文字体
def _find_font() -> str:
    candidates = [
        "C:/Windows/Fonts/msyh.ttc",       # 微软雅黑
        "C:/Windows/Fonts/simhei.ttf",     # 黑体
        "C:/Windows/Fonts/simsun.ttc",     # 宋体
        "C:/Windows/Fonts/STKAITI.TTF",    # 楷体
        "C:/Windows/Fonts/DENG.ttf",       # 等线
    ]
    for f in candidates:
        if os.path.exists(f):
            return f
    return "C:/Windows/Fonts/msyh.ttc"  # fallback


def _wrap_text(text: str, max_chars_per_line: int) -> list[str]:
    """将长文本按中文习惯折行"""
    lines = []
    current = ""
    for ch in text:
        if ch == '\n':
            lines.append(current)
            current = ""
        elif len(current) >= max_chars_per_line:
            lines.append(current)
            current = ch
        else:
            current += ch
    if current:
        lines.append(current)
    return lines


def render_text_card(
    text: str,
    resolution: tuple[int, int],
    bg_color: str = "#1a1a2e",
    text_color: str = "#ffffff",
    font_size: int = 60,
    font_path: str | None = None,
) -> Image.Image:
    """用 Pillow 生成纯色背景 + 居中文字卡片"""
    font_path = font_path or _find_font()
    img = Image.new("RGB", resolution, bg_color)
    draw = ImageDraw.Draw(img)

    # 根据分辨率自动调整字号和行长
    width, height = resolution
    max_chars = max(8, width // (font_size * 1.1))
    lines = _wrap_text(text, int(max_chars))

    try:
        font = ImageFont.truetype(font_path, font_size)
    except Exception:
        font = ImageFont.load_default()

    # 计算总文本高度
    line_height = font_size + 10
    total_text_height = len(lines) * line_height
    y_start = (height - total_text_height) / 2

    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        text_w = bbox[2] - bbox[0]
        x = (width - text_w) / 2
        y = y_start + i * line_height
        draw.text((x, y), line, fill=text_color, font=font)

    return img


def build_video(storyboard: dict, output_path: str, bgm: str | None = None):
    """根据分镜脚本生成视频（图片模式）"""
    from moviepy import ImageClip, AudioFileClip, concatenate_videoclips

    resolution = tuple(storyboard.get("resolution", [1080, 1920]))
    fps = storyboard.get("fps", 24)
    scenes = storyboard["scenes"]
    font_path = _find_font()

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    clips = []
    temp_dir = Path(output_path).parent / ".video_builder_tmp"
    temp_dir.mkdir(exist_ok=True)

    for i, scene in enumerate(scenes):
        text = scene.get("text", "")
        duration = scene.get("duration", 3.0)
        bg_color = scene.get("bg_color", "#1a1a2e")
        text_color = scene.get("text_color", "#ffffff")
        font_size = scene.get("font_size", 60)
        image_path = scene.get("image")

        if image_path and os.path.exists(image_path):
            img = Image.open(image_path).resize(resolution)
        else:
            img = render_text_card(
                text, resolution, bg_color, text_color, font_size, font_path
            )

        tmp_frame = temp_dir / f"scene_{i:03d}.png"
        img.save(tmp_frame)
        clip = ImageClip(str(tmp_frame), duration=duration)
        clips.append(clip)

    video = concatenate_videoclips(clips)

    if bgm and os.path.exists(bgm):
        audio = AudioFileClip(bgm)
        if audio.duration < video.duration:
            from moviepy import concatenate_audioclips
            repeats = int(video.duration / audio.duration) + 1
            audio = concatenate_audioclips([audio] * repeats)
        audio = audio.with_duration(video.duration)
        video = video.with_audio(audio)

    video.write_videofile(
        output_path, fps=fps, codec="libx264",
        audio_codec="aac" if bgm else None, preset="medium",
    )

    for f in temp_dir.glob("scene_*.png"):
        f.unlink()
    temp_dir.rmdir()

    print(f"[OK] 视频已生成: {output_path}")
    print(f"   分辨率: {resolution[0]}x{resolution[1]}")
    print(f"   时长: {video.duration:.1f} 秒")


def build_video_from_clips(storyboard: dict, output_path: str, bgm: str | None = None):
    """拼接已有视频片段（Kling AI 生成的多段 clip）"""
    from moviepy import VideoFileClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip, TextClip

    resolution = tuple(storyboard.get("resolution", [1080, 1920]))
    fps = storyboard.get("fps", 24)
    scenes = storyboard["scenes"]
    font_path = _find_font()

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    clips = []
    for i, scene in enumerate(scenes):
        video_path = scene.get("video_clip")
        text = scene.get("text", "")
        display_duration = scene.get("duration", scene.get("duration_sec", 5))

        if video_path and os.path.exists(video_path):
            clip = VideoFileClip(video_path)
            # 裁剪到指定显示时长
            if clip.duration > display_duration:
                clip = clip.subclipped(0, display_duration)
            # 调整分辨率
            if clip.size != resolution:
                clip = clip.resized(resolution)
        else:
            # 降级：生成文字卡片
            temp_dir = Path(output_path).parent / ".video_builder_tmp"
            temp_dir.mkdir(exist_ok=True)
            img = render_text_card(
                text, resolution,
                scene.get("bg_color", "#1a1a2e"),
                scene.get("text_color", "#ffffff"),
                scene.get("font_size", 60),
                font_path,
            )
            tmp_frame = temp_dir / f"scene_{i:03d}.png"
            img.save(tmp_frame)
            from moviepy import ImageClip
            clip = ImageClip(str(tmp_frame), duration=display_duration)

        clips.append(clip)

    video = concatenate_videoclips(clips, method="compose")

    if bgm and os.path.exists(bgm):
        audio = AudioFileClip(bgm)
        if audio.duration < video.duration:
            from moviepy import concatenate_audioclips
            repeats = int(video.duration / audio.duration) + 1
            audio = concatenate_audioclips([audio] * repeats)
        audio = audio.with_duration(video.duration)
        video = video.with_audio(audio)

    video.write_videofile(
        output_path, fps=fps, codec="libx264",
        audio_codec="aac" if bgm else None, preset="medium",
    )

    # 清理临时文件
    temp_dir = Path(output_path).parent / ".video_builder_tmp"
    if temp_dir.exists():
        for f in temp_dir.glob("scene_*.png"):
            f.unlink()
        try:
            temp_dir.rmdir()
        except Exception:
            pass

    print(f"[OK] 视频已生成: {output_path}")
    print(f"   分辨率: {resolution[0]}x{resolution[1]}")
    print(f"   时长: {video.duration:.1f} 秒")


def main():
    parser = argparse.ArgumentParser(description="AI 视频组装引擎")
    parser.add_argument("storyboard", help="分镜脚本 JSON 文件路径")
    parser.add_argument("-o", "--output", default="output.mp4", help="输出 MP4 路径")
    parser.add_argument("--bgm", default=None, help="背景音乐路径 (可选)")
    parser.add_argument("--api", default=None, choices=["kling", "bailian"],
                        help="AI 生图服务: kling 或 bailian")
    parser.add_argument("--mode", default="image", choices=["image", "video"],
                        help="素材模式: image(图片→视频) 或 video(Kling 文生视频)")
    parser.add_argument("--api-key", default=None, help="API Key (Bearer Token)")
    parser.add_argument("--ak", default=None, help="可灵 Access Key (AK/SK 方式)")
    parser.add_argument("--sk", default=None, help="可灵 Secret Key (AK/SK 方式)")
    parser.add_argument("--model", default="kling-v3",
                        help="AI 模型 (图片默认 kling-v3, 视频默认 kling-v1)")
    parser.add_argument("--skip-generate", action="store_true",
                        help="跳过 AI 生成，直接用已有的素材")
    args = parser.parse_args()

    with open(args.storyboard, "r", encoding="utf-8") as f:
        storyboard = json.load(f)

    api_key = args.api_key or os.environ.get("KLING_API_KEY", "")
    access_key = args.ak or os.environ.get("KLING_ACCESS_KEY", "")
    secret_key = args.sk or os.environ.get("KLING_SECRET_KEY", "")

    # AI 生成素材
    if args.api and not args.skip_generate:
        if not api_key and not (access_key and secret_key):
            print("[警告] 未提供 API 密钥，跳过 AI 生成")
        elif args.mode == "video":
            from api_generator import generate_storyboard_videos
            output_dir = os.path.dirname(os.path.abspath(args.output))
            vid_dir = os.path.join(output_dir, "ai_videos")
            vid_model = args.model if args.model != "kling-v3" else "kling-v1"
            print(f"[AI 生视频] provider={args.api}, model={vid_model}")
            storyboard = generate_storyboard_videos(
                storyboard,
                api_key=api_key,
                access_key=access_key,
                secret_key=secret_key,
                output_dir=vid_dir,
                model=vid_model,
            )
        else:
            from api_generator import generate_storyboard_images
            output_dir = os.path.dirname(os.path.abspath(args.output))
            img_dir = os.path.join(output_dir, "ai_images")
            print(f"[AI 生图] provider={args.api}, model={args.model}")
            storyboard = generate_storyboard_images(
                storyboard,
                api_key=api_key,
                access_key=access_key,
                secret_key=secret_key,
                output_dir=img_dir,
                provider=args.api,
                model=args.model,
            )

    # 组装视频
    if args.mode == "video" and any(s.get("video_clip") for s in storyboard.get("scenes", [])):
        build_video_from_clips(storyboard, args.output, args.bgm)
    else:
        build_video(storyboard, args.output, args.bgm)


if __name__ == "__main__":
    main()
