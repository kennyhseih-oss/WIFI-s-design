from __future__ import annotations

import json
import contextlib
import gc
import io
import os
import threading
import time
import traceback
import warnings
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


warnings.filterwarnings("ignore", message="The pynvml package is deprecated.*")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")

MODEL_PATH = Path(os.environ.get(
    "SOFT_FURNISH_VISION_MODEL",
    r"K:\COMFYUI_dapaopao\ComfyUI\models\prompt_generator\Qwen3-VL-4B-Instruct",
))
HOST = "127.0.0.1"
PORT = int(os.environ.get("SOFT_FURNISH_VISION_PORT", "11435"))
GPU_MEMORY_FRACTION = float(os.environ.get("SOFT_FURNISH_GPU_FRACTION", "0.45"))
IMAGE_MAX_SIZE = int(os.environ.get("SOFT_FURNISH_IMAGE_SIZE", "448"))


class VisionEngine:
    def __init__(self) -> None:
        self.model = None
        self.processor = None
        self.tokenizer = None
        self.device = "cuda"
        self.load_lock = threading.Lock()
        self.inference_lock = threading.Lock()
        self.loading = False
        self.error = None
        self.last_timing = None

    def status(self) -> dict:
        allocated_gb = 0.0
        if self.model is not None:
            try:
                import torch
                allocated_gb = round(torch.cuda.memory_allocated(0) / 1024 ** 3, 2)
            except Exception:
                pass
        return {
            "ok": True,
            "model_available": MODEL_PATH.exists() and (MODEL_PATH / "config.json").exists(),
            "loaded": self.model is not None,
            "loading": self.loading,
            "model": MODEL_PATH.name,
            "model_path": str(MODEL_PATH),
            "device": self.device if self.model is not None else None,
            "quantization": "4bit-nf4",
            "gpu_limit_fraction": GPU_MEMORY_FRACTION,
            "gpu_allocated_gb": allocated_gb,
            "last_timing": self.last_timing,
            "error": self.error,
        }

    def load(self) -> None:
        if self.model is not None:
            return
        with self.load_lock:
            if self.model is not None:
                return
            if not MODEL_PATH.exists():
                raise FileNotFoundError(f"视觉模型不存在：{MODEL_PATH}")
            self.loading = True
            self.error = None
            try:
                import torch
                with contextlib.redirect_stderr(io.StringIO()):
                    from transformers import AutoModelForImageTextToText, AutoProcessor, AutoTokenizer, BitsAndBytesConfig

                if not torch.cuda.is_available():
                    raise RuntimeError("ComfyUI Python 没有检测到 NVIDIA CUDA")
                free_bytes, total_bytes = torch.cuda.mem_get_info(0)
                if free_bytes < 6 * 1024 ** 3:
                    raise RuntimeError(f"可用显存不足 6GB，已拒绝加载本地模型（当前 {free_bytes / 1024 ** 3:.1f}GB）")
                torch.cuda.set_per_process_memory_fraction(GPU_MEMORY_FRACTION, 0)
                torch.backends.cuda.matmul.allow_tf32 = True
                torch.backends.cudnn.allow_tf32 = True
                quantization = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_use_double_quant=True,
                )
                with contextlib.redirect_stderr(io.StringIO()):
                    self.model = AutoModelForImageTextToText.from_pretrained(
                        str(MODEL_PATH),
                        device_map={"": 0},
                        dtype=torch.float16,
                        quantization_config=quantization,
                        attn_implementation="sdpa",
                        use_safetensors=True,
                        trust_remote_code=True,
                    ).eval()
                self.model.generation_config.do_sample = False
                self.model.generation_config.temperature = None
                self.model.generation_config.top_p = None
                self.model.generation_config.top_k = None
                self.processor = AutoProcessor.from_pretrained(str(MODEL_PATH), trust_remote_code=True)
                self.tokenizer = AutoTokenizer.from_pretrained(str(MODEL_PATH), trust_remote_code=True)
                self.device = str(next(self.model.parameters()).device)
            except Exception as error:
                self.model = None
                self.processor = None
                self.tokenizer = None
                self.error = str(error)
                raise
            finally:
                self.loading = False

    def unload(self) -> None:
        with self.load_lock, self.inference_lock:
            self.model = None
            self.processor = None
            self.tokenizer = None
            self.device = "cuda"
            gc.collect()
            try:
                import torch
                torch.cuda.empty_cache()
                torch.cuda.ipc_collect()
            except Exception:
                pass

    def classify(self, image_path: Path, prompt: str, system_prompt: str, context_image_path: Path | None = None) -> str:
        self.load()
        import torch
        from PIL import Image

        def load_image(path: Path) -> Image.Image:
            with Image.open(path) as source:
                image = source.convert("RGBA")
                background = Image.new("RGBA", image.size, "white")
                background.alpha_composite(image)
                image = background.convert("RGB")
                image.thumbnail((IMAGE_MAX_SIZE, IMAGE_MAX_SIZE))
                return image.copy()

        image = load_image(image_path)
        context_image = load_image(context_image_path) if context_image_path and context_image_path.exists() else None
        images = [image] + ([context_image] if context_image is not None else [])

        content = [
            {"type": "image", "image": image},
            {"type": "text", "text": "第 1 张图是唯一待分类目标图片。先独立识别它本身，不能把后面的完整页面中的其他物品当成目标。"},
        ]
        if context_image is not None:
            content.extend([
                {"type": "image", "image": context_image},
                {"type": "text", "text": "第 2 张图是完整原方案页，只用于校验目标图的位置、作用和适用页面。"},
            ])
        content.append({"type": "text", "text": prompt})
        conversation = [
            {"role": "system", "content": [{"type": "text", "text": system_prompt}]},
            {"role": "user", "content": content},
        ]
        text_prompt = self.processor.apply_chat_template(conversation, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(text=text_prompt, images=images, return_tensors="pt")
        model_inputs = {key: value.to(self.device) for key, value in inputs.items() if torch.is_tensor(value)}
        stop_tokens = [self.tokenizer.eos_token_id]
        if hasattr(self.tokenizer, "eot_id"):
            stop_tokens.append(self.tokenizer.eot_id)

        started = time.perf_counter()
        from torch.nn.attention import SDPBackend, sdpa_kernel
        with self.inference_lock, torch.inference_mode(), sdpa_kernel([SDPBackend.FLASH_ATTENTION, SDPBackend.EFFICIENT_ATTENTION, SDPBackend.MATH]):
            outputs = self.model.generate(
                **model_inputs,
                max_new_tokens=160,
                do_sample=False,
                eos_token_id=stop_tokens,
                pad_token_id=self.tokenizer.pad_token_id,
                use_cache=True,
            )
        input_length = model_inputs["input_ids"].shape[1]
        self.last_timing = {
            "seconds": round(time.perf_counter() - started, 2),
            "input_tokens": int(input_length),
            "output_tokens": int(outputs.shape[1] - input_length),
            "image_size": [list(item.size) for item in images],
        }
        return self.tokenizer.decode(outputs[0, input_length:], skip_special_tokens=True).strip()


ENGINE = VisionEngine()


class VisionHandler(BaseHTTPRequestHandler):
    server_version = "SoftFurnishVision/0.1"

    def log_message(self, format: str, *args) -> None:
        print("[%s] %s" % (self.log_date_time_string(), format % args), flush=True)

    def send_json(self, value: object, status: int = 200) -> None:
        payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        if self.path == "/health":
            self.send_json(ENGINE.status())
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if self.path == "/shutdown":
            self.send_json({"ok": True, "shutting_down": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if self.path == "/unload":
            ENGINE.unload()
            self.send_json({"ok": True, "loaded": False})
            return
        if self.path != "/classify":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            image_path = Path(str(payload.get("image_path", ""))).resolve()
            if not image_path.exists() or not image_path.is_file():
                self.send_json({"error": "图片不存在"}, 400)
                return
            prompt = str(payload.get("prompt", "")).strip()
            if not prompt:
                self.send_json({"error": "分类提示不能为空"}, 400)
                return
            system_prompt = str(payload.get("system", "你是严谨的图片分类器。"))
            context_value = str(payload.get("context_image_path", "")).strip()
            context_path = Path(context_value).resolve() if context_value else None
            if context_path is not None and not context_path.exists():
                context_path = None
            text = ENGINE.classify(image_path, prompt, system_prompt, context_path)
            self.send_json({"text": text, "model": MODEL_PATH.name})
        except Exception as error:
            traceback.print_exc()
            self.send_json({"error": str(error)}, 500)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), VisionHandler)
    print(f"本地视觉服务已启动：http://{HOST}:{PORT}", flush=True)
    print(f"模型：{MODEL_PATH}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        ENGINE.unload()
        server.server_close()


if __name__ == "__main__":
    main()
