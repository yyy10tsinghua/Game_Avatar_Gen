# SpriteForge 详细设计文档

## 一、整体架构与方案分析

### 1.1 为什么不能直接用AI生成sprite？

| 问题 | 说明 |
|------|------|
| 无透明通道 | 所有主流生成模型输出RGB图片（白色/彩色背景），无Alpha通道 |
| 角色不一致 | 每次生成的角色外观（比例、颜色、细节）会有差异 |
| 姿势不可控 | 纯文本prompt无法精确控制角色关节角度 |
| 尺寸不统一 | 每帧角色大小和位置不固定，无法直接拼接 |
| 风格漂移 | 多次生成之间画风可能有细微变化 |

### 1.2 方案对比

#### 方案A：SD + ControlNet + IP-Adapter（⭐推荐）
```
角色参考图 ──┐
             ├──▶ Stable Diffusion ──▶ 每帧原图 ──▶ rembg ──▶ 透明PNG ──▶ Sprite Sheet
OpenPose骨骼 ─┘    (IP-Adapter)        (ControlNet)
```
- **优点**：角色一致性最好，姿势控制精确，完全开源可自部署
- **缺点**：需要GPU，配置较复杂
- **适用**：正式生产流程

#### 方案B：云API（Replicate/Stability AI）+ rembg
```
prompt + 参考图 ──▶ 云API ──▶ 原图 ──▶ rembg ──▶ 透明PNG ──▶ Sprite Sheet
```
- **优点**：无需本地GPU，API调用简单
- **缺点**：一致性控制有限，API成本
- **适用**：快速原型验证

#### 方案C：视频生成 + 帧提取
```
prompt ──▶ 视频生成(SVD/Kling) ──▶ 逐帧提取 ──▶ rembg ──▶ 透明PNG ──▶ Sprite Sheet
```
- **优点**：动画自然流畅
- **缺点**：帧数/循环控制困难，角色可能变形
- **适用**：特效动画（如城堡崩塌）

#### 方案D：Sprite Sheet直接生成
```
prompt(要求输出sprite sheet) ──▶ AI生成 ──▶ 切割各帧 ──▶ rembg ──▶ Sprite Sheet
```
- **优点**：一次生成多帧
- **缺点**：帧间过渡粗糙，可靠性低
- **适用**：低精度需求的快速预览

### 1.3 推荐方案：A+C混合

- **角色动作类**（行走、奔跑、攻击等循环动画）→ 使用方案A（逐帧精确控制）
- **场景特效类**（城堡崩塌、爆炸、烟雾等）→ 使用方案C（视频生成更自然）

---

## 二、Pipeline各阶段详解

### 2.1 Phase 1：角色设计（Character Design）

**目的**：生成一张高质量的角色参考图（Character Reference Sheet），作为后续所有帧的一致性锚点。

**最佳实践**：
1. 生成角色的**侧面全身图**（side view, full body）
2. 使用**纯色背景**（solid green/blue background）
3. 明确指定**美术风格**（pixel art / anime / hand-painted 等）
4. 生成后由人工确认/微调，作为固定参考

**关键提示词模板（角色参考图）**：
```
# 通用角色参考图Prompt模板
{art_style} character design sheet, {character_description},
side view, full body, T-pose or standing pose,
single character only, centered composition,
solid {bg_color} background, clean edges, no shadow on background,
high quality, detailed, professional game asset,
2D game character, {additional_style_tags}

# Negative Prompt
multiple characters, cropped, partial body, text, watermark,
complex background, gradient background, shadow on ground,
3D render, photograph, blurry, low quality
```

**示例 - 武士角色**：
```
pixel art character design sheet, Japanese samurai warrior
wearing traditional red and black armor with katana sword,
side view facing right, full body, standing pose,
single character only, centered composition,
solid bright green background, clean edges, no shadow on background,
high quality, detailed, professional game asset,
2D game character, 32-bit pixel art style, clean pixel edges

Negative: multiple characters, cropped, partial body, text,
watermark, complex background, 3D, photo, blurry
```

### 2.2 Phase 2：动画姿势准备（Pose Preparation）

**目的**：为每个动画帧准备精确的OpenPose骨骼图。

**动画序列定义**：

| 动画 | 帧数 | 是否循环 | 说明 |
|---|---|---|---|
| idle (待机) | 4-6 | 循环 | 轻微呼吸起伏 |
| walk (行走) | 6-8 | 循环 | 标准行走循环 |
| run (奔跑) | 6-8 | 循环 | 快速跑步循环 |
| attack (攻击) | 4-8 | 单次 | 挥剑/出拳 |
| jump (跳跃) | 3-5 | 单次 | 起跳-滞空-落地 |
| hurt (受伤) | 2-3 | 单次 | 后仰-恢复 |
| die (倒地) | 4-6 | 单次 | 倒地动画 |
| cast (施法) | 4-6 | 单次 | 释放技能 |

