"""
Orbital AI — Native Windows Orchestrator
Production-grade local inference server using PyTorch + Transformers.
Serves as the backend when WSL/Ray/vLLM are not available.
"""
import asyncio
import json
import os
import platform
import time
import threading
import logging
from typing import Optional

import torch
import uvicorn
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s"
)
logger = logging.getLogger("native_orchestrator")

# ─── Model Catalog ───────────────────────────────────────────────────────────
# Single source of truth — all models with VRAM, chat format, etc.

MODEL_CATALOG = {
    # ── Nano (<2 GB VRAM) ─────────────────────────────────────────
    "facebook/opt-125m": {
        "vram_gb": 0.5, "params": "125M",
        "description": "OPT 125M — tiny test model",
        "category": "nano", "chat_format": "plain",
    },
    "TinyLlama/TinyLlama-1.1B-Chat-v1.0": {
        "vram_gb": 2, "params": "1.1B",
        "description": "TinyLlama — fast chat, low-end GPUs",
        "category": "nano", "chat_format": "chatml",
    },
    # ── Small (2-6 GB VRAM) ───────────────────────────────────────
    "Qwen/Qwen2.5-0.5B-Instruct": {
        "vram_gb": 1.5, "params": "0.5B",
        "description": "Qwen 2.5 0.5B — ultra-light",
        "category": "small", "chat_format": "chatml",
    },
    "Qwen/Qwen2.5-1.5B-Instruct": {
        "vram_gb": 3, "params": "1.5B",
        "description": "Qwen 2.5 1.5B — quality/speed balance",
        "category": "small", "chat_format": "chatml",
    },
    "stabilityai/stablelm-2-1_6b-chat": {
        "vram_gb": 3, "params": "1.6B",
        "description": "StableLM 2 — compact chat model",
        "category": "small", "chat_format": "chatml",
    },
    "google/gemma-2-2b-it": {
        "vram_gb": 4, "params": "2B",
        "description": "Gemma 2 2B — Google efficient model",
        "category": "small", "chat_format": "gemma",
    },
    "microsoft/phi-2": {
        "vram_gb": 5, "params": "2.7B",
        "description": "Phi-2 — strong reasoning",
        "category": "small", "chat_format": "phi",
    },
    # ── Medium (6-20 GB VRAM) ─────────────────────────────────────
    "microsoft/Phi-3.5-mini-instruct": {
        "vram_gb": 7, "params": "3.8B",
        "description": "Phi 3.5 Mini — advanced reasoning",
        "category": "medium", "chat_format": "phi3",
    },
    "Qwen/Qwen2.5-3B-Instruct": {
        "vram_gb": 6, "params": "3B",
        "description": "Qwen 2.5 3B — fits 8GB GPU",
        "category": "medium", "chat_format": "chatml",
    },
    "meta-llama/Llama-3.2-3B-Instruct": {
        "vram_gb": 6, "params": "3B",
        "description": "Llama 3.2 3B — newest Llama compact",
        "category": "medium", "chat_format": "llama3",
    },
    "Qwen/Qwen2.5-7B-Instruct": {
        "vram_gb": 14, "params": "7B",
        "description": "Qwen 2.5 7B — excellent all-rounder",
        "category": "medium", "chat_format": "chatml",
    },
    "mistralai/Mistral-7B-Instruct-v0.3": {
        "vram_gb": 14, "params": "7B",
        "description": "Mistral 7B — top general purpose",
        "category": "medium", "chat_format": "mistral",
    },
    "meta-llama/Llama-3.1-8B-Instruct": {
        "vram_gb": 16, "params": "8B",
        "description": "Llama 3.1 8B — Meta flagship small",
        "category": "medium", "chat_format": "llama3",
    },
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B": {
        "vram_gb": 14, "params": "7B",
        "description": "DeepSeek R1 7B — reasoning distilled",
        "category": "medium", "chat_format": "chatml",
    },
    # ── Large (20-60 GB VRAM) ─────────────────────────────────────
    "meta-llama/Llama-2-13b-chat-hf": {
        "vram_gb": 26, "params": "13B",
        "description": "Llama 2 13B — proven quality",
        "category": "large", "chat_format": "llama2",
    },
    "Qwen/Qwen2.5-14B-Instruct": {
        "vram_gb": 28, "params": "14B",
        "description": "Qwen 2.5 14B — multilingual, coding",
        "category": "large", "chat_format": "chatml",
    },
    "google/gemma-2-9b-it": {
        "vram_gb": 18, "params": "9B",
        "description": "Gemma 2 9B — high-quality mid-range",
        "category": "medium", "chat_format": "gemma",
    },
    # ── XLarge (60+ GB VRAM) ──────────────────────────────────────
    "Qwen/Qwen2.5-32B-Instruct": {
        "vram_gb": 64, "params": "32B",
        "description": "Qwen 2.5 32B — near top-tier",
        "category": "xlarge", "chat_format": "chatml",
    },
    "meta-llama/Llama-3.1-70B-Instruct": {
        "vram_gb": 140, "params": "70B",
        "description": "Llama 3.1 70B — top-tier open LLM",
        "category": "xlarge", "chat_format": "llama3",
    },
}


