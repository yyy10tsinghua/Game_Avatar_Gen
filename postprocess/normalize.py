"""帧归一化处理 - 裁剪、缩放、对齐"""
import numpy as np
from PIL import Image
from pathlib import Path
from tqdm import tqdm


def normalize_frame(
    image: Image.Image,
    target_size: tuple[int, int] = (128, 128),
    bottom_margin: int = 4,
    center_horizontal: bool = True,
) -> Image.Image:
    """
    将透明PNG归一化到统一尺寸：
    1. 找到非透明像素的bounding box
    2. 裁剪
    3. 等比缩放到目标尺寸（留底部边距）
    4. 底部对齐（脚着地），水平居中
    
    Args:
        image: RGBA图片
        target_size: 目标画布尺寸 (width, height)
        bottom_margin: 底部边距
        center_horizontal: 是否水平居中
    """
    image = image.convert("RGBA")
    bbox = image.getbbox()

    if bbox is None:
        # 全透明图片，返回空画布
        return Image.new("RGBA", target_size, (0, 0, 0, 0))

    # 裁剪到非透明区域
    cropped = image.crop(bbox)

    # 计算缩放比例 - 需要适配目标尺寸（减去边距）
    available_w = target_size[0]
    available_h = target_size[1] - bottom_margin
    scale = min(available_w / cropped.width, available_h / cropped.height)

    # 等比缩放
    new_w = max(1, int(cropped.width * scale))
    new_h = max(1, int(cropped.height * scale))
    resized = cropped.resize((new_w, new_h), Image.LANCZOS)

    # 创建目标画布
    canvas = Image.new("RGBA", target_size, (0, 0, 0, 0))

    # 计算放置位置
    if center_horizontal:
        x = (target_size[0] - new_w) // 2
    else:
        x = 0

    # 底部对齐
    y = target_size[1] - bottom_margin - new_h

    canvas.paste(resized, (x, y), resized)
    return canvas


def batch_normalize_frames(
    input_dir: Path,
    output_dir: Path,
    target_size: tuple[int, int] = (128, 128),
    bottom_margin: int = 4,
    use_global_bbox: bool = True,
):
    """
    批量归一化帧。
    
    Args:
        input_dir: 输入目录（透明PNG）
        output_dir: 输出目录
        target_size: 目标尺寸
        bottom_margin: 底部边距
        use_global_bbox: 是否使用全局bounding box（推荐，保持帧间比例一致）
    """
    png_files = sorted(input_dir.glob("*.png"))
    if not png_files:
        print(f"  警告: {input_dir} 中没有找到PNG文件")
        return

    if use_global_bbox:
        # 先扫描所有帧，找到全局bounding box
        global_min_x, global_min_y = float("inf"), float("inf")
        global_max_x, global_max_y = 0, 0

        images = []
        for path in png_files:
            img = Image.open(path).convert("RGBA")
            images.append(img)
            bbox = img.getbbox()
            if bbox:
                global_min_x = min(global_min_x, bbox[0])
                global_min_y = min(global_min_y, bbox[1])
                global_max_x = max(global_max_x, bbox[2])
                global_max_y = max(global_max_y, bbox[3])

        # 用全局bbox裁剪所有帧，保证比例一致
        global_w = global_max_x - global_min_x
        global_h = global_max_y - global_min_y

        available_w = target_size[0]
        available_h = target_size[1] - bottom_margin
        global_scale = min(available_w / max(1, global_w), available_h / max(1, global_h))

        for img, path in tqdm(zip(images, png_files), desc="归一化帧", total=len(png_files)):
            bbox = img.getbbox()
            if bbox is None:
                result = Image.new("RGBA", target_size, (0, 0, 0, 0))
            else:
                # 使用全局bbox裁剪
                cropped = img.crop((global_min_x, global_min_y, global_max_x, global_max_y))
                new_w = max(1, int(global_w * global_scale))
                new_h = max(1, int(global_h * global_scale))
                resized = cropped.resize((new_w, new_h), Image.LANCZOS)

                canvas = Image.new("RGBA", target_size, (0, 0, 0, 0))
                x = (target_size[0] - new_w) // 2
                y = target_size[1] - bottom_margin - new_h
                canvas.paste(resized, (x, y), resized)
                result = canvas

            result.save(output_dir / path.name, "PNG")
    else:
        # 独立归一化每帧
        for path in tqdm(png_files, desc="归一化帧"):
            img = Image.open(path).convert("RGBA")
            result = normalize_frame(img, target_size, bottom_margin)
            result.save(output_dir / path.name, "PNG")
