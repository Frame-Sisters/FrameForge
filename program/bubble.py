"""Finds a speech bubble that crop.py left at the edge of a picture; the tagger misses many of those.

Looks for a plain white or black patch at the border of the picture with a round outline. Bubbles made of
many short strokes are not found this way; captions.json lists the pictures where one was seen.
"""
from __future__ import annotations

import cv2
import numpy as np

SIDE = 384  # long side of the picture that is looked at


def has_bubble(image):
    scale = SIDE / max(image.shape[:2])
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    height, width = image.shape[:2]
    for plain in (image.min(2) >= 244, image.max(2) <= 10):
        number, labels, boxes, _ = cv2.connectedComponentsWithStats(plain.astype(np.uint8), connectivity=4)
        for i in range(1, number):
            x, y, w, h, area = boxes[i]
            if not 0.12 * width <= w < 0.93 * width or not 5 <= h < 0.7 * height or area < 0.004 * height * width:
                continue
            if y > 1 and x > 1 and y + h < height - 1 and x + w < width - 1:
                continue
            patch = (labels[y:y + h, x:x + w] == i).astype(np.uint8)
            outline = max(cv2.findContours(patch, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
            size = cv2.contourArea(outline)
            bulge = size / max(cv2.contourArea(cv2.convexHull(outline)), 1)  # 1 without any dent
            filled = size / ((w - 1) * (h - 1))  # a box fills it all, an ellipse 0.79, a triangle half
            if bulge > 0.95 and 0.5 < filled < 0.93:
                return True
    return False