# ─── GPU Utilities ───────────────────────────────────────────────────────────

def get_gpu_info() -> dict:
    """Get real GPU VRAM info from PyTorch."""
    if not torch.cuda.is_available():
        return {"available": False, "count": 0, "total_vram_mb": 0, "free_vram_mb": 0, "gpus": []}

    gpus = []
    total_vram = 0
    free_vram = 0
    for i in range(torch.cuda.device_count()):
        props = torch.cuda.get_device_properties(i)
        mem_total = props.total_memory / (1024 ** 2)
        mem_reserved = torch.cuda.memory_reserved(i) / (1024 ** 2)
        mem_allocated = torch.cuda.memory_allocated(i) / (1024 ** 2)
        mem_free = mem_total - mem_reserved
        gpus.append({
            "index": i,
            "name": props.name,
            "vram_total_mb": round(mem_total),
            "vram_free_mb": round(mem_free),
            "vram_used_mb": round(mem_reserved),
        })
        total_vram += mem_total
        free_vram += mem_free

    return {
        "available": True,
        "count": len(gpus),
        "total_vram_mb": round(total_vram),
        "free_vram_mb": round(free_vram),
        "total_vram_gb": round(total_vram / 1024, 1),
        "gpus": gpus,
    }


def find_best_model(requested_id: str) -> tuple:
    """
    Check if requested model fits GPU. If not, find the best alternative.
    Returns (actual_model_id, was_changed, reason).
    """
    gpu = get_gpu_info()
    available_gb = gpu.get("total_vram_gb", 0) if gpu["available"] else 0
    usable_gb = available_gb * 0.80  # 20% headroom

    # Check requested model
    info = MODEL_CATALOG.get(requested_id)
    if info and info["vram_gb"] <= usable_gb:
        return requested_id, False, f"Model sig'adi ({info['vram_gb']}GB / {available_gb}GB)"

    if not info:
        # Unknown model from HuggingFace — let user try, but warn
        if available_gb >= 4:
            return requested_id, False, "Noma'lum model — sinab ko'riladi"
        else:
            # Very low VRAM — redirect to TinyLlama
            return "TinyLlama/TinyLlama-1.1B-Chat-v1.0", True, \
                f"Noma'lum model, VRAM kam ({available_gb}GB). TinyLlama ishlatiladi."

    # Model doesn't fit — find biggest that fits
    candidates = sorted(
        [(mid, m) for mid, m in MODEL_CATALOG.items() if m["vram_gb"] <= usable_gb],
        key=lambda x: x[1]["vram_gb"],
        reverse=True,
    )

    if candidates:
        best_id, best_info = candidates[0]
        reason = (
            f"'{requested_id}' sig'maydi ({info['vram_gb']}GB kerak, {available_gb}GB mavjud). "
            f"Alternativa: '{best_id}' ({best_info['vram_gb']}GB)"
        )
        return best_id, True, reason

    # Nothing fits at all — use the smallest
    smallest = min(MODEL_CATALOG.items(), key=lambda x: x[1]["vram_gb"])
    return smallest[0], True, f"Hech biri sig'maydi. Eng kichik model: '{smallest[0]}'"


# ─── Chat Prompt Formatting ─────────────────────────────────────────────────

SYSTEM_PROMPT = "You are a helpful, friendly AI assistant. Answer concisely and accurately."


