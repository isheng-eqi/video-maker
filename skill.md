# video-maker

AI 视频生成工作流。从话题到成品视频，一步到位。支持文字卡片模式和 Kling AI 生视频模式。

## 触发方式

- `/video-maker "话题描述"`
- "帮我生成一个关于 XX 的短视频"
- "做一段 XX 主题的视频"
- "用 AI 生视频做一个 XX"

## 工作流

### 第 1 步：生成分镜脚本

根据用户话题，生成分镜脚本 JSON。规则：
- 竖屏 1080x1920，3-6 个分镜
- 每个分镜：文案(text) + AI 视觉描述(prompt) + 时长
- text 用于字幕，prompt 用于 AI 生成（要详细描述画面）
- 不同分镜用不同 bg_color 区分情绪

### 第 2 步：选择模式

**模式 A — AI 生视频**（推荐，需可灵 API）：
```bash
python builder.py storyboard.json -o output.mp4 --api kling --mode video
```
每个场景的 prompt → Kling 生成 5 秒视频 → 自动拼接成完整视频。
成本：约 0.5 元/场景。

**模式 B — AI 生图**（需可灵 API，但你的账户是视频资源包）：
```bash
python builder.py storyboard.json -o output.mp4 --api kling
```

**模式 C — 文字卡片**（免费，无需 API）：
```bash
python builder.py storyboard.json -o output.mp4
```

### 第 3 步（可选）：加背景音乐
```bash
python builder.py storyboard.json -o output.mp4 --api kling --mode video --bgm music.mp3
```

### 第 4 步（可选）：发布到抖音

调用 `douyin_upload_video` MCP 工具：
- videoPath: 生成的 mp4 路径
- title: 从分镜脚本的 title 字段取
- tags: 从话题提取 3-5 个标签

## 分镜脚本格式

```json
{
    "title": "视频标题",
    "resolution": [1080, 1920],
    "fps": 24,
    "scenes": [
        {
            "text": "字幕文案",
            "prompt": "AI 生视频的视觉描述（要详细：画面内容+风格+氛围+光效）",
            "duration": 3.0,
            "duration_sec": 5,
            "bg_color": "#1a1a2e",
            "text_color": "#ffffff",
            "font_size": 60
        }
    ]
}
```

## Prompt 写作要点（视频模式）

每个 scene 的 prompt 要详细描述：
- 画面内容：主体 + 动作 + 场景
- 风格：写实/赛博朋克/水墨/二次元...
- 氛围：温馨/壮丽/神秘/活力...
- 光效：电影级光影/柔和自然光/逆光轮廓...
- 永远加上"竖屏9:16，无文字无字幕"

示例：
```
"一只白猫坐在窗台上，阳光透过纱帘洒落，室内温馨氛围，
写实风格，电影级光影，柔和的暖色调，竖屏9:16，无文字"
```

## 配色参考

| 情绪 | bg_color | 适用场景 |
|------|----------|----------|
| 沉稳 | `#1a1a2e` | 知识科普、思考 |
| 温暖 | `#e07a5f` | 励志、情感 |
| 冷静 | `#3d405b` | 数据分析、干货 |
| 活力 | `#e63946` | 热点、观点 |
| 自然 | `#2a9d8f` | 生活方式、健康 |

## 制作建议

1. 视频模式每个场景 5 秒，3 个场景 = 15 秒短视频
2. prompt 写越详细，生成效果越好
3. 前 1-2 秒用最强钩子画面抓住注意力
4. 大场景/风景类比人物特写生成更稳定
