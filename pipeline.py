"""
SpriteForge - AI 2D Game Sprite Animation Asset Generator
主Pipeline入口
"""
import os
import sys
import json
import math
import click
import yaml
from pathlib import Path
from typing import Optional

# 添加项目根目录到path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))


@click.group()
def cli():
    """SpriteForge - AI 2D游戏Sprite动画素材生成工具"""
    pass


@cli.command()
@click.option("--config", "-c", required=True, help="角色配置文件路径 (YAML)")
@click.option("--output", "-o", default="output", help="输出目录")
@click.option("--backend", "-b", default="comfyui", type=click.Choice(["comfyui", "replicate"]),
              help="图片生成后端")
def design(config, output, backend):
    """Phase 1: 生成角色参考设计图"""
    cfg = _load_config(config)
    output_dir = Path(output) / cfg["character"]["name"] / "reference"
    output_dir.mkdir(parents=True, exist_ok=True)

    from prompts.character_design import build_character_design_prompt
    from generators import create_generator

    prompt, negative = build_character_design_prompt(cfg)
    click.echo(f"生成角色参考图...")
    click.echo(f"Prompt: {prompt[:100]}...")

    generator = create_generator(backend, cfg.get("backend_config", {}))
    images = generator.generate(
        prompt=prompt,
        negative_prompt=negative,
        width=cfg.get("resolution", {}).get("generation", 1024),
        height=cfg.get("resolution", {}).get("generation", 1024),
        num_images=cfg.get("design", {}).get("candidates", 3),
        seed=cfg.get("seed", 42),
    )

    for i, img in enumerate(images):
        path = output_dir / f"reference_{i:02d}.png"
        img.save(path)
        click.echo(f"  保存: {path}")

    click.echo(f"角色参考图生成完成，请从 {output_dir} 中选择最佳参考图")


@cli.command()
@click.option("--config", "-c", required=True, help="角色配置文件路径 (YAML)")
@click.option("--animation", "-a", required=True, help="动画类型 (walk/run/attack/idle/jump/hurt/die)")
@click.option("--reference", "-r", required=True, help="角色参考图路径")
@click.option("--output", "-o", default="output", help="输出目录")
@click.option("--backend", "-b", default="comfyui", type=click.Choice(["comfyui", "replicate"]),
              help="图片生成后端")