def format_prompt(model_id: str, raw_prompt: str) -> str:
    """Format user prompt according to the model's expected chat template."""
    info = MODEL_CATALOG.get(model_id, {})
    fmt = info.get("chat_format", "plain")

    if fmt == "chatml":
        return (
            "<|system|>\n" + SYSTEM_PROMPT + "\n"
            "<|user|>\n" + raw_prompt + "\n"
            "<|assistant|>\n"
        )
    elif fmt == "llama2":
        return "[INST] <<SYS>>\n" + SYSTEM_PROMPT + "\n<</SYS>>\n\n" + raw_prompt + " [/INST]"
    elif fmt == "llama3":
        return (
            "<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n\n" + SYSTEM_PROMPT +
            "<|eot_id|><|start_header_id|>user<|end_header_id|>\n\n" + raw_prompt +
            "<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n"
        )
    elif fmt == "mistral":
        return "[INST] " + SYSTEM_PROMPT + "\n\n" + raw_prompt + " [/INST]"
    elif fmt == "phi":
        return "Instruct: " + raw_prompt + "\nOutput:"
    elif fmt == "phi3":
        return (
            "<|system|>\n" + SYSTEM_PROMPT + "<|end|>\n"
            "<|user|>\n" + raw_prompt + "<|end|>\n"
            "<|assistant|>\n"
        )
    elif fmt == "gemma":
        return "<start_of_turn>user\n" + raw_prompt + "<end_of_turn>\n<start_of_turn>model\n"
    else:
        return raw_prompt


# ─── Orchestrator State ──────────────────────────────────────────────────────

class OrchestratorState:
    def __init__(self):
        self.is_deploying: bool = False
        self.current_model: str = "None"
        self.actual_model: str = "None"
        self.deploy_error = None
        self.model = None
        self.tokenizer = None
        self.device: str = "cuda" if torch.cuda.is_available() else "cpu"
        self._lock = threading.Lock()

    def unload(self):
        """Unload current model and free VRAM."""
        with self._lock:
            if self.model is not None:
                del self.model
                self.model = None
            if self.tokenizer is not None:
                del self.tokenizer
                self.tokenizer = None
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            self.current_model = "None"
            self.actual_model = "None"
            logger.info("Model unloaded, VRAM freed")

    @property
    def is_ready(self) -> bool:
        return self.model is not None and self.tokenizer is not None


state = OrchestratorState()


# ─── Request Models ──────────────────────────────────────────────────────────

class DeployRequest(BaseModel):
    model_name: str
    tp_size: int = 1

class GenerateRequest(BaseModel):
    prompt: str
    sampling_params: dict = None


# ─── FastAPI App ─────────────────────────────────────────────────────────────
app = FastAPI(title="Orbital AI Native Orchestrator")

# ─── API Endpoints ───────────────────────────────────────────────────────────

@app.get("/status")
async def get_status():
    gpu = get_gpu_info()
    if state.is_deploying:
        status_str = "Deploying"
    elif state.is_ready:
        status_str = "Healthy"
    else:
        status_str = "Waiting"
    return {
        "status": status_str,
        "model_name": state.current_model,
        "actual_model": state.actual_model,
        "tensor_parallel_size": 1,
        "total_gpus": gpu["count"],
        "connected_nodes": 1,
        "deploy_error": state.deploy_error,
        "gpu_info": gpu,
    }


@app.get("/nodes")
async def get_nodes():
    gpu = get_gpu_info()
    if gpu["available"]:
        node = {
            "node_id": "localhost",
            "hostname": platform.node(),
            "ip": "127.0.0.1",
            "alive": True,
            "gpu_count": gpu["count"],
            "gpu_details": gpu["gpus"],
            "gpu_vram_mb": gpu["total_vram_mb"],
            "gpu_vram_gb": gpu["total_vram_gb"],
            "is_master": True,
        }
    else:
        node = {
            "node_id": "localhost",
            "hostname": platform.node() + " (CPU)",
            "ip": "127.0.0.1",
            "alive": True,
            "gpu_count": 0,
            "gpu_vram_mb": 0,
            "gpu_vram_gb": 0,
            "is_master": True,
        }
    return {"nodes": [node]}


@app.get("/recommendations")
async def get_recommendations():
    gpu = get_gpu_info()
    total_vram_gb = gpu.get("total_vram_gb", 0) if gpu["available"] else 0
    usable = total_vram_gb * 0.80

    recommendations = []
    for model_id, info in MODEL_CATALOG.items():
        required = info["vram_gb"]
        if required <= usable * 0.85:
            fit = "perfect"
            fit_icon = "\u2705"
        elif required <= usable:
            fit = "tight"
            fit_icon = "\u26a0\ufe0f"
        else:
            fit = "too_large"
            fit_icon = "\u274c"

        recommendations.append({
            "model_id": model_id,
            "params": info["params"],
            "vram_required_gb": required,
            "description": info["description"],
            "category": info["category"],
            "fit": fit,
            "fit_icon": fit_icon,
        })

    order = {"perfect": 0, "tight": 1, "too_large": 2}
    recommendations.sort(key=lambda m: (order[m["fit"]], m["vram_required_gb"]))

    return {
        "total_vram_gb": total_vram_gb,
        "vram_source": "native torch",
        "total_gpus": gpu.get("count", 0),
        "models": recommendations,
    }


