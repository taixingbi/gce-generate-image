import logging
import os
import time
from typing import Any, Optional

from common import config

logger = logging.getLogger(__name__)

MODEL_ID = config.MODEL_ID
# When set and present on disk, weights load from this local directory (staged
# from GCS at instance boot) instead of downloading from Hugging Face.
MODEL_DIR = config.MODEL_DIR

# L4 has 24GB VRAM which is tight for Flux; model CPU offload keeps it within
# budget while staying warm. Disable (ENABLE_CPU_OFFLOAD=0) on larger GPUs.
ENABLE_CPU_OFFLOAD = os.getenv("ENABLE_CPU_OFFLOAD", "1") == "1"

_pipeline = None
_model_ready = False
_model_load_seconds: Optional[float] = None
_load_error: Optional[str] = None


def is_ready() -> bool:
    return _model_ready and _pipeline is not None


def get_model_id() -> str:
    return MODEL_ID


def get_load_seconds() -> Optional[float]:
    return _model_load_seconds


def get_load_error() -> Optional[str]:
    return _load_error


def cuda_available() -> bool:
    try:
        import torch

        return torch.cuda.is_available()
    except ImportError:
        return False


def load_pipeline() -> None:
    """Download/load the FLUX.1-schnell pipeline onto CUDA. Runs once at boot."""
    global _pipeline, _model_ready, _model_load_seconds, _load_error

    if _model_ready and _pipeline is not None:
        return

    start = time.perf_counter()
    try:
        import torch
        from diffusers import AutoPipelineForText2Image

        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is not available")

        use_local = bool(MODEL_DIR) and os.path.isdir(MODEL_DIR)
        if use_local:
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
            model_source = MODEL_DIR
            logger.info("Loading model from local dir %s (bf16)", MODEL_DIR)
        else:
            model_source = MODEL_ID
            logger.info("Loading model %s (bf16) from Hugging Face", MODEL_ID)

        pipeline = AutoPipelineForText2Image.from_pretrained(
            model_source,
            torch_dtype=torch.bfloat16,
        )
        pipeline.set_progress_bar_config(disable=True)

        if ENABLE_CPU_OFFLOAD:
            logger.info("Enabling model CPU offload (L4 VRAM budget)")
            pipeline.enable_model_cpu_offload()
        else:
            pipeline = pipeline.to("cuda")
            # Touch GPU memory so readiness reflects a successful allocation.
            _ = torch.zeros(1, device="cuda", dtype=torch.bfloat16)

        _pipeline = pipeline
        _model_ready = True
        _load_error = None
        _model_load_seconds = time.perf_counter() - start
        logger.info(
            "model_loaded model=%s load_seconds=%.2f",
            MODEL_ID,
            _model_load_seconds,
        )
    except Exception as exc:  # noqa: BLE001 — surface load failure as not-ready
        _pipeline = None
        _model_ready = False
        _load_error = str(exc)
        _model_load_seconds = time.perf_counter() - start
        logger.exception("Model load failed: %s", exc)
        raise


def generate_image(
    prompt: str,
    *,
    width: int = 1024,
    height: int = 1024,
    steps: int = 4,
    seed: Optional[int] = None,
) -> Any:
    if not is_ready() or _pipeline is None:
        raise RuntimeError("Model is not ready")

    import torch

    generator = None
    if seed is not None:
        generator = torch.Generator(device="cpu").manual_seed(seed)

    result = _pipeline(
        prompt=prompt,
        num_inference_steps=steps,
        guidance_scale=0.0,
        width=width,
        height=height,
        generator=generator,
    )
    return result.images[0]
