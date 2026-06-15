# 模式库 — video-maker

> 由 skill-builder-v3 Bootstrap 自动生成 (v1.2)
> 生成时间: 2026-06-13T10:04:40.909098+00:00
> 检测语言: markdown, python
> 复杂度: simple

---

## 核心锚点

| # | 锚点 | 验证方式 |
|---|------|---------|
| A | 通用性 | 同一流程对任意目标对等 —— 不给自身留特殊路径 |
| B | 记录驱动 | 每个修复必须有事件日志 + known-issues 记录 |
| C | 收敛 | 连续 N 轮零发现 = 停止 (注: 零发现 ≠ 零问题) |

---

## 自动匹配的反模式

### 模式 1: hardcoded-numbers

**严重级别:** info
**来源:** bootstrap-auto-matched

**症状:** 文档中硬编码的数字计数

**对策:** 用描述性文本替换数字

**检测方式:** (待 System 1 scanner 实现)

---

### 模式 2: missing-utf8-header

**严重级别:** critical
**来源:** bootstrap-auto-matched

**症状:** Python 脚本缺少 UTF-8 stdout 头

**对策:** 添加 import sys; sys.stdout.reconfigure(encoding='utf-8')

**检测方式:** (待 System 1 scanner 实现)

---

### 模式 3: hardcoded-versions

**严重级别:** warning
**来源:** bootstrap-auto-matched

**症状:** 硬编码版本约束——应从 manifest.json 动态读取

**对策:** 从 manifest.json frontmatter 读取版本约束

**检测方式:** (待 System 1 scanner 实现)

---

### 模式 4: missing-docstring

**严重级别:** info
**来源:** bootstrap-auto-matched

**症状:** Python 脚本缺少模块级 docstring

**对策:** 添加模块用途说明 docstring

**检测方式:** (待 System 1 scanner 实现)

---

### 模式 5: language-drift

**严重级别:** warning
**来源:** bootstrap-default

**症状:** 英文哨兵词检测——可能违反中文一致性

**对策:** 待定义

**检测方式:** (待 System 1 scanner 实现)

---

## 扫描器盲区

以下问题类别当前扫描器无法检测 (诚实声明):
- API 版本不兼容
- 网络/超时/DNS/代理
- 并发/竞态条件
- 配置文件格式漂移
- 依赖冲突
- 权限问题

> 盲区永远存在——诚实承认比假装全覆盖更有价值。