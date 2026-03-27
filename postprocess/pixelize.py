"""像素化后处理（可选）- 将高清图转为像素艺术风格"""
import numpy as np
from PIL import Image
from sklearn.cluster import KMeans


def pixelize(
    image: Image.Image,
    pixel_size: int = 4,
    num_colors: int = 16,
    keep_alpha: bool = True,
) -> Image.Image:
    """
    将图片像素化处理。
    
    Args:
        image: 输入RGBA图片
        pixel_size: 像素块大小（合并pixel_size x pixel_size区域为1个像素）
        num_colors: 调色板颜色数
        keep_alpha: 是否保留alpha通道（True时alpha二值化）
    """
    image = image.convert("RGBA")
    w, h = image.size

    # Step 1: 缩小到像素尺寸
    small_w = max(1, w // pixel_size)
    small_h = max(1, h // pixel_size)
    small = image.resize((small_w, small_h), Image.NEAREST)

    # Step 2: 颜色量化（减少调色板）
    data = np.array(small)
    rgb = data[:, :, :3].reshape(-1, 3)
    alpha = data[:, :, 3].reshape(-1)

    # 只对非透明像素做颜色聚类
    opaque_mask = alpha > 128
    if opaque_mask.sum() > num_colors:
        opaque_pixels = rgb[opaque_mask]
        kmeans = KMeans(n_clusters=num_colors, n_init=10, random_state=42)
        kmeans.fit(opaque_pixels)

        # 将所有非透明像素替换为最近的聚类中心颜色
        labels = kmeans.predict(opaque_pixels)
        quantized = kmeans.cluster_centers_[labels].astype(np.uint8)
        rgb[opaque_mask] = quantized

    data[:, :, :3] = rgb.reshape(small_h, small_w, 3)

    # Step 3: Alpha二值化
    if keep_alpha:
        data[:, :, 3] = np.where(data[:, :, 3] > 128, 255, 0).astype(np.uint8)

    result = Image.fromarray(data, "RGBA")

    # Step 4: 放大回原尺寸（最近邻插值保持像素边缘）
    result = result.resize((w, h), Image.NEAREST)

    return result
