import time
import uuid
import asyncio
import ray
from ray import serve
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("orbital_orchestrator")

app = FastAPI(title="Orbital AI Cluster Orchestrator")

# ─── LLM Model Catalog ──────────────────────────────────────────────────────
# VRAM requirements in GB (approximate, FP16/BF16)
# Sorted from smallest to largest
MODEL_CATALOG = {
    # ── Nano / Test (< 1 GB VRAM) ──────────────────────────────────
    "facebook/opt-125m":               {"vram_gb": 0.5, "params": "125M",  "description": "OPT 125M — tiny test model, near-instant inference",               "category": "nano"},
    "facebook/opt-350m":               {"vram_gb": 1,   "params": "350M",  "description": "OPT 350M — slightly larger test model",                             "category": "nano"},
    "TinyLlama/TinyLlama-1.1B-Chat-v1.0": {"vram_gb": 2, "params": "1.1B", "description": "TinyLlama — fast chat model, great for low-end GPUs",            "category": "nano"},

    # ── Small (1–4 GB VRAM) ────────────────────────────────────────
    "Qwen/Qwen2.5-0.5B-Instruct":     {"vram_gb": 1.5, "params": "0.5B",  "description": "Qwen 2.5 0.5B — ultra-light, multilingual",                        "category": "small"},
    "Qwen/Qwen2.5-1.5B-Instruct":     {"vram_gb": 3,   "params": "1.5B",  "description": "Qwen 2.5 1.5B — best quality/speed for small GPUs",                "category": "small"},
    "stabilityai/stablelm-2-1_6b-chat": {"vram_gb": 3,  "params": "1.6B",  "description": "StableLM 2 — Stability AI's compact chat model",                  "category": "small"},
    "google/gemma-2-2b-it":            {"vram_gb": 4,   "params": "2B",    "description": "Gemma 2 2B — Google's efficient instruction model",                 "category": "small"},
    "microsoft/phi-2":                 {"vram_gb": 5,   "params": "2.7B",  "description": "Phi-2 — Microsoft, strong reasoning for its size",                  "category": "small"},

    # ── Medium (4–10 GB VRAM) ──────────────────────────────────────
    "microsoft/Phi-3.5-mini-instruct": {"vram_gb": 7,   "params": "3.8B",  "description": "Phi 3.5 Mini — advanced reasoning, compact",                       "category": "medium"},
    "Qwen/Qwen2.5-3B-Instruct":       {"vram_gb": 6,   "params": "3B",    "description": "Qwen 2.5 3B — strong multilingual, fits 8GB GPU",                   "category": "medium"},
    "Qwen/Qwen2.5-7B-Instruct":       {"vram_gb": 14,  "params": "7B",    "description": "Qwen 2.5 7B — excellent all-rounder",                               "category": "medium"},
    "google/gemma-2-9b-it":            {"vram_gb": 18,  "params": "9B",    "description": "Gemma 2 9B — Google's high-quality mid-range",                       "category": "medium"},
    "mistralai/Mistral-7B-Instruct-v0.3": {"vram_gb": 14, "params": "7B",  "description": "Mistral 7B — top-tier general purpose 7B",                         "category": "medium"},
    "meta-llama/Llama-3.1-8B-Instruct": {"vram_gb": 16, "params": "8B",   "description": "Llama 3.1 8B — Meta's flagship small model",                        "category": "medium"},
    "meta-llama/Llama-3.2-3B-Instruct": {"vram_gb": 6,  "params": "3B",   "description": "Llama 3.2 3B — newest Llama, compact",                               "category": "medium"},
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B": {"vram_gb": 14, "params": "7B", "description": "DeepSeek R1 7B — reasoning-focused distilled model",           "category": "medium"},

    # ── Large (10–30 GB VRAM) ──────────────────────────────────────
    "meta-llama/Llama-2-13b-chat-hf":  {"vram_gb": 26,  "params": "13B",  "description": "Llama 2 13B — proven quality, well-supported",                      "category": "large"},
    "Qwen/Qwen2.5-14B-Instruct":      {"vram_gb": 28,  "params": "14B",  "description": "Qwen 2.5 14B — powerful multilingual, strong coding",                "category": "large"},
    "microsoft/Phi-3-medium-128k-instruct": {"vram_gb": 28, "params": "14B", "description": "Phi-3 Medium — 128K context, Microsoft",                         "category": "large"},
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B": {"vram_gb": 28, "params": "14B", "description": "DeepSeek R1 14B — advanced chain-of-thought reasoning",      "category": "large"},
    "google/gemma-2-27b-it":           {"vram_gb": 54,  "params": "27B",  "description": "Gemma 2 27B — Google's largest open model",                           "category": "large"},

    # ── XLarge (30–80 GB VRAM) ─────────────────────────────────────
    "Qwen/Qwen2.5-32B-Instruct":      {"vram_gb": 64,  "params": "32B",  "description": "Qwen 2.5 32B — near top-tier quality",                               "category": "xlarge"},
    "mistralai/Mixtral-8x7B-Instruct-v0.1": {"vram_gb": 90, "params": "46.7B", "description": "Mixtral 8x7B MoE — sparse mixture, uses 12B active",          "category": "xlarge"},
    "meta-llama/Llama-3.1-70B-Instruct": {"vram_gb": 140, "params": "70B", "description": "Llama 3.1 70B — top-tier open LLM",                                "category": "xlarge"},
    "Qwen/Qwen2.5-72B-Instruct":      {"vram_gb": 144, "params": "72B",  "description": "Qwen 2.5 72B — best multilingual open model",                        "category": "xlarge"},
    "deepseek-ai/DeepSeek-R1-Distill-Llama-70B": {"vram_gb": 140, "params": "70B", "description": "DeepSeek R1 70B — reasoning powerhouse",                   "category": "xlarge"},
    "tiiuae/falcon-40b-instruct":      {"vram_gb": 80,  "params": "40B",  "description": "Falcon 40B — TII's strong large model",                              "category": "xlarge"},

    # ── Massive (80+ GB VRAM, multi-node) ──────────────────────────
    "meta-llama/Llama-3.1-405B-Instruct-FP8": {"vram_gb": 410, "params": "405B", "description": "Llama 3.1 405B — largest open model, needs full cluster",   "category": "massive"},
    "deepseek-ai/DeepSeek-V3":         {"vram_gb": 340, "params": "671B", "description": "DeepSeek V3 MoE — 671B total, 37B active per token",                 "category": "massive"},
    "Qwen/Qwen2.5-MoE-A14B":          {"vram_gb": 120, "params": "56B",  "description": "Qwen 2.5 MoE — 56B total, 14B active, efficient",                   "category": "massive"},
    "mistralai/Mistral-Large-Instruct-2411": {"vram_gb": 230, "params": "123B", "description": "Mistral Large — 123B, top commercial-grade open model",       "category": "massive"},
}

