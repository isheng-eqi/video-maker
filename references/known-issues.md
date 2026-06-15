# 已知问题与修复 — video-maker

> 格式：`<!-- @ttl version_added="X.Y" last_referenced_iso="YYYY-MM-DD" reference_count="0" -->`

<!-- @ttl version_added="1.0" last_referenced_iso="2026-06-13" reference_count="0" -->
### [2026-06-13] 免疫系统初始化
- **环境：** auto-detected
- **文件类型：** markdown, python
- **复杂度：** simple (4 文件)
- **现象：** 新 skill——免疫系统由 skill-builder-v3 Bootstrap 自动初始化
- **初始化内容：**
  - patterns.md (5 个初始模式)
  - known-issues.md (本文件)
  - manifest.json immune_system_status
  - (后续迭代将自动扩展检测规则)
- **验证：** `python engine/system1/scanner.py video-maker` 应正常返回
