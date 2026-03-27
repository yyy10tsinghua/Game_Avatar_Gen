"""角色设计阶段的提示词生成"""
from .prompt_templates import get_style_anchor, get_bg_color_name, NEGATIVE_PROMPT_BASE


def build_character_design_prompt(config: dict) -> tuple[str, str]:
    """
    构建角色参考图的Prompt和Negative Prompt。
    
    Returns:
        (prompt, negative_prompt)
    """
    char = config["character"]
    style = get_style_anchor(char.get("art_style", "pixel_32"))
    bg_color = get_bg_color_name(config.get("background_color", [0, 255, 0]))
    description = char["description"]

    prompt = (
        f"{style} character design, {description}, "
        f"side view, profile facing right, full body, standing pose, "
        f"single character only, centered in frame, "
        f"solid {bg_color} background, clean sharp edges, no shadow on background, "
        f"high quality, detailed, professional game character asset, "
        f"2D game character sprite, consistent proportions, "
        f"clear silhouette, well-defined features"
    )

    negative = (
        f"{NEGATIVE_PROMPT_BASE}, "
        f"action pose, dynamic pose, walking, running, "
        f"multiple views, turnaround, "
        f"ground shadow, cast shadow"
    )

    return prompt, negative