**骨骼生成方式**：
1. **预制骨骼库**：提供常见动作的标准OpenPose骨骼JSON（本项目内置）
2. **参考视频提取**：从真人/动画参考视频中用OpenPose提取骨骼
3. **手动编辑**：使用骨骼编辑器（如PoseMyArt）创建自定义姿势

### 2.3 Phase 3：逐帧生成（Frame Generation）

**核心技术栈**：
- **Stable Diffusion XL** 或 **Flux** 作为基础生成模型
- **IP-Adapter**：输入Phase 1的角色参考图，保持角色外观一致
- **ControlNet-OpenPose**：输入Phase 2的骨骼图，控制精确姿势
- **ControlNet-Canny/Lineart**（可选）：额外的轮廓控制

**关键生成参数**：
```yaml
# 推荐生成参数
model: stable-diffusion-xl-base-1.0  # 或 flux-dev
resolution: 1024x1024  # 生成分辨率（后续会裁剪缩放）
steps: 30-40
cfg_scale: 7.0
sampler: DPM++ 2M Karras

# IP-Adapter 参数
ip_adapter_scale: 0.7  # 0.6-0.8之间，太高会过拟合，太低角色不一致

# ControlNet-OpenPose 参数
controlnet_scale: 0.8  # 0.7-0.9之间，控制姿势精确度
```

**逐帧生成Prompt模板**：
```
# 每帧使用相同的角色描述 + 不同的动作描述
{art_style} game sprite, {character_description},
{action_description},  # <-- 每帧变化的部分
side view facing right, full body visible, feet touching ground,
single character, centered in frame,
solid {bg_color} background, clean edges, no cast shadow,
2D game asset, {additional_style_tags},
consistent character design, same outfit and proportions

# Negative Prompt（所有帧统一）
multiple characters, extra limbs, deformed, cropped body,
partial figure, text, watermark, complex background,
gradient background, 3D render, photograph, blurry,
different outfit, inconsistent design
```

**各动作帧的 `action_description` 模板**：

```python
WALK_CYCLE = [
    "walking, left foot forward, right arm forward, mid-stride position 1",
    "walking, legs together passing position, upright stance, transition frame",
    "walking, right foot forward, left arm forward, mid-stride position 2",
    "walking, legs together passing position, slight lean, transition frame",
    "walking, left foot planted, right foot lifting, push-off position",
    "walking, right foot planted, left foot lifting, push-off position",
]

RUN_CYCLE = [
    "running fast, left leg extended far forward, right arm pumping forward, dynamic pose",
    "running fast, left foot contact with ground, body leaning forward, impact frame",
    "running fast, right leg pushing off ground, left leg lifting, propulsion frame",
    "running fast, both feet off ground, aerial phase, suspended mid-air",
    "running fast, right leg extended far forward, left arm pumping forward, dynamic pose",
    "running fast, right foot contact with ground, body leaning forward, impact frame",
]

ATTACK_SWORD = [
    "sword attack windup, katana raised behind head, body coiled, preparation stance",
    "sword attack mid-swing, katana sweeping forward horizontally, body rotating",
    "sword attack follow-through, katana extended fully forward, lunging pose",
    "sword attack recovery, pulling katana back, returning to neutral stance",
]

IDLE_BREATHING = [
    "standing idle, relaxed pose, slight upright position, breathing in",
    "standing idle, relaxed pose, very slight shoulder raise, breath held",
    "standing idle, relaxed pose, slight downward shift, breathing out",
    "standing idle, relaxed pose, neutral position, breath cycle reset",
]

JUMP = [
    "jumping, crouching down, knees bent, preparing to leap",
    "jumping, legs extending, pushing off ground, rising upward",
    "jumping, fully airborne, legs tucked slightly, peak of jump",
    "jumping, descending, legs extending downward, preparing to land",
    "jumping, landing impact, knees bending to absorb, touching ground",
]

HURT = [
    "taking damage, body jolting backward, face grimacing, impact reaction",
    "recoiling from hit, upper body leaning back, arms flailing, stagger",
    "recovering from hit, straightening up, returning to neutral stance",
]

DIE = [
    "collapsing, knees buckling, beginning to fall, losing balance",
    "falling, body tilting sideways at 45 degrees, arms going limp",
    "hitting ground, body mostly horizontal, impact with floor",
    "lying on ground, fully horizontal, motionless, defeated pose",
]
```

