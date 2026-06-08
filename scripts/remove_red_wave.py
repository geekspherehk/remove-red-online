#!/usr/bin/env python3
"""
remove_red_wave.py — 去除 Word 截图中红色波浪线（语法/拼写检查下划线）

用法:
  python3 remove_red_wave.py input.png output.png
  
批量处理:
  python3 remove_red_wave.py input_folder/ output_folder/

调试模式:
  python3 remove_red_wave.py input.png output.png --debug

可选参数:
  --strength 1.0    检测强度 (0.5=保守, 1.0=默认, 1.5=激进, 2.0=非常激进)
  --debug           保存中间调试图片

原理:
  1. 转 HSV 色彩空间检测红色区域
  2. 连通组件分析 + 紧凑度计算（perimeter²/area）
  3. 紧凑度 > 35 的锯齿形红色结构 → 波浪线，其余保留
  4. 用 inpaint（Telea 算法）基于周围像素自然修补
"""

import sys
import os

# Force system Python's site-packages
sys.path = [
    p for p in sys.path
    if 'whisper-env' not in p
]

import cv2
import numpy as np


def remove_red_wave(img, strength=1.0, debug=False):
    """
    去除红色波浪线的主函数
    
    Args:
        img: cv2 图像 (BGR)
        strength: 检测强度 (1.0=默认, >1=更敏感, <1=更保守)
        debug: 是否保存中间结果
    
    Returns:
        处理后的图像 (BGR)
    """
    h, w = img.shape[:2]
    
    # ============================================================
    # 1. HSV 色彩空间检测红色区域
    # ============================================================
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    
    # 红色在 HSV 中分布在两个区间（色相环绕 0°/180°）
    h_range = int(10 * strength)
    
    # 区间1: 红-橙红 (H 0~10)
    # Word 波浪线的典型 HSV: H≈0, S≈255, V≈255（纯正红色）
    lower_red1 = np.array([0, int(40 * strength), int(30 * strength)])
    upper_red1 = np.array([h_range, 255, 255])
    
    # 区间2: 紫红-红 (H 160~180)
    lower_red2 = np.array([180 - h_range, int(40 * strength), int(30 * strength)])
    upper_red2 = np.array([179, 255, 255])
    
    mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
    mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
    
    red_mask = cv2.bitwise_or(mask1, mask2)
    
    if debug:
        cv2.imwrite("debug_01_red_mask_raw.png", red_mask)
    
    # ============================================================
    # 2. 连通组件分析 — 按面积和形状过滤
    # ============================================================
    # 注意：不做形态学去噪！波浪线只有1-2像素宽，开运算会把它腐蚀掉
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(
        red_mask, connectivity=8
    )
    
    filtered_mask = np.zeros_like(red_mask)
    
    # 面积阈值：根据图片尺寸动态调整
    # 波浪线的面积与图片分辨率相关
    img_area = h * w
    max_area = max(int(400 * strength), int(img_area * 0.002))  # 至少占总面积0.2%
    min_area = 1
    
    for i in range(1, num_labels):
        area = stats[i, cv2.CC_STAT_AREA]
        x, y, bw, bh = (stats[i, j] for j in range(4))
        
        is_wave = False
        
        if min_area <= area <= max_area:
            # 关键区分特征：计算"紧凑度"(perimeter²/area)
            # 波浪线是细长/锯齿结构 → 紧凑度低（周长远大于面积）
            # 方块/实心文字 → 紧凑度高
            # 用轮廓周长估算
            component_mask = (labels == i).astype(np.uint8) * 255
            contours, _ = cv2.findContours(component_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                perimeter = cv2.arcLength(contours[0], closed=True)
                compactness = (perimeter * perimeter) / area if area > 0 else 0
                
                # 波浪线是锯齿结构 → 紧凑度极高 (> 35)
                # 红色文字字母 → 紧凑度中等 (< 35)
                # 红色方块/印章 → 紧凑度低 (~ 16-20)
                if compactness > 35:
                    is_wave = True
                
                # 极小噪点排除
                if area < min_area:
                    is_wave = False
        
        if is_wave:
            filtered_mask[labels == i] = 255
    
    if debug:
        cv2.imwrite("debug_03_filtered_mask.png", filtered_mask)
        highlight = img.copy()
        highlight[filtered_mask == 255] = [0, 255, 255]
        cv2.imwrite("debug_03_highlight.png", highlight)
    
    # ============================================================
    # 4. 修补：用周围相邻像素填充（inpaint / 取周围均值）
    # ============================================================
    result = img.copy()
    # 先膨胀一下mask，保证覆盖到波浪线边界
    kernel = np.ones((3, 3), np.uint8)
    inpaint_mask = cv2.dilate(filtered_mask, kernel, iterations=1)
    # 用Telea算法基于周围像素自然修复
    result = cv2.inpaint(result, inpaint_mask, inpaintRadius=3, flags=cv2.INPAINT_TELEA)
    
    if debug:
        cv2.imwrite("debug_04_result.png", result)
    
    return result


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="去除 Word 截图中的红色波浪线（语法检查下划线）"
    )
    parser.add_argument("input", help="输入图片路径 或 文件夹")
    parser.add_argument("output", help="输出图片路径 或 文件夹")
    parser.add_argument("--strength", type=float, default=1.0,
                        help="检测强度 (0.5=保守, 1.0=默认, 1.5=激进, 2.0=非常激进)")
    parser.add_argument("--debug", action="store_true",
                        help="保存中间调试结果图片")
    
    args = parser.parse_args()
    
    # ---- 判断是单文件还是批量模式 ----
    if os.path.isdir(args.input):
        # 批量模式
        os.makedirs(args.output, exist_ok=True)
        extensions = ('.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.webp')
        files = sorted([
            f for f in os.listdir(args.input)
            if f.lower().endswith(extensions)
        ])
        
        if not files:
            print(f"在 '{args.input}' 中未找到图片文件")
            sys.exit(1)
        
        print(f"批量处理 {len(files)} 个文件 ...")
        for idx, fname in enumerate(files, 1):
            in_path = os.path.join(args.input, fname)
            out_path = os.path.join(args.output, fname)
            img = cv2.imread(in_path)
            if img is None:
                print(f"  [{idx}/{len(files)}] 跳过: {fname} (无法读取)")
                continue
            result = remove_red_wave(img, strength=args.strength, debug=False)
            cv2.imwrite(out_path, result)
            print(f"  [{idx}/{len(files)}] ✓ {fname} ({img.shape[1]}x{img.shape[0]})")
        print("批量处理完成！")
    
    else:
        # 单文件模式
        if not os.path.exists(args.input):
            print(f"错误: 找不到输入文件 '{args.input}'")
            sys.exit(1)
        
        img = cv2.imread(args.input)
        if img is None:
            print(f"错误: 无法读取图片 '{args.input}'")
            sys.exit(1)
        
        print(f"处理: {args.input} ({img.shape[1]}x{img.shape[0]})")
        print(f"强度: {args.strength}")
        
        result = remove_red_wave(img, strength=args.strength, debug=args.debug)
        cv2.imwrite(args.output, result)
        print(f"输出: {args.output}")
        print("完成！")


if __name__ == "__main__":
    main()