@click.option("--skip-bg-removal", is_flag=True, help="跳过背景移除步骤")
@click.option("--skip-normalize", is_flag=True, help="跳过帧归一化步骤")
def generate(config, animation, reference, output, backend, skip_bg_removal, skip_normalize):
    """Phase 2-5: 生成完整动画Sprite Sheet"""
    cfg = _load_config(config)
    char_name = cfg["character"]["name"]

    base_dir = Path(output) / char_name / animation
    raw_dir = base_dir / "01_raw"
    transparent_dir = base_dir / "02_transparent"
    normalized_dir = base_dir / "03_normalized"
    final_dir = base_dir / "04_final"

    for d in [raw_dir, transparent_dir, normalized_dir, final_dir]:
        d.mkdir(parents=True, exist_ok=True)

    # --- Phase 3: 逐帧生成 ---
    click.echo(f"\n=== Phase 3: 逐帧生成 [{animation}] ===")
    from prompts.frame_generation import build_frame_prompts
    from generators import create_generator

    frame_prompts = build_frame_prompts(cfg, animation)
    generator = create_generator(backend, cfg.get("backend_config", {}))

    click.echo(f"共 {len(frame_prompts)} 帧")
    raw_frames = []
    for i, (prompt, negative) in enumerate(frame_prompts):
        click.echo(f"  生成帧 {i+1}/{len(frame_prompts)}...")
        images = generator.generate(
            prompt=prompt,
            negative_prompt=negative,
            width=cfg.get("resolution", {}).get("generation", 1024),
            height=cfg.get("resolution", {}).get("generation", 1024),
            num_images=1,
            seed=cfg.get("seed", 42) + i,
            reference_image=reference,
        )
        path = raw_dir / f"frame_{i:03d}.png"
        images[0].save(path)
        raw_frames.append(path)
        click.echo(f"    保存: {path}")

    # --- Phase 4: 后处理 ---
    from PIL import Image

    # 4a: 背景移除
    if not skip_bg_removal:
        click.echo(f"\n=== Phase 4a: 背景移除 ===")
        from postprocess.remove_bg import batch_remove_background
        batch_remove_background(
            input_dir=raw_dir,
            output_dir=transparent_dir,
            bg_color=cfg.get("background_color", [0, 255, 0]),
            method=cfg.get("bg_removal_method", "rembg"),
        )
    else:
        # 直接复制
        import shutil
        for f in raw_dir.glob("*.png"):
            shutil.copy2(f, transparent_dir / f.name)

    # 4b: 帧归一化
    if not skip_normalize:
        click.echo(f"\n=== Phase 4b: 帧归一化 ===")
        from postprocess.normalize import batch_normalize_frames
        target_size = cfg.get("resolution", {}).get("sprite", [128, 128])
        batch_normalize_frames(
            input_dir=transparent_dir,
            output_dir=normalized_dir,
            target_size=tuple(target_size),
            bottom_margin=cfg.get("bottom_margin", 4),
        )
    else:
        import shutil
        for f in transparent_dir.glob("*.png"):
            shutil.copy2(f, normalized_dir / f.name)

    # --- Phase 5: Sprite Sheet 组装 ---
    click.echo(f"\n=== Phase 5: Sprite Sheet 组装 ===")
    from assembly.sheet_builder import build_sprite_sheet_from_dir

    sheet_path = final_dir / f"{char_name}_{animation}_spritesheet.png"
    meta_path = final_dir / f"{char_name}_{animation}_spritesheet.json"

    anim_cfg = _get_animation_config(cfg, animation)
    sheet, metadata = build_sprite_sheet_from_dir(
        input_dir=normalized_dir,
        cols=anim_cfg.get("sheet_cols", 8),
        padding=cfg.get("sheet_padding", 0),
        animation_name=animation,
        fps=anim_cfg.get("fps", 10),
        loop=anim_cfg.get("loop", True),
    )

    sheet.save(sheet_path)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    click.echo(f"\n✓ Sprite Sheet: {sheet_path}")
    click.echo(f"✓ 元数据: {meta_path}")
    click.echo(f"✓ 完成! 共 {len(metadata['frames'])} 帧")


@cli.command()
@click.option("--input", "-i", "input_dir", required=True, help="输入帧目录")
@click.option("--output", "-o", required=True, help="输出目录")
@click.option("--method", "-m", default="rembg", type=click.Choice(["rembg", "chroma_key", "combined"]),
              help="背景移除方法")
@click.option("--bg-color", default="0,255,0", help="背景颜色 R,G,B (用于chroma_key)")
def remove_bg(input_dir, output, method, bg_color):
    """独立工具: 批量背景移除"""
    from postprocess.remove_bg import batch_remove_background
    bg = [int(x) for x in bg_color.split(",")]
    Path(output).mkdir(parents=True, exist_ok=True)
    batch_remove_background(
        input_dir=Path(input_dir),
        output_dir=Path(output),
        bg_color=bg,
        method=method,
    )
    click.echo("背景移除完成")


@cli.command()
@click.option("--input", "-i", "input_dir", required=True, help="输入帧目录(透明PNG)")
@click.option("--output", "-o", required=True, help="输出sprite sheet路径")
@click.option("--cols", default=8, help="每行帧数")
@click.option("--name", default="animation", help="动画名称")
@click.option("--fps", default=10, help="动画FPS")
def assemble(input_dir, output, cols, name, fps):
    """独立工具: 组装Sprite Sheet"""
    from assembly.sheet_builder import build_sprite_sheet_from_dir

    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    sheet, metadata = build_sprite_sheet_from_dir(
        input_dir=Path(input_dir),
        cols=cols,
        animation_name=name,
        fps=fps,
    )
    sheet.save(output_path)

    meta_path = output_path.with_suffix(".json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    click.echo(f"Sprite Sheet: {output_path}")
    click.echo(f"元数据: {meta_path}")


def _load_config(config_path: str) -> dict:
    """加载YAML配置文件"""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _get_animation_config(cfg: dict, animation: str) -> dict:
    """获取特定动画的配置"""
    animations = cfg.get("animations", {})
    return animations.get(animation, {
        "frames": 6,
        "fps": 10,
        "loop": True,
        "sheet_cols": 8,
    })


if __name__ == "__main__":
    cli()
