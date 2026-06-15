#!/usr/bin/env python3
"""可灵 (Kling) AI 图片/视频生成接口 — 为 video-maker 提供 AI 素材。

支持两种认证方式：
1. AK/SK 密钥对 → 自动生成 JWT Token（可灵控制台获取的 Access Key + Secret Key）
2. Bearer Token → 直接用 API Key 字符串

API Key 获取：
- 可灵官方：https://klingai.com → 控制台 → API 密钥

用法：
    # 图片生成
    python api_generator.py image --prompt "一只猫" --ak xxx --sk xxx
    # 视频生成
    python api_generator.py video --prompt "日出云海" --ak xxx --sk xxx
    # 分镜批量
    python api_generator.py batch storyboard.json --ak xxx --sk xxx --mode video
"""

import argparse
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

# ── API 端点 ──────────────────────────────────────────────
ENDPOINTS = {
    "kling": {
        "create_image": "https://api-beijing.klingai.com/v1/images/generations",
        "query_image": "https://api-beijing.klingai.com/v1/images/generations/{task_id}",
        "create_video": "https://api-beijing.klingai.com/v1/videos/text2video",
        "query_video": "https://api-beijing.klingai.com/v1/videos/text2video/{task_id}",
    },
    "bailian": {
        "create": "https://dashscope.aliyuncs.com/api/v1/services/aigc/image-generation/generation",
        "query": "https://dashscope.aliyuncs.com/api/v1/tasks/{task_id}",
    },
}

# ── 模型配置 ──────────────────────────────────────────────
MODELS = {
    "kling-v3": {
        "provider": "kling",
        "model_name": "kling-v3",
        "resolutions": ["1k", "2k"],
        "max_prompt_len": 2500,
    },
    "kling-v3-omni": {
        "provider": "kling",
        "model_name": "kling-v3-omni",
        "resolutions": ["1k", "2k", "4k"],
        "max_prompt_len": 2500,
    },
    "bailian-kling-v3": {
        "provider": "bailian",
        "model_name": "kling/kling-v3-image-generation",
        "resolutions": ["1k", "2k"],
        "max_prompt_len": 2500,
    },
}

# ── 视频模型配置 ──────────────────────────────────────────
VIDEO_MODELS = {
    "kling-v1": {"duration": "5", "modes": ["std", "pro"]},
    "kling-v1-5": {"duration": "5", "modes": ["std", "pro"]},
    "kling-v2": {"duration": "5", "modes": ["std", "pro"]},
}


def _api_request(url: str, method: str = "GET", headers: dict | None = None,
                 body: dict | None = None, timeout: int = 30) -> dict:
    """发送 HTTP 请求，返回 JSON"""
    headers = headers or {}
    data = None
    if body:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"API 请求失败 [{e.code}]: {err_body}")


def _make_jwt(access_key: str, secret_key: str) -> str:
    """用 AK/SK 生成 Kling API 所需的 JWT Token"""
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT", "kid": access_key}
    payload = {"iss": access_key, "iat": now, "nbf": now, "exp": now + 3600}

    h = base64.urlsafe_b64encode(
        json.dumps(header, separators=(",", ":")).encode()
    ).rstrip(b"=").decode()
    p = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode()
    ).rstrip(b"=").decode()
    msg = f"{h}.{p}"
    sig = base64.urlsafe_b64encode(
        hmac.new(secret_key.encode(), msg.encode(), hashlib.sha256).digest()
    ).rstrip(b"=").decode()
    return f"{msg}.{sig}"


def _get_auth_header(api_key: str = "", access_key: str = "", secret_key: str = "") -> str:
    """获取 Authorization header，优先用 AK/SK 生成 JWT"""
    if access_key and secret_key:
        return f"Bearer {_make_jwt(access_key, secret_key)}"
    if api_key:
        return f"Bearer {api_key}"
    raise ValueError("需要提供 api_key 或 (access_key + secret_key)")


