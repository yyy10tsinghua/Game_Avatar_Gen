# SpriteForge - AI 2D横版游戏Sprite动画素材生成工具

## 核心问题与解决方案

### 问题
当前AI图片生成工具（DALL·E、Stable Diffusion、Flux等）都**不能直接输出透明通道PNG**，
也无法保证多帧之间角色的**一致性**，因此无法直接用于游戏sprite动画素材生产。

### 解决方案：多阶段Pipeline

```
┌─────────────┐    ┌──────────────┐    ┌──────────────┐    ┌────────────┐    ┌────────────┐
│ Phase 1     │    │ Phase 2      │    │ Phase 3      │    │ Phase 4    │    │ Phase 5    │
│ 角色设计    │───▶│ 姿势骨骼准备 │───▶│ 逐帧生成     │───▶│ 后处理     │───▶│ 组装输出   │
│ Character   │    │ Pose Skeleton│    │ Frame Gen    │    │ PostProc   │    │ Assembly   │
│ Design      │    │ Preparation  │    │ (API+Control)│    │ (rembg等)  │    │ SpriteSheet│
└─────────────┘    └──────────────┘    └──────────────┘    └────────────┘    └────────────┘
```

## 技术栈

| 组件 | 工具 | 用途 |
|------|------|------|
| 图片生成 | Stable Diffusion XL / Flux (via ComfyUI API 或 Replicate API) | 生成每一帧图片 |
| 角色一致性 | IP-Adapter / Reference-Only | 保持角色跨帧一致 |
| 姿势控制 | ControlNet-OpenPose | 精确控制每帧的身体姿势 |
| 背景移除 | rembg (U2-Net/ISNet) | 移除背景，输出透明PNG |
| 精细抠图 | SAM2 (Segment Anything Model 2) | 复杂边缘的精细分割（可选） |
| 图片处理 | Pillow | 裁剪、对齐、颜色校正 |
| Sprite组装 | Pillow + 自定义代码 | 生成Sprite Sheet + 元数据 |
| 像素化（可选）| 自定义代码 | 将高清图转为像素风格 |

## 快速开始

```bash
cd sprite_forge
pip install -r requirements.txt

# 1. 生成角色参考图（需要配置API）
python pipeline.py design --config configs/samurai.yaml

# 2. 生成行走动画
python pipeline.py generate --config configs/samurai.yaml --animation walk

# 3. 单独运行背景移除
python tools/remove_bg.py --input frames/ --output transparent/

# 4. 单独组装sprite sheet
python tools/assemble_sheet.py --input transparent/ --output spritesheet.png --cols 8
```

## 目录结构

```
sprite_forge/
├── README.md
├── requirements.txt
├── pipeline.py              # 主Pipeline入口
├── configs/                 # 角色和动画配置
│   ├── samurai.yaml         # 武士示例配置
│   └── castle.yaml          # 城堡崩塌示例配置
├── prompts/                 # 提示词模板
│   ├── character_design.py  # 角色设计提示词
│   ├── frame_generation.py  # 帧生成提示词
│   └── prompt_templates.py  # 通用提示词工具
├── generators/              # 图片生成器适配
│   ├── base.py              # 基类
│   ├── comfyui_gen.py       # ComfyUI API适配
│   └── replicate_gen.py     # Replicate API适配
├── pose/                    # 姿势控制
│   ├── skeleton.py          # 骨骼定义
│   └── animation_poses.py   # 预定义动画姿势序列
├── postprocess/             # 后处理
│   ├── remove_bg.py         # 背景移除
│   ├── normalize.py         # 尺寸/颜色归一化
│   └── pixelize.py          # 像素化（可选）
├── assembly/                # Sprite Sheet组装
│   └── sheet_builder.py     # 组装器
├── tools/                   # 独立工具脚本
│   ├── remove_bg.py         # 批量背景移除
│   └── assemble_sheet.py    # 批量组装
└── output/                  # 输出目录
```

## 详细设计文档

见 [DESIGN.md](DESIGN.md)
