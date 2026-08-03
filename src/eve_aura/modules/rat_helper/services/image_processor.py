# -*- coding: utf-8 -*-
import cv2
import numpy as np

# 灰度值低于此值的像素被视为"黑色"
DEFAULT_BLACK_COLOR_THRESHOLD = 30


def count_black_pixels(image, black_color_threshold=DEFAULT_BLACK_COLOR_THRESHOLD,
                       return_mask=False):
    """统计图像中黑色像素的占比（黑度）。

    Args:
        image: BGR 图像 (numpy ndarray) 或灰度图。
        black_color_threshold: 灰度值低于此阈值视为黑色 (0-255)，默认 30。
        return_mask: 是否返回黑色遮罩图像。

    Returns:
        (black_count, total_pixels, black_ratio%, mask_bgr) 若 return_mask=True，
        否则 (black_count, total_pixels, black_ratio%)。
    """
    if image is None:
        return (0, 0, 0.0, None) if return_mask else (0, 0, 0.0)
    try:
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image

        total_pixels = gray.size
        # 灰度值 < black_color_threshold → 黑色像素
        _, mask = cv2.threshold(gray, black_color_threshold, 255, cv2.THRESH_BINARY_INV)
        black_count = int(np.sum(mask > 0))
        ratio = (black_count / total_pixels) * 100.0 if total_pixels > 0 else 0.0

        if return_mask:
            mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
            return black_count, total_pixels, round(ratio, 2), mask_bgr
        return black_count, total_pixels, round(ratio, 2)

    except Exception as e:
        print(f"黑色像素统计出错: {e}")
        return (0, 0, 0.0, None) if return_mask else (0, 0, 0.0)


# 保留旧函数别名，避免外部引用报错（已废弃）
def count_white_pixels_precise(image, color_threshold=200, return_mask=False):
    """（已废弃）统计白色像素 — 请使用 count_black_pixels。"""
    if image is None:
        return (0, 0, 0.0, None) if return_mask else (0, 0, 0.0)
    try:
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        total_pixels = gray.size
        _, mask = cv2.threshold(gray, color_threshold, 255, cv2.THRESH_BINARY)
        white_count = np.sum(mask > 0)
        percentage = (white_count / total_pixels) * 100 if total_pixels > 0 else 0
        if return_mask:
            mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
            return int(white_count), total_pixels, round(percentage, 2), mask_bgr
        return int(white_count), total_pixels, round(percentage, 2)
    except Exception as e:
        print(f"白色像素统计出错: {e}")
        return (0, 0, 0.0, None) if return_mask else (0, 0, 0.0)