# Category display names
CATEGORY_NAMES = {
    "nano": "🔬 Nano (< 2 GB VRAM)",
    "small": "📦 Small (2–6 GB VRAM)",
    "medium": "⚡ Medium (6–20 GB VRAM)",
    "large": "🔥 Large (20–60 GB VRAM)",
    "xlarge": "💎 XLarge (60–150 GB VRAM)",
    "massive": "🚀 Massive (150+ GB VRAM — Multi-Node)",
}

# ─── Request / Response Models ───────────────────────────────────────────────

class GenerateRequest(BaseModel):
    prompt: str
    sampling_params: Optional[dict] = None


class DeployRequest(BaseModel):
    model_name: str


# ─── vLLM Inference Deployment ───────────────────────────────────────────────

@serve.deployment(
    ray_actor_options={"num_gpus": 1},
    max_ongoing_requests=32,
)
class VLLMInference:
    def __init__(self, model: str, tensor_parallel_size: int):
        from vllm.engine.arg_utils import AsyncEngineArgs
        from vllm.engine.async_llm_engine import AsyncLLMEngine

        engine_args = AsyncEngineArgs(
            model=model,
            tensor_parallel_size=tensor_parallel_size,
            trust_remote_code=True,
            gpu_memory_utilization=0.90,
            disable_log_stats=False,
        )
        self.engine = AsyncLLMEngine.from_engine_args(engine_args)
        logger.info(f"vLLM engine initialized: model={model}, TP={tensor_parallel_size}")

    async def generate(self, prompt: str, sampling_params_dict: dict) -> str:
        from vllm import SamplingParams

        params = SamplingParams(**(sampling_params_dict or {}))
        request_id = str(uuid.uuid4())

        final_output = ""
        async for output in self.engine.generate(prompt, params, request_id):
            final_output = output.outputs[0].text

        return final_output


