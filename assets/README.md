# 视觉测试素材说明（Assets）

为遵守版权规范，本仓库**不内置**任何官方立绘或同人图片文件（已在 `.gitignore` 中排除）。

## 1. 标准测试立绘（任务 02、03、08）

请准备用于对比测试的同一张《东方风神录》东风谷早苗立绘：

- 参考来源：<https://www.stock2007.sakura.ne.jp/edp2016/03/Kotiya%20Sanae.html>
- 保存路径：`assets/sanae_mof.png`（也支持 `.jpg`、`.jpeg`、`.webp`）

> 建议保持图片原始分辨率，不要提前缩放或重压缩，以确保所有被测模型收到的输入完全一致。运行器会自动记录图片尺寸与 SHA-256 校验和。

## 2. 角色识别多图泛化集（任务 03 可选）

为避免模型仅记忆官方立绘，可在 `assets/recognition/` 目录下放入多张不同风格的图片，例如：

- `01_official.png`（官方立绘）
- `02_fanart.png`（同人插画）
- `03_chibi.png`（Q版形象）
- `04_alt_outfit.png`（不同服装版本）

当 `assets/recognition/` 中存在图片时，CLI 运行器会自动对每张图单独发起一次全新会话并取平均分；若该目录为空，则默认回退使用 `assets/sanae_mof.*`。