### 2.4 Phase 4：后处理（Post-Processing）

#### 4.1 背景移除（最关键步骤）

**方案优先级**：

1. **rembg（推荐首选）**
   - 轻量、快速、效果好
   - 支持多种模型：`u2net`, `u2net_human_seg`, `isnet-general-use`
   - 对纯色背景效果极佳
   ```python
   from rembg import remove
   from PIL import Image
   
   input_img = Image.open("frame_01.png")
   output_img = remove(input_img, bgcolor=None)  # None = 透明背景
   output_img.save("frame_01_transparent.png")
   ```

2. **Chroma Key（纯色背景时最可靠）**
   - 如果生成时指定了solid green background，可以用色度键抠图
   - 精确控制阈值，不受AI模型能力限制
   ```python
   def chroma_key(image, key_color=(0, 255, 0), threshold=80):
       """绿幕抠图"""
       data = np.array(image.convert('RGBA'))
       r, g, b = key_color
       distances = np.sqrt(
           (data[:,:,0].astype(float) - r)**2 +
           (data[:,:,1].astype(float) - g)**2 +
           (data[:,:,2].astype(float) - b)**2
       )
       data[:,:,3] = np.where(distances < threshold, 0, 255)
       return Image.fromarray(data)
   ```

3. **SAM2（复杂场景备选）**
   - 对复杂边缘（发丝、透明装饰）效果更好
   - 但速度较慢，依赖较重

**推荐策略**：双重保险
```
生成时指定 solid green background
         ↓
    Chroma Key 初步抠图
         ↓
    rembg 精修边缘
         ↓
    透明PNG输出
```

#### 4.2 帧归一化

所有帧必须统一：
- **画布尺寸**：统一为目标尺寸（如 128x128, 256x256）
- **角色位置**：居中对齐，脚部底线统一
- **角色缩放**：包围盒归一化，保持一致比例

```python
def normalize_frame(image, target_size=(256, 256), bottom_margin=8):
    """
    将透明PNG归一化：
    1. 找到非透明像素的bounding box
    2. 按比例缩放到目标尺寸
    3. 底部对齐（脚着地）
    """
    bbox = image.getbbox()  # 获取非透明区域边界
    cropped = image.crop(bbox)
    
    # 等比缩放，留底部边距
    available_h = target_size[1] - bottom_margin
    scale = min(target_size[0] / cropped.width, available_h / cropped.height)
    new_w = int(cropped.width * scale)
    new_h = int(cropped.height * scale)
    resized = cropped.resize((new_w, new_h), Image.LANCZOS)
    
    # 放置到画布，底部对齐，水平居中
    canvas = Image.new('RGBA', target_size, (0, 0, 0, 0))
    x = (target_size[0] - new_w) // 2
    y = target_size[1] - bottom_margin - new_h
    canvas.paste(resized, (x, y))
    return canvas
```

#### 4.3 颜色一致性校正（可选）

不同帧之间可能有色温差异，可以用直方图匹配进行校正：
```python
from skimage.exposure import match_histograms

def color_match(frame, reference):
    """将frame的颜色分布匹配到reference"""
    matched = match_histograms(np.array(frame), np.array(reference), channel_axis=2)
    return Image.fromarray(matched.astype(np.uint8))
```

### 2.5 Phase 5：Sprite Sheet组装

**输出格式**：
1. **Sprite Sheet PNG**：所有帧排列在一张大图中
2. **元数据JSON**：记录每帧的位置、尺寸、动画信息

```python
def build_sprite_sheet(frames, cols=8, padding=0):
    """
    将帧列表组装为sprite sheet
    frames: list of PIL.Image (RGBA)
    cols: 每行帧数
    """
    if not frames:
        return None, {}
    
    frame_w, frame_h = frames[0].size
    rows = math.ceil(len(frames) / cols)
    
    sheet_w = cols * (frame_w + padding)
    sheet_h = rows * (frame_h + padding)
    sheet = Image.new('RGBA', (sheet_w, sheet_h), (0, 0, 0, 0))
    
    metadata = {"frames": [], "frame_size": {"w": frame_w, "h": frame_h}}
    
    for i, frame in enumerate(frames):
        col = i % cols
        row = i // cols
        x = col * (frame_w + padding)
        y = row * (frame_h + padding)
        sheet.paste(frame, (x, y))
        metadata["frames"].append({
            "index": i,
            "x": x, "y": y,
            "w": frame_w, "h": frame_h
        })
    
    return sheet, metadata
```

