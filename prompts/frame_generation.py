"""逐帧生成阶段的提示词构建"""
from .prompt_templates import (
    get_style_anchor,
    get_bg_color_name,
    NEGATIVE_PROMPT_SPRITE,
)

# ============================================================
# 各动作类型每帧的动作描述
# ============================================================

ANIMATION_FRAME_DESCRIPTIONS = {
    "idle": [
        "standing idle, relaxed stance, slight upright position, breathing in, weight centered",
        "standing idle, relaxed stance, very slight shoulder rise, holding breath, natural pose",
        "standing idle, relaxed stance, slight downward shift, breathing out slowly, settled weight",
        "standing idle, relaxed stance, neutral resting position, breath cycle reset, calm",
    ],
    "walk": [
        "walking forward, left foot stepping forward, right arm swinging forward, mid-stride contact position",
        "walking forward, weight shifting to left foot, body rising slightly, passing position",
        "walking forward, right foot stepping forward, left arm swinging forward, opposite mid-stride",
        "walking forward, weight shifting to right foot, body rising slightly, opposite passing position",
        "walking forward, left foot pushing off ground, right foot lifting, rear push-off position",
        "walking forward, right foot pushing off ground, left foot lifting, alternate push-off position",
    ],
    "run": [
        "running fast, left leg extended far forward, right arm pumping forward, aggressive dynamic sprint",
        "running fast, left foot striking ground, body leaning forward sharply, ground contact impact",
        "running fast, right leg driving off ground, left leg lifting high, powerful propulsion phase",
        "running fast, both feet off ground, body suspended in air, flight phase, fully airborne",
        "running fast, right leg reaching far forward, left arm pumping forward, opposite dynamic sprint",
        "running fast, right foot striking ground, forward lean, opposite ground contact impact",
    ],
    "attack": [
        "attack windup, weapon raised behind head, body coiled and tensed, preparation power stance",
        "attack mid-swing, weapon sweeping forward in arc, body uncoiling and rotating, strike in motion",
        "attack impact, weapon fully extended forward, lunging body, maximum reach strike moment",
        "attack recovery, pulling weapon back smoothly, body returning to balanced neutral stance",
    ],
    "jump": [
        "jump preparation, crouching down deeply, knees bent, arms pulled back, coiling energy",
        "jumping upward, legs pushing and extending, arms thrusting up, rising off ground rapidly",
        "jump apex, fully airborne at peak height, legs slightly tucked, arms spread for balance",
        "descending from jump, legs extending downward, arms adjusting, preparing for landing impact",
        "landing from jump, knees bending to absorb impact, feet touching ground, cushioned landing",
    ],
    "hurt": [
        "taking damage impact, body jolting backward sharply, face grimacing in pain, hit reaction",
        "recoiling from hit, upper body leaning far back, arms flailing outward, staggering backward",
        "recovering from hit, straightening up slowly, regaining balance, returning to ready stance",
    ],
    "die": [
        "death start, knees buckling inward, beginning to collapse, losing all balance and strength",
        "death falling, body tilting sideways at 45 degrees, arms going completely limp, mid-fall",
        "death impact, body hitting ground hard, nearly horizontal, impact with floor moment",
        "death final, lying flat on ground, completely horizontal, motionless and defeated, still pose",
    ],
}

# 特效类动画的帧描述
EFFECT_FRAME_DESCRIPTIONS = {
    "collapse": [
        "structure intact, slight cracks appearing on surface, dust starting to form, initial stress",
        "cracks widening significantly, small pieces of debris beginning to fall, structure shaking",
        "upper section breaking apart, large chunks falling, heavy dust cloud forming, breaking point",
        "major structural failure, walls crumbling inward, massive debris cascade, dust everywhere",
        "building mostly collapsed, large rubble pile forming, dust billowing outward, settling debris",
        "rubble settling on ground, dust cloud expanding and thinning, final pieces falling into place",
        "aftermath, rubble pile with dust slowly clearing, structure completely destroyed and settled",
        "final state, still rubble pile, thin dust haze remaining, complete destruction scene",
    ],
    "explosion": [
        "explosion start, bright flash point at center, initial ignition moment, spark of energy",
        "fireball expanding rapidly, intense orange-red flames radiating outward, debris scattering",
        "maximum explosion size, large fireball with bright center, flying debris everywhere, peak blast",
        "explosion dissipating, flames fading to smoke, ember trails, debris arc falling outward",
        "smoke and ember phase, dark smoke cloud remaining, scattered glowing embers, cooling aftermath",
        "final smoke wisps, thin smoke trails fading away, last embers dying out, aftermath clearing",
    ],
}


def build_frame_prompts(config: dict, animation: str) -> list[tuple[str, str]]:
    """
    为指定动画的所有帧构建 (prompt, negative_prompt) 列表。
    
    Returns:
        List of (prompt, negative_prompt) tuples, one per frame
    """
    char = config["character"]
    style = get_style_anchor(char.get("art_style", "pixel_32"))
    bg_color = get_bg_color_name(config.get("background_color", [0, 255, 0]))
    description = char["description"]

    # 获取动画配置
    anim_cfg = config.get("animations", {}).get(animation, {})
    num_frames = anim_cfg.get("frames", 6)
    override_desc = anim_cfg.get("description_override")

    # 获取帧描述列表
    all_descriptions = {**ANIMATION_FRAME_DESCRIPTIONS, **EFFECT_FRAME_DESCRIPTIONS}
    frame_descs = all_descriptions.get(animation, [])

    # 如果配置的帧数与预定义不同，截断或重复
    if frame_descs:
        while len(frame_descs) < num_frames:
            frame_descs = frame_descs + frame_descs
        frame_descs = frame_descs[:num_frames]
    else:
        # 没有预定义描述时，使用override或通用描述
        base_desc = override_desc or f"{animation} animation"
        frame_descs = [f"{base_desc}, frame {i+1} of {num_frames}" for i in range(num_frames)]

    # 判断是角色还是特效
    is_effect = animation in EFFECT_FRAME_DESCRIPTIONS

    prompts = []
    for frame_desc in frame_descs:
        if is_effect:
            prompt = _build_effect_frame_prompt(
                style=style,
                description=description,
                action=frame_desc,
                bg_color=bg_color,
                override_desc=override_desc,
            )
        else:
            prompt = _build_character_frame_prompt(
                style=style,
                description=description,
                action=frame_desc,
                bg_color=bg_color,
            )
        prompts.append((prompt, NEGATIVE_PROMPT_SPRITE))

    return prompts


def _build_character_frame_prompt(
    style: str, description: str, action: str, bg_color: str
) -> str:
    """构建角色动作帧的prompt"""
    return (
        f"{style} game sprite, {description}, "
        f"{action}, "
        f"side view facing right, full body visible, feet touching ground line, "
        f"single character only, centered in frame, "
        f"solid {bg_color} background, clean edges, no cast shadow on background, "
        f"2D game sprite asset, consistent character design, same outfit and proportions, "
        f"professional quality game animation frame"
    )


def _build_effect_frame_prompt(
    style: str, description: str, action: str, bg_color: str,
    override_desc: str | None = None,
) -> str:
    """构建特效帧的prompt"""
    effect_desc = override_desc or action
    return (
        f"{style} 2D game visual effect, {description}, "
        f"{action}, "
        f"side view, "
        f"solid {bg_color} background, "
        f"game VFX sprite asset, animation frame, "
        f"dramatic dynamic effect, professional quality game asset"
    )
