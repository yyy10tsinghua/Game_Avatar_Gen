"""Sprite Sheet 组装器"""
import json
import math
from PIL import Image
from pathlib import Path


def build_sprite_sheet(
    frames: list[Image.Image],
    cols: int = 8,
    padding: int = 0,
) -> tuple[Image.Image, dict]:
    """
    将帧列表组装为Sprite Sheet。
    
    Args:
        frames: RGBA图片列表
        cols: 每行帧数
        padding: 帧间距(像素)
    
    Returns:
        (sprite_sheet_image, metadata_dict)
    """
    if not frames:
        raise ValueError("帧列表为空")

    frame_w, frame_h = frames[0].size
    rows = math.ceil(len(frames) / cols)

    sheet_w = cols * frame_w + (cols - 1) * padding
    sheet_h = rows * frame_h + (rows - 1) * padding
    sheet = Image.new("RGBA", (sheet_w, sheet_h), (0, 0, 0, 0))

    frame_metadata = []
    for i, frame in enumerate(frames):
        col = i % cols
        row = i // cols
        x = col * (frame_w + padding)
        y = row * (frame_h + padding)
        sheet.paste(frame, (x, y), frame)
        frame_metadata.append({
            "index": i,
            "x": x,
            "y": y,
            "w": frame_w,
            "h": frame_h,
        })

    metadata = {
        "frame_size": {"w": frame_w, "h": frame_h},
        "sheet_size": {"w": sheet_w, "h": sheet_h},
        "total_frames": len(frames),
        "columns": cols,
        "rows": rows,
        "padding": padding,
        "frames": frame_metadata,
    }

    return sheet, metadata


def build_sprite_sheet_from_dir(
    input_dir: Path,
    cols: int = 8,
    padding: int = 0,
    animation_name: str = "animation",
    fps: int = 10,
    loop: bool = True,
) -> tuple[Image.Image, dict]:
    """
    从目录加载帧并组装Sprite Sheet。
    
    Args:
        input_dir: 包含PNG帧的目录
        cols: 每行帧数
        padding: 帧间距
        animation_name: 动画名称
        fps: 动画帧率
        loop: 是否循环
    
    Returns:
        (sprite_sheet_image, metadata_dict)
    """
    png_files = sorted(input_dir.glob("*.png"))
    if not png_files:
        raise ValueError(f"目录 {input_dir} 中没有找到PNG文件")

    frames = [Image.open(f).convert("RGBA") for f in png_files]
    sheet, metadata = build_sprite_sheet(frames, cols, padding)

    # 添加动画信息
    metadata["animations"] = {
        animation_name: {
            "frames": list(range(len(frames))),
            "fps": fps,
            "loop": loop,
            "frame_count": len(frames),
        }
    }

    return sheet, metadata


def build_multi_animation_sheet(
    animation_dirs: dict[str, dict],
    cols: int = 8,
    padding: int = 0,
) -> tuple[Image.Image, dict]:
    """
    将多个动画合并到一张Sprite Sheet中。
    
    Args:
        animation_dirs: {
            "walk": {"dir": Path, "fps": 10, "loop": True},
            "run": {"dir": Path, "fps": 12, "loop": True},
            ...
        }
        cols: 每行帧数
        padding: 帧间距
    """
    all_frames = []
    animations = {}
    frame_offset = 0

    for anim_name, anim_config in animation_dirs.items():
        anim_dir = anim_config["dir"]
        png_files = sorted(Path(anim_dir).glob("*.png"))
        frames = [Image.open(f).convert("RGBA") for f in png_files]

        animations[anim_name] = {
            "frames": list(range(frame_offset, frame_offset + len(frames))),
            "fps": anim_config.get("fps", 10),
            "loop": anim_config.get("loop", True),
            "frame_count": len(frames),
        }

        all_frames.extend(frames)
        frame_offset += len(frames)

    sheet, metadata = build_sprite_sheet(all_frames, cols, padding)
    metadata["animations"] = animations

    return sheet, metadata