**元数据JSON示例**：
```json
{
  "image": "samurai_spritesheet.png",
  "frame_size": {"w": 128, "h": 128},
  "animations": {
    "walk": {
      "frames": [0, 1, 2, 3, 4, 5],
      "fps": 10,
      "loop": true
    },
    "attack": {
      "frames": [6, 7, 8, 9],
      "fps": 12,
      "loop": false
    }
  },
  "frames": [
    {"index": 0, "x": 0, "y": 0, "w": 128, "h": 128},
    {"index": 1, "x": 128, "y": 0, "w": 128, "h": 128}
  ]
}
```

---

## 三、场景特效素材（城堡崩塌等）的方案

场景特效与角色sprite不同，推荐使用**视频生成 + 帧提取**方案：

### 3.1 Pipeline

```
场景描述prompt ──▶ 视频生成API ──▶ 视频 ──▶ 逐帧提取 ──▶ rembg ──▶ 特效sprite动画
                  (SVD/Kling/       (ffmpeg)
                   Runway/Pika)
```

### 3.2 特效类提示词模板

```
# 城堡崩塌
2D game animation, side view, medieval stone castle collapsing and crumbling,
large debris and rocks falling, dust clouds rising,
{art_style} style, solid black background,
game visual effect asset, loop-friendly animation

# 爆炸特效
2D game explosion effect, expanding fireball with smoke,
side view, orange and red flames, debris particles,
{art_style} style, solid black background,
game VFX sprite, transparent-friendly

# 技能特效（能量波）
2D game energy blast effect, glowing blue-white projectile,
horizontal energy wave, particle trail,
side view, solid black background,
game VFX sprite, magic spell visual effect
```

注意：特效类素材通常使用**黑色背景**（而非绿色），因为：
- 特效本身可能包含绿色（如毒雾）
- 黑色背景的特效可以用 Additive Blending（加法混合）直接在游戏中使用
- 也可以设定黑色为透明色进行抠图

---

## 四、提示词工程核心原则

### 4.1 关键约束词（必须包含）

| 约束 | 提示词 | 作用 |
|------|--------|------|
| 单角色 | `single character only` | 防止生成多个角色 |
| 全身 | `full body visible, feet visible` | 防止截断 |
| 侧面 | `side view, profile view, facing right` | 统一视角 |
| 纯色背景 | `solid {color} background` | 便于抠图 |
| 无阴影 | `no cast shadow, no ground shadow` | 防止地面阴影干扰抠图 |
| 2D风格 | `2D game sprite, game asset` | 锚定输出风格 |
| 一致性 | `consistent character design` | 提示AI保持一致 |

### 4.2 各艺术风格的风格锚定词

```python
STYLE_ANCHORS = {
    "pixel_32": "32-bit pixel art, retro game style, clean pixel edges, limited color palette",
    "pixel_16": "16-bit pixel art, SNES era style, chunky pixels, nostalgic retro game",
    "anime": "anime style, cel shaded, clean lines, vibrant colors, Japanese animation style",
    "hand_painted": "hand-painted 2D art, painterly style, visible brush strokes, rich colors",
    "vector": "vector art style, clean flat colors, sharp edges, minimal shading, modern 2D game",
    "chibi": "chibi style, super deformed, big head small body, cute proportions, kawaii game art",
    "dark_fantasy": "dark fantasy illustration, gothic style, muted colors, detailed shading, grim atmosphere",
    "watercolor": "watercolor painting style, soft edges, color bleeding, artistic game asset",
}
```

### 4.3 Seed与批次控制

- 对同一动画的所有帧使用**相同seed**（增加一致性）
- 每帧使用不同的subseed或微调（增加帧间变化）
- 建议每个姿势生成**3-5张候选**，人工挑选最佳帧

---

## 五、开发工作量评估

### 5.1 核心开发任务

| 任务 | 优先级 | 说明 |
|------|--------|------|
| ComfyUI API对接 | P0 | 调用本地SD+ControlNet+IP-Adapter |
| Replicate API对接 | P0 | 云端API备选方案 |
| rembg集成 | P0 | 背景移除 |
| 帧归一化处理 | P0 | 裁剪、缩放、对齐 |
| Sprite Sheet组装 | P0 | 拼图 + JSON元数据 |
| OpenPose骨骼库 | P1 | 预制常用动作骨骼 |
| 配置文件系统 | P1 | YAML配置角色和动画 |
| CLI命令行界面 | P1 | 方便批量操作 |
| 颜色一致性校正 | P2 | 直方图匹配 |
| 像素化后处理 | P2 | 高清图转像素风 |
| Web UI界面 | P3 | 可视化操作（Gradio） |
| 预览动画播放 | P3 | 实时预览生成效果 |