def generate_kling(
    prompt: str,
    api_key: str = "",
    access_key: str = "",
    secret_key: str = "",
    model: str = "kling-v3",
    negative_prompt: str = "",
    aspect_ratio: str = "9:16",
    resolution: str = "1k",
    n: int = 1,
) -> list[str]:
    """可灵官方 API：提交生成任务 → 轮询 → 返回图片 URL 列表

    支持两种认证：
    - api_key: 直接 Bearer Token
    - access_key + secret_key: 自动生成 JWT
    """
    cfg = MODELS[model]
    endpoint = ENDPOINTS[cfg["provider"]]

    # 1. 创建任务
    create_body = {
        "model_name": cfg["model_name"],
        "prompt": prompt[: cfg["max_prompt_len"]],
        "negative_prompt": negative_prompt[: cfg["max_prompt_len"]],
        "n": n,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
    }
    auth = _get_auth_header(api_key=api_key, access_key=access_key, secret_key=secret_key)
    headers = {"Authorization": auth}

    print(f"  [生成] 提交任务: {prompt[:60]}...")
    result = _api_request(endpoint["create_image"], method="POST", headers=headers, body=create_body)

    if result.get("code") != 0:
        raise RuntimeError(f"创建任务失败: {result.get('message', result)}")

    task_id = result["data"]["task_id"]
    print(f"  [轮询] task_id={task_id}")

    # 2. 轮询等待完成
    query_url = endpoint["query_image"].format(task_id=task_id)
    max_wait = 180  # 最多等 3 分钟
    interval = 3
    waited = 0

    while waited < max_wait:
        time.sleep(interval)
        waited += interval

        result = _api_request(query_url, headers=headers)
        if result.get("code") != 0:
            raise RuntimeError(f"查询任务失败: {result.get('message', result)}")

        status = result["data"]["task_status"]
        if status == "succeed":
            images = result["data"]["task_result"]["images"]
            urls = [img["url"] for img in images]
            print(f"  [完成] 生成 {len(urls)} 张图片 ({waited}s)")
            return urls
        elif status == "failed":
            raise RuntimeError(f"图片生成失败: {result['data'].get('task_status_msg', '未知错误')}")

        print(f"  [等待] {status} ({waited}s/{max_wait}s)")

    raise TimeoutError(f"图片生成超时 ({max_wait}s)")


# ── 视频生成 ──────────────────────────────────────────────

def generate_kling_video(
    prompt: str,
    api_key: str = "",
    access_key: str = "",
    secret_key: str = "",
    model: str = "kling-v1",
    duration: str = "5",
    mode: str = "std",
    aspect_ratio: str = "9:16",
    cfg_scale: float = 0.5,
    max_wait: int = 600,
) -> str:
    """可灵文生视频：提交任务 → 轮询 → 返回视频下载 URL"""
    auth = _get_auth_header(api_key=api_key, access_key=access_key, secret_key=secret_key)
    headers = {"Authorization": auth}
    endpoint = ENDPOINTS["kling"]

    body = {
        "model_name": model,
        "prompt": prompt[:2500],
        "duration": duration,
        "mode": mode,
        "aspect_ratio": aspect_ratio,
        "cfg_scale": cfg_scale,
    }

    print(f"  [视频] 提交: {prompt[:60]}...")
    result = _api_request(endpoint["create_video"], method="POST", headers=headers, body=body)

    if result.get("code") != 0:
        raise RuntimeError(f"创建视频任务失败: {result.get('message', result)}")

    task_id = result["data"]["task_id"]
    print(f"  [视频] task_id={task_id}")

    query_url = endpoint["query_video"].format(task_id=task_id)
    interval = 5
    waited = 0

    while waited < max_wait:
        time.sleep(interval)
        waited += interval

        result = _api_request(query_url, headers=headers)
        if result.get("code") != 0:
            raise RuntimeError(f"查询视频任务失败: {result.get('message', result)}")

        status = result["data"]["task_status"]
        if status == "succeed":
            video_url = result["data"]["task_result"]["videos"][0]["url"]
            print(f"  [视频] 完成 ({waited}s)")
            return video_url
        elif status == "failed":
            raise RuntimeError(f"视频生成失败: {result['data'].get('task_status_msg', '未知错误')}")

        # 视频生成慢，少打印点
        if waited % 30 == 0:
            print(f"  [视频] {status}... ({waited}s)")

    raise TimeoutError(f"视频生成超时 ({max_wait}s)")


