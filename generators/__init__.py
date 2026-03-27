"""图片生成器工厂"""
from .base import BaseGenerator


def create_generator(backend: str, config: dict) -> BaseGenerator:
    """
    创建图片生成器实例。
    
    Args:
        backend: "comfyui" 或 "replicate"
        config: backend_config 中对应后端的配置字典
    """
    backend_config = config.get(backend, {})

    if backend == "comfyui":
        from .comfyui_gen import ComfyUIGenerator
        return ComfyUIGenerator(backend_config)
    elif backend == "replicate":
        from .replicate_gen import ReplicateGenerator
        return ReplicateGenerator(backend_config)
    else:
        raise ValueError(f"不支持的后端: {backend}")
