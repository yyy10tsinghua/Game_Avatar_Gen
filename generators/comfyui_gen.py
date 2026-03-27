"""ComfyUI API 图片生成器"""
import io
import json
import time
import uuid
import requests
from PIL import Image
from pathlib import Path
from typing import Optional

from .base import BaseGenerator


class ComfyUIGenerator(BaseGenerator):
    """通过ComfyUI HTTP API生成图片"""

    def __init__(self, config: dict):
        super().__init__(config)
        self.base_url = config.get("url", "http://localhost:8188")
        self.checkpoint = config.get("checkpoint", "sd_xl_base_1.0.safetensors")
        self.ip_adapter_model = config.get("ip_adapter_model", "")
        self.controlnet_model = config.get("controlnet_model", "")
        self.ip_adapter_weight = config.get("ip_adapter_weight", 0.7)
        self.controlnet_weight = config.get("controlnet_weight", 0.8)
        self.steps = config.get("steps", 35)
        self.cfg_scale = config.get("cfg_scale", 7.0)
        self.sampler = config.get("sampler", "dpmpp_2m")
        self.scheduler = config.get("scheduler", "karras")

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
        results = []
        for i in range(num_images):
            current_seed = seed + i
            # 上传参考图（如果有）
            ref_name = None
            if reference_image and self.ip_adapter_model:
                ref_name = self._upload_image(reference_image)

            # 上传姿势图（如果有）
            pose_name = None
            if pose_image and self.controlnet_model:
                pose_name = self._upload_image(pose_image)

            # 构建Workflow
            workflow = self._build_workflow(
                prompt=prompt,
                negative_prompt=negative_prompt,
                width=width,
                height=height,
                seed=current_seed,
                ref_image=ref_name,
                pose_image=pose_name,
            )

            # 提交并等待
            image = self._execute_workflow(workflow)
            if image:
                results.append(image)

        return results

    def _upload_image(self, image_path: str) -> str:
        """上传图片到ComfyUI，返回文件名"""
        path = Path(image_path)
        with open(path, "rb") as f:
            resp = requests.post(
                f"{self.base_url}/upload/image",
                files={"image": (path.name, f, "image/png")},
                data={"overwrite": "true"},
            )
            resp.raise_for_status()
        return resp.json()["name"]

    def _build_workflow(
        self,
        prompt: str,
        negative_prompt: str,
        width: int,
        height: int,
        seed: int,
        ref_image: Optional[str] = None,
        pose_image: Optional[str] = None,
    ) -> dict:
        """
        构建ComfyUI workflow JSON。
        这是一个基础workflow，包含:
        - CheckpointLoader → KSampler → VAEDecode → SaveImage
        - 可选: IP-Adapter节点
        - 可选: ControlNet节点
        
        注意：实际使用时，建议在ComfyUI中设计好workflow并导出API JSON，
        然后在此基础上动态替换prompt/seed/图片等参数。
        """
        workflow = {}
        node_id = 1

        # --- 1. Checkpoint Loader ---
        ckpt_id = str(node_id)
        workflow[ckpt_id] = {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": self.checkpoint},
        }
        node_id += 1

        # --- 2. CLIP Text Encode (Positive) ---
        pos_id = str(node_id)
        workflow[pos_id] = {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": prompt,
                "clip": [ckpt_id, 1],
            },
        }
        node_id += 1

        # --- 3. CLIP Text Encode (Negative) ---
        neg_id = str(node_id)
        workflow[neg_id] = {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": negative_prompt,
                "clip": [ckpt_id, 1],
            },
        }
        node_id += 1

        # --- 4. Empty Latent Image ---
        latent_id = str(node_id)
        workflow[latent_id] = {
            "class_type": "EmptyLatentImage",
            "inputs": {
                "width": width,
                "height": height,
                "batch_size": 1,
            },
        }
        node_id += 1

        # 追踪当前model和conditioning输出
        model_output = [ckpt_id, 0]
        pos_output = [pos_id, 0]
        neg_output = [neg_id, 0]
        latent_output = [latent_id, 0]

        # --- 可选: IP-Adapter ---
        if ref_image and self.ip_adapter_model:
            # Load Image
            load_ref_id = str(node_id)
            workflow[load_ref_id] = {
                "class_type": "LoadImage",
                "inputs": {"image": ref_image},
            }
            node_id += 1

            # IP-Adapter Apply
            ipa_id = str(node_id)
            workflow[ipa_id] = {
                "class_type": "IPAdapterApply",
                "inputs": {
                    "ipadapter": self.ip_adapter_model,
                    "model": model_output,
                    "image": [load_ref_id, 0],
                    "weight": self.ip_adapter_weight,
                },
            }
            model_output = [ipa_id, 0]
            node_id += 1

        # --- 可选: ControlNet ---
        if pose_image and self.controlnet_model:
            # Load Pose Image
            load_pose_id = str(node_id)
            workflow[load_pose_id] = {
                "class_type": "LoadImage",
                "inputs": {"image": pose_image},
            }
            node_id += 1

            # ControlNet Apply
            cn_id = str(node_id)
            workflow[cn_id] = {
                "class_type": "ControlNetApply",
                "inputs": {
                    "control_net_name": self.controlnet_model,
                    "conditioning": pos_output,
                    "image": [load_pose_id, 0],
                    "strength": self.controlnet_weight,
                },
            }
            pos_output = [cn_id, 0]
            node_id += 1

        # --- 5. KSampler ---
        sampler_id = str(node_id)
        workflow[sampler_id] = {
            "class_type": "KSampler",
            "inputs": {
                "model": model_output,
                "positive": pos_output,
                "negative": neg_output,
                "latent_image": latent_output,
                "seed": seed,
                "steps": self.steps,
                "cfg": self.cfg_scale,
                "sampler_name": self.sampler,
                "scheduler": self.scheduler,
                "denoise": 1.0,
            },
        }
        node_id += 1

        # --- 6. VAE Decode ---
        decode_id = str(node_id)
        workflow[decode_id] = {
            "class_type": "VAEDecode",
            "inputs": {
                "samples": [sampler_id, 0],
                "vae": [ckpt_id, 2],
            },
        }
        node_id += 1

        # --- 7. Save Image ---
        save_id = str(node_id)
        workflow[save_id] = {
            "class_type": "SaveImage",
            "inputs": {
                "images": [decode_id, 0],
                "filename_prefix": "spriteforge",
            },
        }

        return workflow

    def _execute_workflow(self, workflow: dict) -> Optional[Image.Image]:
        """提交workflow并等待结果"""
        client_id = str(uuid.uuid4())

        # 提交prompt
        resp = requests.post(
            f"{self.base_url}/prompt",
            json={"prompt": workflow, "client_id": client_id},
        )
        resp.raise_for_status()
        prompt_id = resp.json()["prompt_id"]

        # 轮询等待完成
        max_wait = 300  # 最多等待5分钟
        poll_interval = 2
        elapsed = 0
        while elapsed < max_wait:
            time.sleep(poll_interval)
            elapsed += poll_interval

            history = requests.get(f"{self.base_url}/history/{prompt_id}")
            history.raise_for_status()
            data = history.json()

            if prompt_id in data:
                outputs = data[prompt_id].get("outputs", {})
                # 找到SaveImage节点的输出
                for node_output in outputs.values():
                    if "images" in node_output:
                        img_info = node_output["images"][0]
                        return self._download_image(
                            img_info["filename"],
                            img_info.get("subfolder", ""),
                            img_info.get("type", "output"),
                        )
        return None

    def _download_image(self, filename: str, subfolder: str, img_type: str) -> Image.Image:
        """从ComfyUI下载生成的图片"""
        params = {"filename": filename, "subfolder": subfolder, "type": img_type}
        resp = requests.get(f"{self.base_url}/view", params=params)
        resp.raise_for_status()
        return Image.open(io.BytesIO(resp.content))