def generate_storyboard_videos(
    storyboard: dict,
    api_key: str = "",
    access_key: str = "",
    secret_key: str = "",
    output_dir: str = "./ai_videos",
    model: str = "kling-v1",
) -> dict:
    """为分镜脚本的每个场景生成 Kling 视频，下载后更新 video_clip 字段"""
    scenes = storyboard.get("scenes", [])
    total = len(scenes)
    resolution = storyboard.get("resolution", [1080, 1920])
    w, h = resolution
    aspect_ratio = "9:16" if h > w else "16:9"

    os.makedirs(output_dir, exist_ok=True)

    for i, scene in enumerate(scenes):
        if scene.get("video_clip"):
            print(f"\n[{i+1}/{total}] 跳过（已有视频）")
            continue

        visual_prompt = scene.get("prompt") or _text_to_visual_prompt(scene.get("text", ""))
        if not visual_prompt.strip():
            print(f"\n[{i+1}/{total}] 跳过（无 prompt）")
            continue

        print(f"\n[{i+1}/{total}] {visual_prompt[:80]}...")

        try:
            url = generate_kling_video(
                prompt=visual_prompt,
                api_key=api_key,
                access_key=access_key,
                secret_key=secret_key,
                model=model,
                duration=str(scene.get("duration_sec", 5)),
                aspect_ratio=aspect_ratio,
            )
            local_path = os.path.join(output_dir, f"clip_{i:03d}.mp4")
            print(f"  [下载] {os.path.basename(local_path)}")
            req = urllib.request.Request(url, headers={"User-Agent": "video-maker/1.0"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                with open(local_path, "wb") as f:
                    f.write(resp.read())
            scene["video_clip"] = local_path
            print(f"  -> {os.path.basename(local_path)}")
        except Exception as e:
            print(f"  [错误] {e}")

    return storyboard


def generate_bailian(
    prompt: str,
    api_key: str,
    model: str = "bailian-kling-v3",
    negative_prompt: str = "",
    aspect_ratio: str = "9:16",
    resolution: str = "1k",
    n: int = 1,
) -> list[str]:
    """阿里云百炼 API（底层调用可灵模型）"""
    cfg = MODELS[model]
    endpoint = ENDPOINTS["bailian"]

    create_body = {
        "model": cfg["model_name"],
        "input": {
            "messages": [{
                "role": "user",
                "content": [{"text": prompt}]
            }]
        },
        "parameters": {
            "n": n,
            "aspect_ratio": aspect_ratio,
            "resolution": resolution,
        },
    }
    if negative_prompt:
        create_body["parameters"]["negative_prompt"] = negative_prompt

    headers = {
        "Authorization": f"Bearer {api_key}",
        "X-DashScope-Async": "enable",
    }

    print(f"  [生成] 提交任务: {prompt[:60]}...")
    result = _api_request(endpoint["create"], method="POST", headers=headers, body=create_body)

    if "output" not in result:
        raise RuntimeError(f"创建任务失败: {result}")

    task_id = result["output"]["task_id"]
    print(f"  [轮询] task_id={task_id}")

    query_url = endpoint["query"].format(task_id=task_id)
    max_wait = 180
    interval = 3
    waited = 0

    while waited < max_wait:
        time.sleep(interval)
        waited += interval

        result = _api_request(query_url, headers=headers)
        status = result.get("output", {}).get("task_status", "")

        if status == "SUCCEEDED":
            results = result["output"].get("results", [])
            urls = [r["url"] for r in results]
            print(f"  [完成] 生成 {len(urls)} 张图片 ({waited}s)")
            return urls
        elif status == "FAILED":
            raise RuntimeError(f"图片生成失败: {result['output'].get('message', '未知错误')}")

        print(f"  [等待] {status} ({waited}s/{max_wait}s)")

    raise TimeoutError(f"图片生成超时 ({max_wait}s)")


def generate_image(
    prompt: str,
    api_key: str = "",
    access_key: str = "",
    secret_key: str = "",
    provider: str = "kling",
    model: str = "kling-v3",
    negative_prompt: str = "低质量, 模糊, 变形, 扭曲, 水印, 文字",
    aspect_ratio: str = "9:16",
    resolution: str = "1k",
    n: int = 1,
) -> list[str]:
    """统一的图片生成入口"""
    if provider == "kling":
        return generate_kling(prompt, api_key=api_key, access_key=access_key,
                            secret_key=secret_key, model=model,
                            negative_prompt=negative_prompt, aspect_ratio=aspect_ratio,
                            resolution=resolution, n=n)
    elif provider == "bailian":
        return generate_bailian(prompt, api_key=api_key, model=model,
                              negative_prompt=negative_prompt, aspect_ratio=aspect_ratio,
                              resolution=resolution, n=n)
    else:
        raise ValueError(f"不支持的 provider: {provider}，可选: kling, bailian")


def download_images(urls: list[str], output_dir: str, prefix: str = "scene") -> list[str]:
    """下载图片到本地目录，返回本地路径列表"""
    os.makedirs(output_dir, exist_ok=True)
    paths = []

    for i, url in enumerate(urls):
        ext = ".jpg"
        local_path = os.path.join(output_dir, f"{prefix}_{i:03d}{ext}")
        print(f"  [下载] {os.path.basename(local_path)}")

        req = urllib.request.Request(url, headers={"User-Agent": "video-maker/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            with open(local_path, "wb") as f:
                f.write(resp.read())

        paths.append(local_path)

    return paths


def generate_storyboard_images(
    storyboard: dict,
    api_key: str = "",
    access_key: str = "",
    secret_key: str = "",
    output_dir: str = "./ai_images",
    provider: str = "kling",
    model: str = "kling-v3",
) -> dict:
    """为分镜脚本的每个场景生成图片，更新 image 字段"""
    scenes = storyboard.get("scenes", [])
    total = len(scenes)
    resolution = storyboard.get("resolution", [1080, 1920])
    w, h = resolution
    aspect_ratio = f"{w}:{h}" if w < h else f"{w}:{h}"

    # 分辨率 → Kling aspect_ratio 映射
    # Kling 支持的宽高比: 1:1, 4:3, 3:4, 16:9, 9:16, 3:2, 2:3, 21:9
    ratio_map = {
        (1080, 1920): "9:16",
        (1920, 1080): "16:9",
        (1024, 1024): "1:1",
        (1440, 1080): "4:3",
        (1080, 1440): "3:4",
    }
    kling_ratio = ratio_map.get((w, h), "9:16")

    for i, scene in enumerate(scenes):
        if scene.get("image"):
            print(f"\n[{i+1}/{total}] 跳过（已有图片）: {scene.get('text', '')[:40]}")
            continue

        prompt_text = scene.get("text", scene.get("prompt", ""))
        if not prompt_text:
            print(f"\n[{i+1}/{total}] 跳过（无文案）")
            continue

        visual_prompt = scene.get("prompt") or _text_to_visual_prompt(prompt_text)
        print(f"\n[{i+1}/{total}] 生成: {visual_prompt[:80]}...")

        try:
            urls = generate_image(
                prompt=visual_prompt,
                api_key=api_key,
                access_key=access_key,
                secret_key=secret_key,
                provider=provider,
                model=model,
                aspect_ratio=kling_ratio,
                resolution="1k",
                n=1,
            )
            paths = download_images(urls, output_dir, prefix=f"scene_{i:03d}")
            scene["image"] = paths[0]
            print(f"  -> {os.path.basename(paths[0])}")
        except Exception as e:
            print(f"  [错误] {e} — 此场景将使用文字卡片")

    return storyboard


def _text_to_visual_prompt(text: str) -> str:
    """将中文文案转化为视觉描述性 prompt"""
    # 简单策略：保留原文案精髓，添加画面质感描述
    base = text.replace("\n", "，")
    return (
        f"{base}，"
        "竖屏9:16构图，高清写实风格，"
        "电影级光影，柔和的色彩，"
        "适合短视频背景，无文字无字幕"
    )


# ── CLI ───────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="可灵 AI 图片/视频生成")
    sub = parser.add_subparsers(dest="cmd")

    # 单张图片
    img = sub.add_parser("image", help="文生图")
    img.add_argument("--prompt", required=True, help="图片描述")
    img.add_argument("--api-key", default="")
    img.add_argument("--ak", default="")
    img.add_argument("--sk", default="")
    img.add_argument("--provider", default="kling", choices=["kling", "bailian"])
    img.add_argument("--model", default="kling-v3")
    img.add_argument("--aspect-ratio", default="9:16")
    img.add_argument("-o", "--output", default="./generated_images")

    # 单个视频
    vid = sub.add_parser("video", help="文生视频")
    vid.add_argument("--prompt", required=True, help="视频描述")
    vid.add_argument("--api-key", default="")
    vid.add_argument("--ak", default="")
    vid.add_argument("--sk", default="")
    vid.add_argument("--model", default="kling-v1")
    vid.add_argument("--duration", default="5", choices=["5", "10"])
    vid.add_argument("--aspect-ratio", default="9:16")
    vid.add_argument("-o", "--output", default="./generated_videos")

    # 批量生成（分镜脚本）
    batch = sub.add_parser("batch", help="为分镜脚本批量生成素材")
    batch.add_argument("storyboard", help="分镜脚本 JSON")
    batch.add_argument("--api-key", default="")
    batch.add_argument("--ak", default="")
    batch.add_argument("--sk", default="")
    batch.add_argument("--provider", default="kling", choices=["kling", "bailian"])
    batch.add_argument("--model", default="kling-v3")
    batch.add_argument("--mode", default="image", choices=["image", "video"])
    batch.add_argument("-o", "--output", default="./generated_images")

    args = parser.parse_args()

    api_key = args.api_key or os.environ.get("KLING_API_KEY", "")
    access_key = args.ak or os.environ.get("KLING_ACCESS_KEY", "")
    secret_key = args.sk or os.environ.get("KLING_SECRET_KEY", "")

    if args.cmd == "image":
        urls = generate_image(
            prompt=args.prompt, api_key=api_key,
            access_key=access_key, secret_key=secret_key,
            provider=args.provider, model=args.model,
            aspect_ratio=args.aspect_ratio,
        )
        paths = download_images(urls, args.output)
        print(f"\n[DONE] {len(paths)} 张图片保存到: {args.output}")

    elif args.cmd == "video":
        url = generate_kling_video(
            prompt=args.prompt, api_key=api_key,
            access_key=access_key, secret_key=secret_key,
            model=args.model, duration=args.duration,
            aspect_ratio=args.aspect_ratio,
        )
        os.makedirs(args.output, exist_ok=True)
        local = os.path.join(args.output, "kling_video.mp4")
        print(f"  [下载] {local}")
        req = urllib.request.Request(url, headers={"User-Agent": "video-maker/1.0"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            with open(local, "wb") as f:
                f.write(resp.read())
        print(f"\n[DONE] 视频保存到: {local}")

    elif args.cmd == "batch":
        with open(args.storyboard, "r", encoding="utf-8") as f:
            sb = json.load(f)

        if args.mode == "video":
            sb = generate_storyboard_videos(
                sb, api_key=api_key, access_key=access_key,
                secret_key=secret_key, output_dir=args.output,
                model=args.model,
            )
        else:
            sb = generate_storyboard_images(
                sb, api_key=api_key, access_key=access_key,
                secret_key=secret_key, output_dir=args.output,
                provider=args.provider, model=args.model,
            )

        out_path = args.storyboard.replace(".json", "_with_assets.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(sb, f, ensure_ascii=False, indent=2)
        print(f"\n[DONE] 分镜脚本已更新: {out_path}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
