"""Replicate API 图片生成器"""
import os
import io
import requests
from PIL import Image
from typing import Optional

from .base import BaseGenerator


class ReplicateGenerator(BaseGenerator):
    """通过Replicate云API生成图片"""

    def __init__(self, config: dict):
        super().__init__(config)
        self.model = config.get("model", "stability-ai/sdxl:latest")
        self.api_token = os.environ.get("REPLICATE_API_TOKEN", "")
        if not self.api_token:
            raise ValueError(
                "需要设置环境变量 REPLICATE_API_TOKEN。"
                "请在 https://replicate.com 注册并获取API Token。"
            )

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
        try:
            import replicate
        except ImportError:
            raise ImportError("请安装 replicate 库: pip install replicate")

        results = []
        for i in range(num_images):
            input_params = {
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "width": width,
                "height": height,
                "num_outputs": 1,
                "seed": seed + i,
            }

            # Replicate对参考图的支持取决于具体模型
            if reference_image:
                input_params["image"] = open(reference_image, "rb")

            output = replicate.run(self.model, input=input_params)

            # output通常是URL列表
            if isinstance(output, list):
                for url in output:
                    image = self._download_from_url(str(url))
                    if image:
                        results.append(image)
            elif hasattr(output, '__iter__'):
                for item in output:
                    image = self._download_from_url(str(item))
                    if image:
                        results.append(image)

        return results

    def _download_from_url(self, url: str) -> Optional[Image.Image]:
        """从URL下载图片"""
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        return Image.open(io.BytesIO(resp.content))