@app.get("/catalog")
async def get_catalog():
    return {"models": MODEL_CATALOG}


@app.post("/set_model")
async def set_model(req: DeployRequest):
    if state.is_deploying:
        return {"error": "Deployment allaqachon jarayonda."}

    state.is_deploying = True
    state.deploy_error = None

    def _deploy():
        try:
            from transformers import AutoModelForCausalLM, AutoTokenizer

            # Smart model selection based on real VRAM
            actual_model, was_changed, reason = find_best_model(req.model_name)
            logger.info(f"Deploy: {req.model_name} -> {actual_model} ({reason})")

            # Unload previous model first
            state.unload()

            # Load tokenizer
            logger.info(f"Loading tokenizer: {actual_model}")
            tokenizer = AutoTokenizer.from_pretrained(actual_model, token=False)

            # Load model
            logger.info(f"Loading model: {actual_model} onto {state.device}")
            dtype = torch.float16 if state.device == "cuda" else torch.float32
            model = AutoModelForCausalLM.from_pretrained(
                actual_model,
                torch_dtype=dtype,
                low_cpu_mem_usage=True,
                token=False,
            ).to(state.device)

            # Store in state
            state.model = model
            state.tokenizer = tokenizer
            state.current_model = req.model_name
            state.actual_model = actual_model
            logger.info(f"Model {actual_model} deployed successfully on {state.device}")

        except Exception as e:
            state.deploy_error = str(e)
            logger.error(f"Deploy failed: {e}", exc_info=True)
        finally:
            state.is_deploying = False

    threading.Thread(target=_deploy, daemon=True).start()

    actual, changed, reason = find_best_model(req.model_name)
    msg = f"Deployment initiated: {req.model_name}"
    if changed:
        msg += f" (alternativa: {actual})"
    return {"message": msg, "actual_model": actual, "was_changed": changed, "reason": reason}


@app.post("/generate")
async def generate_text(req: GenerateRequest):
    if state.is_deploying:
        return {"error": "Model hali yuklanmoqda. Iltimos kuting."}
    if not state.is_ready:
        return {"error": "Model yuklanmagan. Avval model deploy qiling."}

    try:
        sp = req.sampling_params or {}
        max_tokens = min(int(sp.get("max_tokens", 512)), 2048)
        temperature = max(0.01, float(sp.get("temperature", 0.7)))

        # Format prompt according to model template
        prompt = format_prompt(state.actual_model, req.prompt)

        # Tokenize
        inputs = state.tokenizer(prompt, return_tensors="pt", truncation=True, max_length=2048)
        inputs = {k: v.to(state.device) for k, v in inputs.items()}
        input_length = inputs["input_ids"].shape[1]

        # Generate
        with torch.no_grad():
            outputs = state.model.generate(
                **inputs,
                max_new_tokens=max_tokens,
                temperature=temperature,
                do_sample=temperature > 0.01,
                top_p=0.9,
                repetition_penalty=1.1,
                pad_token_id=state.tokenizer.eos_token_id,
            )

        # Decode ONLY the newly generated tokens (not the prompt)
        new_tokens = outputs[0][input_length:]
        generated = state.tokenizer.decode(new_tokens, skip_special_tokens=True).strip()

        if not generated:
            generated = "(Model javob bermadi. Boshqa savol bering.)"

        return {"text": generated}

    except torch.cuda.OutOfMemoryError:
        torch.cuda.empty_cache()
        return {"error": "GPU xotirasi yetmadi. Kichikroq max_tokens sinang."}
    except Exception as e:
        logger.error(f"Generate failed: {e}", exc_info=True)
        return {"error": f"Inference xatosi: {str(e)}"}


# ─── Entry Point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logger.info("Starting Orbital AI Native Orchestrator")
    logger.info(f"Device: {state.device}")
    gpu = get_gpu_info()
    if gpu["available"]:
        for g in gpu["gpus"]:
            logger.info(f"  GPU {g['index']}: {g['name']} - {g['vram_total_mb']}MB VRAM")
    else:
        logger.warning("No GPU detected - running on CPU (slow)")
    uvicorn.run(app, host="127.0.0.1", port=8002)
