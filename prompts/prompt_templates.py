"""提示词模板 - 核心模块"""

# ============================================================
# 美术风格锚定词
# ============================================================
STYLE_ANCHORS = {
    "pixel_32": "32-bit pixel art, retro game style, clean pixel edges, limited color palette, crisp pixels",
    "pixel_16": "16-bit pixel art, SNES era game style, chunky pixels, nostalgic retro, limited palette",
    "anime": "anime style, cel shaded, clean bold lines, vibrant saturated colors, Japanese animation art",
    "hand_painted": "hand-painted 2D art, painterly style, visible brush strokes, rich detailed colors",
    "vector": "vector art style, clean flat colors, sharp defined edges, minimal shading, modern 2D game",
    "chibi": "chibi style, super deformed, big head small body, cute kawaii proportions, adorable game art",
    "dark_fantasy": "dark fantasy illustration, gothic style, muted desaturated colors, heavy detailed shading",
    "watercolor": "watercolor painting style, soft bleeding edges, artistic color washes, delicate game asset",
}

# ============================================================
# 背景颜色名称映射
# ============================================================
BG_COLOR_NAMES = {
    (0, 255, 0): "bright green",
    (0, 0, 255): "bright blue",
    (255, 0, 255): "bright magenta",
    (0, 0, 0): "pure black",
    (255, 255, 255): "pure white",
}

# ============================================================
# 通用 Negative Prompt
# ============================================================
NEGATIVE_PROMPT_BASE = (
    "multiple characters, extra limbs, deformed anatomy, mutated, "
    "cropped body, partial figure, cut off limbs, missing feet, "
    "text, watermark, signature, logo, username, "
    "complex background, gradient background, patterned background, "
    "3D render, CGI, photograph, photorealistic, "
    "blurry, low quality, jpeg artifacts, low resolution, "
    "different outfit, inconsistent design, "
    "frame, border, margin, UI elements"
)

NEGATIVE_PROMPT_SPRITE = (
    NEGATIVE_PROMPT_BASE + ", "
    "multiple views, turnaround sheet, model sheet, "
    "back view, front view, three-quarter view, "
    "ground shadow, cast shadow on background, "
    "floating, not touching ground"
)


def get_style_anchor(style_key: str) -> str:
    """获取风格锚定词"""
    return STYLE_ANCHORS.get(style_key, STYLE_ANCHORS["pixel_32"])


def get_bg_color_name(rgb: list | tuple) -> str:
    """获取背景颜色的英文名称"""
    return BG_COLOR_NAMES.get(tuple(rgb), f"solid color (RGB {rgb[0]},{rgb[1]},{rgb[2]})")


def format_prompt(template: str, **kwargs) -> str:
    """格式化提示词模板"""
    return template.format(**kwargs).strip()
