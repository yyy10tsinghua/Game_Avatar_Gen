"""背景移除模块 - 支持 rembg / chroma key / 组合"""
import numpy as np
from PIL import Image
from pathlib import Path
from tqdm import tqdm


def remove_background_rembg(image: Image.Image) -> Image.Image:
    """使用rembg移除背景，输出RGBA透明PNG"""
    from rembg import remove
    return remove(image, bgcolor=None)


def remove_background_chroma_key(
    image: Image.Image,
    key_color: tuple[int, int, int] = (0, 255, 0),
    threshold: float = 80.0,
    edge_blur: int = 1,
) -> Image.Image:
    """
    Chroma Key (色度键) 移除纯色背景。
    
    Args:
        image: 输入图片
        key_color: 要移除的背景颜色 (R, G, B)
        threshold: 颜色距离阈值，越大容忍度越高
        edge_blur: 边缘模糊像素数，用于抗锯齿
    """
    data = np.array(image.convert("RGBA"), dtype=np.float64)
    r, g, b = key_color

    # 计算每个像素到key_color的欧氏距离
    distances = np.sqrt(
        (data[:, :, 0] - r) ** 2
        + (data[:, :, 1] - g) ** 2
        + (data[:, :, 2] - b) ** 2
    )

    # 距离小于阈值的像素设为透明
    alpha = np.where(distances < threshold, 0, 255).astype(np.uint8)

    # 可选：边缘平滑
    if edge_blur > 0:
        from PIL import ImageFilter
        alpha_img = Image.fromarray(alpha, mode="L")
        alpha_img = alpha_img.filter(ImageFilter.GaussianBlur(radius=edge_blur))
        alpha = np.array(alpha_img)

    data[:, :, 3] = alpha
    return Image.fromarray(data.astype(np.uint8), mode="RGBA")


def remove_background_combined(
    image: Image.Image,
    key_color: tuple[int, int, int] = (0, 255, 0),
    threshold: float = 80.0,
) -> Image.Image:
    """
    组合方法：先用chroma key粗抠，再用rembg精修。
    适用于生成时指定了纯色背景的图片。
    """
    # Step 1: Chroma key粗抠
    chroma_result = remove_background_chroma_key(image, key_color, threshold, edge_blur=0)

    # Step 2: rembg精修
    rembg_result = remove_background_rembg(image)

    # Step 3: 取两者alpha的交集（都认为透明的像素才透明）
    chroma_alpha = np.array(chroma_result)[:, :, 3]
    rembg_alpha = np.array(rembg_result)[:, :, 3]

    # 使用rembg的RGB结果（通常边缘过渡更好）+ 组合alpha
    result = np.array(rembg_result)
    # 两种方法的alpha取较小值（更保守地保留前景）
    combined_alpha = np.minimum(
        np.maximum(chroma_alpha, rembg_alpha),  # 至少一种方法认为是前景
        np.where((chroma_alpha > 128) & (rembg_alpha > 128), 255,  # 两种都认为是前景→完全不透明
                 np.maximum(chroma_alpha, rembg_alpha))  # 否则取较大值
    )
    result[:, :, 3] = combined_alpha

    return Image.fromarray(result, mode="RGBA")


def batch_remove_background(
    input_dir: Path,
    output_dir: Path,
    bg_color: list[int] = None,
    method: str = "rembg",
):
    """
    批量移除背景。
    
    Args:
        input_dir: 输入图片目录
        output_dir: 输出目录
        bg_color: 背景颜色 [R, G, B]
        method: "rembg", "chroma_key", 或 "combined"
    """
    if bg_color is None:
        bg_color = [0, 255, 0]
    key_color = tuple(bg_color)

    png_files = sorted(input_dir.glob("*.png"))
    if not png_files:
        print(f"  警告: {input_dir} 中没有找到PNG文件")
        return

    for path in tqdm(png_files, desc="移除背景"):
        image = Image.open(path).convert("RGBA")

        if method == "rembg":
            result = remove_background_rembg(image)
        elif method == "chroma_key":
            result = remove_background_chroma_key(image, key_color)
        elif method == "combined":
            result = remove_background_combined(image, key_color)
        else:
            raise ValueError(f"不支持的方法: {method}")

        output_path = output_dir / path.name
        result.save(output_path, "PNG")