# ─── Main Cluster Orchestrator ───────────────────────────────────────────────

@serve.deployment(num_replicas=1, ray_actor_options={"num_cpus": 1})
@serve.ingress(app)
class ClusterOrchestrator:
    def __init__(self):
        self.current_model: str = "None"
        self.current_tp_size: int = 0
        self.is_deploying: bool = False
        self.deploy_error: Optional[str] = None
        self.vllm_handle = None  # Reference to active vLLM deployment
        self._monitor_task = None
        self._deploy_lock = asyncio.Lock()
        self._last_known_gpus = 0

    async def _ensure_monitor(self):
        """Start cluster monitor if not already running."""
        if self._monitor_task is None or self._monitor_task.done():
            self._monitor_task = asyncio.create_task(self._monitor_cluster())

    async def _monitor_cluster(self):
        """Background: watches GPU count and auto-redeploys on change."""
        logger.info("Cluster monitor started")
        while True:
            try:
                if ray.is_initialized():
                    resources = ray.cluster_resources()
                    total_gpus = int(resources.get("GPU", 0))
                    
                    # Get VRAM requirement for current model
                    required_vram = 0
                    if self.current_model in MODEL_CATALOG:
                        required_vram = MODEL_CATALOG[self.current_model]["vram_gb"]

                    target_tp = self._best_tp(total_gpus, required_vram)

                    # Check if status changed
                    # Redeploy if:
                    # 1. We have GPUs
                    # 2. We have a model selected
                    # 3. Not currently deploying
                    # 4. AND (TP changed OR GPU count changed)
                    # Locked check to avoid race with manual set_model
                    async with self._deploy_lock:
                        if (
                            total_gpus > 0
                            and self.current_model != "None"
                            and not self.is_deploying
                            and (target_tp != self.current_tp_size or total_gpus != self._last_known_gpus)
                        ):
                            logger.info(
                                f"Cluster topology changed (GPUs: {self._last_known_gpus}→{total_gpus}, TP: {self.current_tp_size}→{target_tp}). Redeploying…"
                            )
                            await self._deploy(self.current_model, target_tp)
                            self._last_known_gpus = total_gpus
            except Exception as e:
                logger.error(f"Monitor error: {e}")

            await asyncio.sleep(10)

    @staticmethod
    def _best_tp(total_gpus: int, required_vram_gb: float = 0) -> int:
        """Pick best tensor-parallel size (must be power-of-2 ≤ gpus) considering VRAM."""
        # Calculate total VRAM in cluster to be safe
        total_cluster_vram_mb = 0
        if ray.is_initialized():
            for node in ray.nodes():
                if node.get("Alive"):
                    # worker_agent.py reports GPU_VRAM_MB
                    total_cluster_vram_mb += node.get("Resources", {}).get("GPU_VRAM_MB", 0)
        
        # Fallback if no VRAM reported
        if total_cluster_vram_mb == 0:
            total_cluster_vram_mb = total_gpus * 8 * 1024 # Assume 8GB per GPU

        for tp in (8, 4, 2, 1):
            if total_gpus >= tp:
                # Check VRAM constraint
                # If required_vram_gb is 0, ignore VRAM check (just fit GPU count)
                if required_vram_gb > 0:
                    # Simple check: Does the cluster HAVE enough VRAM total?
                    # vLLM splits model across TP GPUs.
                    # required_vram is total model size.
                    # We need to ensure the TP group has enough VRAM.
                    # Since we don't know exact topology (which node has which GPU), 
                    # we assume homogeneous or sufficient pooling.
                    # Strictly: VRAM per GPU * TP >= Model Size
                    
                    # Estimate average VRAM per GPU involved
                    avg_vram_per_gpu_gb = (total_cluster_vram_mb / 1024) / total_gpus
                    
                    if avg_vram_per_gpu_gb * tp < required_vram_gb * 1.1: # 10% buffer
                        continue # This TP size is too small in VRAM

                return tp
        return 1

    async def _deploy(self, model_name: str, tp_size: int):
        """Deploy or replace the vLLM inference service."""
        # This method should be called under lock or carefully managed
        self.is_deploying = True
        self.deploy_error = None
        logger.info(f"Deploying {model_name} with TP={tp_size}…")

        try:
            # Tear down previous deployment if any
            try:
                serve.delete("vllm_inference")
                logger.info("Previous deployment deleted")
                await asyncio.sleep(5) # Increased wait time
            except Exception:
                pass  # No previous deployment

            # Launch new deployment
            serve.run(
                VLLMInference.options(
                    name="vllm_inference",
                    ray_actor_options={"num_gpus": tp_size},
                ).bind(model_name, tp_size),
                name="vllm_inference",
                route_prefix="/vllm",
            )

            self.current_model = model_name
            self.current_tp_size = tp_size
            self.vllm_handle = serve.get_app_handle("vllm_inference")
            logger.info(f"✔ Deployed {model_name} (TP={tp_size})")

        except Exception as e:
            self.deploy_error = str(e)
            logger.error(f"Deployment failed: {e}")
        finally:
            self.is_deploying = False

    # ─── HTTP Endpoints ──────────────────────────────────────────────────

    @app.get("/status")
    async def get_status(self):
        await self._ensure_monitor()

        resources = ray.cluster_resources() if ray.is_initialized() else {}
        total_gpus = int(resources.get("GPU", 0))
        connected_nodes = len([k for k in resources if k.startswith("node:")])

        return {
            "status": "Deploying" if self.is_deploying else ("Healthy" if total_gpus > 0 else "Waiting"),
            "model_name": self.current_model,
            "tensor_parallel_size": self.current_tp_size,
            "total_gpus": total_gpus,
            "connected_nodes": connected_nodes,
            "deploy_error": self.deploy_error,
        }

    @app.get("/nodes")
    async def get_nodes(self):
        """Per-node telemetry: hostname, IP, GPU name, VRAM."""
        if not ray.is_initialized():
            return {"nodes": []}

        nodes = []
        for node in ray.nodes():
            if not node.get("Alive", False):
                continue

            resources = node.get("Resources", {})
            gpu_count = int(resources.get("GPU", 0))
            # GPU memory is reported by Ray as 'object_store_memory' or custom
            # We also try to get node-specific VRAM from custom resources
            gpu_memory_total = resources.get("GPU_VRAM_MB", 0)

            nodes.append({
                "node_id": node["NodeID"][:8],
                "hostname": node.get("NodeManagerHostname", "unknown"),
                "ip": node.get("NodeManagerAddress", "unknown"),
                "alive": node.get("Alive", False),
                "gpu_count": gpu_count,
                "gpu_vram_mb": gpu_memory_total,
                "gpu_vram_gb": round(gpu_memory_total / 1024, 1) if gpu_memory_total else 0,
                "cpu_count": resources.get("CPU", 0),
                "memory_mb": round(resources.get("memory", 0) / (1024 * 1024), 0),
                "object_store_mb": round(resources.get("object_store_memory", 0) / (1024 * 1024), 0),
            })

        return {"nodes": nodes}

    @app.get("/recommendations")
    async def get_recommendations(self):
        """Recommend LLMs based on total cluster VRAM."""
        if not ray.is_initialized():
            return {"total_vram_gb": 0, "models": []}

        # Calculate total VRAM across cluster
        resources = ray.cluster_resources()
        total_gpus = int(resources.get("GPU", 0))

        # Try to get actual VRAM from nodes
        total_vram_mb = 0
        for node in ray.nodes():
            if node.get("Alive"):
                node_res = node.get("Resources", {})
                total_vram_mb += node_res.get("GPU_VRAM_MB", 0)

        # Fallback: estimate 8GB per GPU if no VRAM data reported
        if total_vram_mb == 0 and total_gpus > 0:
            total_vram_gb = total_gpus * 8  # Conservative default
            vram_source = "estimated"
        else:
            total_vram_gb = round(total_vram_mb / 1024, 1)
            vram_source = "reported"

        # Score each model
        recommendations = []
        for model_id, info in MODEL_CATALOG.items():
            required = info["vram_gb"]
            headroom = total_vram_gb * 0.9  # 10% safety margin

            if required <= headroom * 0.7:
                fit = "perfect"
                fit_icon = "✅"
            elif required <= headroom:
                fit = "tight"
                fit_icon = "⚠️"
            else:
                fit = "too_large"
                fit_icon = "❌"

            recommendations.append({
                "model_id": model_id,
                "params": info["params"],
                "vram_required_gb": required,
                "description": info["description"],
                "category": info["category"],
                "fit": fit,
                "fit_icon": fit_icon,
            })

        # Sort: perfect first, then tight, then too_large; within each group by vram
        order = {"perfect": 0, "tight": 1, "too_large": 2}
        recommendations.sort(key=lambda m: (order[m["fit"]], m["vram_required_gb"]))

        return {
            "total_vram_gb": total_vram_gb,
            "vram_source": vram_source,
            "total_gpus": total_gpus,
            "models": recommendations,
        }

    @app.get("/catalog")
    async def get_catalog(self):
        """Full model catalog."""
        return {"models": MODEL_CATALOG}

    @app.post("/set_model")
    async def set_model(self, req: DeployRequest):
        # Acquire lock to ensure atomic status check and state update
        async with self._deploy_lock:
            if self.is_deploying:
                return {"error": "A deployment is already in progress."}
            
            # Check model in catalog for VRAM info
            required_vram = 0
            if req.model_name in MODEL_CATALOG:
                required_vram = MODEL_CATALOG[req.model_name]["vram_gb"]
            else:
                # If unknown model, maybe fetch dynamic info? For now use 0 (unsafe) or error
                logger.warning(f"Unknown model {req.model_name}, assuming 0 VRAM requirement")

            resources = ray.cluster_resources()
            total_gpus = int(resources.get("GPU", 0))

            if total_gpus == 0:
                return {"error": "No GPUs available in the cluster."}

            try:
                target_tp = self._best_tp(total_gpus, required_vram)
            except Exception as e:
                return {"error": f"Failed to calculate TP: {str(e)}"}

            # Mark as deploying immediately to prevent race conditions
            self.is_deploying = True
            
            # Run deployment in background so we don't block the API response
            # processing logic is in _deploy
            asyncio.create_task(self._deploy(req.model_name, target_tp))
            
            return {"message": f"Deployment of {req.model_name} initiated (TP={target_tp})."}

    @app.post("/generate")
    async def generate_text(self, req: GenerateRequest):
        if self.is_deploying:
            return {"error": "Model is currently deploying. Please wait."}

        if self.vllm_handle is None:
            return {"error": "No model is deployed. Deploy a model first."}

        try:
            result = await self.vllm_handle.generate.remote(
                req.prompt,
                req.sampling_params or {},
            )
            return {"text": result}
        except Exception as e:
            return {"error": f"Inference failed: {str(e)}"}


# ─── Entry point ─────────────────────────────────────────────────────────────
deployment = ClusterOrchestrator.bind()
