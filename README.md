# video-maker

AI 视频生成工作流 — 从话题到成品视频，一步到位。

## 三种模式

| 模式 | 命令 | API | 效果 |
|------|------|-----|------|
| **文字卡片** | `python builder.py storyboard.json -o output.mp4` | 不需要 | 纯色背景 + 居中文字，免费 |
| **AI 生图** | `python builder.py storyboard.json -o output.mp4 --api kling` | 可灵 | AI 图 → 文字叠加 → 拼接视频 |
| **AI 生视频** | `python builder.py storyboard.json -o output.mp4 --api kling --mode video` | 可灵 | 文生视频 5s clips → 拼接 |

## 工作流

```
用户话题
  ↓
[1] 生成分镜脚本 JSON（3-6 个场景）
  ↓
[2] 选择模式运行 builder.py
  ↓
[3] 输出 MP4（可选：加背景音乐）
  ↓
[4] 发布到抖音（一键）
```

## 快速开始

### 1. 创建分镜脚本

手写或让 AI 生成 `storyboard.json`：

```json
{
    "title": "视频标题",
    "resolution": [1080, 1920],
    "fps": 24,
    "scenes": [
        {
            "text": "字幕文案",
            "prompt": "AI 生视频的视觉描述",
            "duration": 3.0,
            "duration_sec": 5,
            "bg_color": "#1a1a2e",
            "text_color": "#ffffff",
            "font_size": 60
        }
    ]
}
```

### 2. 生成视频

```bash
# 文字卡片模式（免费）
python builder.py storyboard.json -o output.mp4

# AI 生图模式（需可灵 API Key）
python builder.py storyboard.json -o output.mp4 --api kling

# AI 生视频模式
python builder.py storyboard.json -o output.mp4 --api kling --mode video

# 加背景音乐
python builder.py storyboard.json -o output.mp4 --bgm music.mp3
```

### 3. API 密钥配置

```bash
# 方式 1: 环境变量
export KLING_ACCESS_KEY="your_ak"
export KLING_SECRET_KEY="your_sk"

# 方式 2: 命令行参数
python builder.py storyboard.json -o output.mp4 --api kling --ak xxx --sk yyy
```

### 4. 单独使用 AI 生成器

```bash
# 单张图片
python api_generator.py image --prompt "一只猫" --ak xxx --sk xxx

# 单个视频
python api_generator.py video --prompt "日出云海" --ak xxx --sk xxx

# 批量生成（从分镜脚本）
python api_generator.py batch storyboard.json --ak xxx --sk xxx --mode video
```

## 依赖

- Python 3.8+
- [Pillow](https://python-pillow.org/)：`pip install Pillow`
- [MoviePy](https://zulko.github.io/moviepy/)：`pip install moviepy`

## Prompt 写作要点

每个 scene 的 `prompt` 要详细描述：

- **画面内容**：主体 + 动作 + 场景
- **风格**：写实 / 赛博朋克 / 水墨 / 二次元...
- **氛围**：温馨 / 壮丽 / 神秘 / 活力...
- **光效**：电影级光影 / 柔和自然光 / 逆光轮廓...
- **始终加上**："竖屏9:16，无文字无字幕"

示例：
```
一只白猫坐在窗台上，阳光透过纱帘洒落，室内温馨氛围，
写实风格，电影级光影，柔和的暖色调，竖屏9:16，无文字
```

## 配色参考

| 情绪 | `bg_color` | 适用场景 |
|------|-----------|----------|
| 沉稳 | `#1a1a2e` | 知识科普、思考 |
| 温暖 | `#e07a5f` | 励志、情感 |
| 冷静 | `#3d405b` | 数据分析、干货 |
| 活力 | `#e63946` | 热点、观点 |
| 自然 | `#2a9d8f` | 生活方式、健康 |

## 制作建议

1. 视频模式每个场景 5 秒，3 场景 = 15 秒短视频
2. prompt 写越详细，生成效果越好
3. 前 1-2 秒用最强钩子画面抓住注意力
4. 大场景 / 风景类比人物特写生成更稳定

## 目录结构

```
video-maker/
├── skill.md                  # Claude Code skill 定义
├── README.md                 # 本文件
├── builder.py                # 视频组装引擎（分镜→MP4）
├── api_generator.py          # 可灵 AI 图片/视频生成接口
├── references/
│   ├── patterns.md           # 反模式库
│   ├── known-issues.md       # 已知问题记录
│   └── changelog-archive.json # 变更日志
└── data/                     # 用户数据（不纳入版本控制）
```

## License

MIT
