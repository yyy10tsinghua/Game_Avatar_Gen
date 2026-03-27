"""
OpenPose 骨骼定义 
用于生成ControlNet所需的姿势参考图
"""
import json
from PIL import Image, ImageDraw


# OpenPose 18-keypoint 骨骼连接定义
# 关节索引: 0=Nose, 1=Neck, 2=RShoulder, 3=RElbow, 4=RWrist,
#           5=LShoulder, 6=LElbow, 7=LWrist, 8=RHip, 9=RKnee,
#           10=RAnkle, 11=LHip, 12=LKnee, 13=LAnkle,
#           14=REye, 15=LEye, 16=REar, 17=LEar
SKELETON_CONNECTIONS = [
    (0, 1),   # Nose → Neck
    (1, 2),   # Neck → RShoulder
    (2, 3),   # RShoulder → RElbow
    (3, 4),   # RElbow → RWrist
    (1, 5),   # Neck → LShoulder
    (5, 6),   # LShoulder → LElbow
    (6, 7),   # LElbow → LWrist
    (1, 8),   # Neck → RHip
    (8, 9),   # RHip → RKnee
    (9, 10),  # RKnee → RAnkle
    (1, 11),  # Neck → LHip
    (11, 12), # LHip → LKnee
    (12, 13), # LKnee → LAnkle
    (0, 14),  # Nose → REye
    (0, 15),  # Nose → LEye
    (14, 16), # REye → REar
    (15, 17), # LEye → LEar
]

# 骨骼颜色（OpenPose标准配色）
LIMB_COLORS = [
    (255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0),
    (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85),
    (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255),
    (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255),
    (255, 0, 170), (255, 0, 85),
]


def render_skeleton(
    keypoints: list[tuple[float, float] | None],
    width: int = 512,
    height: int = 512,
    line_width: int = 4,
    point_radius: int = 6,
) -> Image.Image:
    """
    将关节点列表渲染为OpenPose风格的骨骼图。
    
    Args:
        keypoints: 18个关节点的(x, y)坐标列表（归一化到0-1），None表示不可见
        width: 输出图片宽度
        height: 输出图片高度
        line_width: 骨骼线宽
        point_radius: 关节点半径
    
    Returns:
        黑底骨骼图 (RGB)
    """
    canvas = Image.new("RGB", (width, height), (0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # 将归一化坐标转为像素坐标  
    pixel_kps = []
    for kp in keypoints:
        if kp is not None:
            px = int(kp[0] * width)
            py = int(kp[1] * height)
            pixel_kps.append((px, py))
        else:
            pixel_kps.append(None)

    # 画骨骼连线
    for i, (start, end) in enumerate(SKELETON_CONNECTIONS):
        if pixel_kps[start] is not None and pixel_kps[end] is not None:
            color = LIMB_COLORS[i % len(LIMB_COLORS)]
            draw.line(
                [pixel_kps[start], pixel_kps[end]],
                fill=color,
                width=line_width,
            )

    # 画关节点
    for i, kp in enumerate(pixel_kps):
        if kp is not None:
            color = LIMB_COLORS[i % len(LIMB_COLORS)]
            x, y = kp
            draw.ellipse(
                [x - point_radius, y - point_radius, x + point_radius, y + point_radius],
                fill=color,
            )

    return canvas


def save_pose_image(keypoints: list, output_path: str, size: int = 512):
    """保存骨骼图到文件"""
    img = render_skeleton(keypoints, size, size)
    img.save(output_path)


def load_pose_json(json_path: str) -> list:
    """从JSON文件加载关节点"""
    with open(json_path, "r") as f:
        data = json.load(f)
    return data.get("keypoints", data)
