"""Local VisionPsy2 inference (QVAC VisionPsy2-850M, Apache 2.0).

Runs entirely on the CPU with Hugging Face Transformers. Nothing is sent to a
cloud API. The model is asked only to transcribe the text it sees; it is not
asked to decide which date matters, which keeps its job narrow and its output
auditable.
"""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass
from typing import Optional

MODEL_ID = os.environ.get("PANTRYSIGHT_MODEL", "qvac/VisionPsy2-850M")

TRANSCRIBE_PROMPT = (
    "Transcribe every line of text visible in this image, one line per line. "
    "Keep the original spelling, numbers and punctuation."
)

_lock = threading.Lock()
_model = None
_processor = None


@dataclass
class Transcription:
    text: str
    seconds: float
    input_tokens: int
    output_tokens: int
    model_id: str
    prompt: str
    device: str


def load() -> float:
    """Load the model once. Returns load time in seconds (0 if already loaded)."""
    global _model, _processor
    with _lock:
        if _model is not None:
            return 0.0
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        t = time.time()
        _processor = AutoProcessor.from_pretrained(MODEL_ID)
        _model = AutoModelForImageTextToText.from_pretrained(MODEL_ID, dtype=torch.bfloat16)
        _model.eval()
        return time.time() - t


def transcribe(image, prompt: str = TRANSCRIBE_PROMPT, max_new_tokens: int = 300,
               max_side: Optional[int] = 1280) -> Transcription:
    """Transcribe the text in a PIL image with VisionPsy2 (greedy decoding, non-thinking mode)."""
    import torch
    from PIL import Image

    load()
    if isinstance(image, (str, os.PathLike)):
        image = Image.open(image)
    image = image.convert("RGB")
    if max_side and max(image.size) > max_side:
        image.thumbnail((max_side, max_side))
    # The hackathon guidance: put the image before the question, keep enable_thinking=False.
    messages = [{"role": "user", "content": [
        {"type": "image", "image": image},
        {"type": "text", "text": prompt},
    ]}]
    inputs = _processor.apply_chat_template(
        messages, add_generation_prompt=True, tokenize=True, return_dict=True,
        return_tensors="pt", enable_thinking=False,
    )
    t = time.time()
    with _lock, torch.inference_mode():
        out = _model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
    secs = time.time() - t
    n_in = int(inputs["input_ids"].shape[1])
    gen = out[0, n_in:]
    text = _processor.decode(gen, skip_special_tokens=True).strip()
    return Transcription(text, round(secs, 2), n_in, int(gen.shape[0]), MODEL_ID, prompt, str(_model.device))
