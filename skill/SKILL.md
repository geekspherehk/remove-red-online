---
name: remove-red-underline
description: 去除 Word/文档截图中红色波浪线（语法/拼写检查下划线），保留其他所有内容
category: image-processing
version: 1.0.0
author: ava
tags: [word, screenshot, red-underline, wave-line, image-processing, ocr-prep]
---

# Remove Red Underline (去除红色波浪线)

去除 Word 或文档截图中由语法/拼写检查产生的红色波浪下划线，保留图片中其他所有内容（包括红色文字、印章、标记等）。

## 原理

1. **HSV 色彩空间检测** — 红色波浪线在 HSV 空间集中在 H≈0/S≈255/V≈255 区间
2. **连通组件分析** — 将所有红色区域分组计算紧凑度 (perimeter²/area)
3. **紧凑度筛选** — 波浪线是锯齿形结构，紧凑度极高（> 35）；而红色文字/标记形状紧凑（< 35），自动区分
4. **白色填充** — 对白底文档直接用白色修补擦除区域

## 安装依赖

```bash
# Debian/Ubuntu
sudo apt-get install -y python3-opencv python3-pil
```

## 使用方法

```bash
# 单文件处理
/usr/bin/python3 /root/remove_red_wave.py input.png output.png

# 批量处理文件夹内所有图片
/usr/bin/python3 /root/remove_red_wave.py input_folder/ output_folder/

# 调整检测强度（默认1.0）
/usr/bin/python3 /root/remove_red_wave.py input.png output.png --strength 1.5

# 调试模式（保存中间结果图片）
/usr/bin/python3 /root/remove_red_wave.py input.png output.png --debug
```

## 参数说明

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--strength` | 1.0 | 检测强度。0.5=保守，1.0=默认，1.5=激进，2.0=非常激进 |
| `--debug` | false | 保存中间调试图片（红色检测、过滤、高亮等） |

## 支持格式

- 输入: PNG, JPG, JPEG, BMP, TIFF, WebP
- 输出: PNG（推荐，无损）或与原图同格式

## 已知局限

- 如果图片有非白色的复杂背景，白色填充可能留下痕迹（后续可改进用 inpaint）
- 极少数情况下紧凑度低于 35 的短波浪段可能漏检（增大 `--strength` 解决）
- 对 JPEG 压缩严重的图片，红色扩散可能导致较大面积被检测，已内置动态面积阈值

## 验证效果

```bash
# 处理后对比 OCR 结果
tesseract original.png /tmp/before -l chi_sim+eng
tesseract cleaned.png /tmp/after -l chi_sim+eng
diff /tmp/before.txt /tmp/after.txt
```
