"""图片生成器基类"""
from abc import ABC, abstractmethod
from PIL import Image
from typing import Optional


class BaseGenerator(ABC):
    """所有图片生成器后端的基类"""

    def __init__(self, config: dict):
        self.config = config

    @abstractmethod
    def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 1024,
        height: int = 1024,
        num_images: int = 1,
        seed: int = 42,
        reference_image: Optional[str] = None,
        pose_image: Optional[str] = None,
    ) -> list[Image.Image]:
        """
        生成图片。

        Args:
            prompt: 正提示词
            negative_prompt: 负提示词
            width: 图片宽度
            height: 图片高度
            num_images: 生成数量
            seed: 随机种子
            reference_image: 角色参考图路径(用于IP-Adapter)
            pose_image: 姿势骨骼图路径(用于ControlNet)
        
        Returns:
            生成的PIL Image列表
        """
        pass