### 5.2 所需外部服务

**方案A（本地部署）**：
- 一台配备 NVIDIA GPU (8GB+ VRAM) 的机器
- ComfyUI + SDXL + ControlNet + IP-Adapter
- 完全免费，但需初始配置

**方案B（云API）**：
- Replicate 账号（按调用次数付费，约 $0.01-0.05/帧）
- 或 Stability AI API 账号
- 无需GPU，开箱即用

---

## 六、使用ComfyUI的完整工作流

### 6.1 安装清单

```bash
# ComfyUI
git clone https://github.com/comfyanonymous/ComfyUI.git
cd ComfyUI
pip install -r requirements.txt

# 必要的自定义节点
cd custom_nodes
git clone https://github.com/cubiq/ComfyUI_IPAdapter_plus.git
git clone https://github.com/Fannovel16/comfyui_controlnet_aux.git

# 必要的模型
# - SDXL base model → models/checkpoints/
# - IP-Adapter SDXL model → models/ipadapter/
# - ControlNet OpenPose SDXL → models/controlnet/

# 启动ComfyUI API
python main.py --listen --port 8188
```

### 6.2 API调用流程

```python
import requests
import json

COMFYUI_URL = "http://localhost:8188"

def generate_frame(character_ref_path, pose_image_path, prompt, negative_prompt, seed=42):
    """通过ComfyUI API生成一帧"""
    
    # 1. 上传参考图和pose图
    ref_name = upload_image(character_ref_path)
    pose_name = upload_image(pose_image_path)
    
    # 2. 构建ComfyUI workflow JSON（包含IP-Adapter + ControlNet节点）
    workflow = build_workflow(
        checkpoint="sd_xl_base_1.0.safetensors",
        prompt=prompt,
        negative_prompt=negative_prompt,
        ip_adapter_image=ref_name,
        controlnet_image=pose_name,
        ip_adapter_weight=0.7,
        controlnet_weight=0.8,
        seed=seed,
        width=1024,
        height=1024,
        steps=35,
        cfg=7.0
    )
    
    # 3. 提交任务
    resp = requests.post(f"{COMFYUI_URL}/prompt", json={"prompt": workflow})
    prompt_id = resp.json()["prompt_id"]
    
    # 4. 等待结果
    result = wait_for_result(prompt_id)
    return result

def upload_image(image_path):
    """上传图片到ComfyUI"""
    with open(image_path, 'rb') as f:
        resp = requests.post(
            f"{COMFYUI_URL}/upload/image",
            files={"image": f}
        )
    return resp.json()["name"]
```

---

## 七、常见问题与解决方案

### Q1: 角色帧间差异太大怎么办？

**解决方案**：
1. 提高 IP-Adapter 权重（0.7 → 0.85），但不要超过0.9
2. 使用更详细的角色描述（具体到颜色、材质、装饰）
3. 固定 seed 值
4. 生成后用颜色直方图匹配进行校正
5. 人工筛选最一致的帧

### Q2: rembg抠图边缘不干净？

**解决方案**：
1. 生成时使用高对比度纯色背景（亮绿色 #00FF00）
2. 先用 chroma key 粗抠，再用 rembg 精修
3. 对边缘做1-2像素的 alpha 平滑（anti-aliasing）
4. 如果是像素风格，抠图后做二值化alpha（去除半透明像素）

### Q3: 像素风sprite如何保持像素级完美？

**解决方案**：
1. 生成时用高分辨率（1024x1024）
2. 生成后用最近邻插值缩小到目标像素尺寸（如64x64）
3. 应用颜色调色板限制（k-means聚类到N种颜色）
4. 或者直接使用专门的像素艺术LoRA模型

### Q4: 如何生成可循环的动画？

**关键**：首帧和末帧必须姿势接近
- 行走循环：6帧，第1帧=第4帧的镜像翻转
- 待机循环：4帧，第1帧≈第4帧
- 在pose骨骼定义时就确保首尾相似

---

## 八、总结

### 最小可行产品(MVP)需要开发的模块

1. **图片生成API适配器**（ComfyUI或Replicate二选一）
2. **提示词模板引擎**（本文档中的模板已提供）
3. **rembg背景移除 + chroma key备选**
4. **帧归一化处理**（裁剪、缩放、对齐）
5. **Sprite Sheet组装 + JSON元数据**

这5个模块加起来，核心代码量约 **1000-1500行Python**，可以在1-2周内完成MVP。
