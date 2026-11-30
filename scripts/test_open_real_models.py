#!/usr/bin/env python3
"""Benchmark 3 top open-source photorealistic Anime->Real & 3D Digital Human models on Colab A100/G4.

Runs on 10_Gemini娘 (or any character via --ref) and outputs side-by-side comparison against MiniMax-H3:
  1) Qwen-Image-Edit-2511 (BF16) + lrzjason/Anything2Real (anything2real_2601_A_final_patched.safetensors)
  2) Qwen-Image-2.1 (BF16) + WarmBloodAban/Qwen2.1_Anything2RealCharacters.safetensors
  3) Z-Image-Turbo (BF16) photorealism refinement pass on H3 & Qwen2511 outputs (strips 2.5D plastic sheen)

Outputs saved to `CC/colab-ai-media/output/open_real_benchmark/` + `open_real_compare_grid.jpg`.
Automatically cleans each stage's temporary weights in `/content/ComfyUI/models/` (never touches H3 or Drive).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_CC_ROOT = Path("/content/drive/MyDrive/CC")
COMFY_DIR = Path("/content/ComfyUI")
COMFY_LOG = Path("/content/comfy_open_real_bench.log")

QWEN2511_WEIGHTS = [
    ("Comfy-Org/Qwen-Image-Edit", "split_files/diffusion_models/qwen_image_edit_2511_bf16.safetensors", "diffusion_models/qwen_image_edit_2511_bf16.safetensors"),
    ("Comfy-Org/Qwen-Image_ComfyUI", "split_files/text_encoders/qwen_2.5_vl_7b.safetensors", "text_encoders/qwen_2.5_vl_7b.safetensors"),
    ("Comfy-Org/Qwen-Image_ComfyUI", "split_files/vae/qwen_image_vae.safetensors", "vae/qwen_image_vae.safetensors"),
    ("lrzjason/Anything2Real", "anything2real_2601_A_final_patched.safetensors", "loras/anything2real_2601_A_final_patched.safetensors"),
]

QWEN21_WEIGHTS = [
    ("Comfy-Org/Qwen-Image-2.1", "diffusion_models/qwen_image_2.1_bf16.safetensors", "diffusion_models/qwen_image_2.1_bf16.safetensors"),
    ("Comfy-Org/Qwen-Image-2.1", "text_encoders/qwen3vl_8b_bf16.safetensors", "text_encoders/qwen3vl_8b_bf16.safetensors"),
    ("Comfy-Org/Qwen-Image-2.1", "vae/qwen_image_2.1_vae_bf16.safetensors", "vae/qwen_image_2.1_vae_bf16.safetensors"),
    ("WarmBloodAban/Qwen-Image-2.1-LoRAs", "Qwen2.1_Anything2RealCharacters.safetensors", "loras/Qwen2.1_Anything2RealCharacters.safetensors"),
]

ZIMAGE_WEIGHTS = [
    ("Comfy-Org/Z-Image-Turbo", "split_files/diffusion_models/z_image_turbo_bf16.safetensors", "diffusion_models/z_image_turbo_bf16.safetensors"),
    ("Comfy-Org/Z-Image-Turbo", "split_files/text_encoders/qwen_3_4b.safetensors", "text_encoders/qwen_3_4b.safetensors"),
    ("Comfy-Org/Z-Image-Turbo", "split_files/vae/ae.safetensors", "vae/ae.safetensors"),
]

PROMPT_REAL_2D_QWEN2511 = (
    "change the picture 1 to realistic photograph, full-body commercial studio portrait photograph of a real-life 20-year-old "
    "East Asian young woman cosplayer wearing the exact bespoke custom-tailored real fabric costume from picture 1. "
    "Shot on Canon EOS R5 with RF 85mm f/1.2L lens in a bright airy cool off-white seamless photography studio with ultra-soft "
    "diffused studio strobe lighting and gentle natural floor shadow beneath her shoes. "
    "Natural real human facial proportions and authentic porcelain-fair East Asian skin texture with fine pores, delicate rosy studio makeup, "
    "natural human eyes wearing realistic colored contacts (viewer's left eye magenta-red, viewer's right eye amber-gold, no neon glow), "
    "heavy natural gravity-draped wavy lavender-purple-to-pink cosplay wig resting naturally over her shoulders and back (NO floating anime hair), "
    "plush velvet cat ears headband with metallic four-pointed Gemini star clip, tailored deep navy satin cropped high-neck top with gold embroidery "
    "and four-pointed star emblem, white-and-navy wide-sleeve open outer coat, pleated navy shorts over soft layered white chiffon ruffles, "
    "delicate gold waist chain, dark thigh garter on viewer's left thigh only, white knit slouch socks, glossy purple iridescent platform shoes, "
    "fluffy faux-fur lavender cat tail. Graceful relaxed standing fashion model pose, authentic real DSLR film grain, 100% genuine photograph."
)

PROMPT_REAL_3D_QWEN2511 = (
    "change the picture 1 to realistic 3D CGI digital human character render, next-gen Unreal Engine 5 MetaHuman / Final Fantasy VII Remake "
    "cinematic lookdev full-body render of a gorgeous realistic young East Asian woman wearing the exact outfit from picture 1. "
    "Realistic adult/young-woman human skeletal anatomy and harmonious realistic 3D human face (STRICTLY NOT anime eyes, NOT BJD doll, NOT cartoon 3D), "
    "luminous realistic skin subsurface scattering with subtle micro-pores, realistic wet eye reflections (viewer's left eye magenta-red, right eye golden-amber), "
    "physically simulated XGen hair strands draped naturally by gravity over shoulders, ultra-detailed PBR silk, chiffon ruffles, gold metallic embroidery, "
    "and glossy iridescent platform shoes, standing naturally in a bright clean light-gray 3D lookdev studio with three-point softbox HDRI lighting and soft ground shadow."
)

PROMPT_REAL_2D_QWEN21 = (
    "Transform the anime character in image_1 into a breathtaking, 100% authentic full-body commercial studio photograph of a real-life "
    "20-year-old East Asian female fashion model wearing the exact custom-tailored real fabric costume from image_1. "
    "Shot on medium-format camera 85mm f/1.4 in a bright airy light-lavender-white seamless cyclorama studio with ultra-soft high-key lighting "
    "and soft contact shadow on the studio floor. Natural real human anatomy (~7-head real woman proportion), realistic human eye size with "
    "subtle natural sclera and realistic colored contacts (viewer's left eye magenta-red, viewer's right eye amber-gold), real skin micro-texture "
    "with delicate porcelain rosy makeup, heavy natural gravity-draped silky wavy lavender-to-pink wig (no floating gravity-defying anime hair), "
    "authentic sewn satin/chiffon/lace/gold-embroidery fabrics, plush cat ears and tail props, single thigh garter on viewer's left thigh only, "
    "white knit slouch socks and glossy iridescent platform shoes. Graceful relaxed natural fashion model standing pose. Authentic real DSLR photograph."
)

PROMPT_REAL_3D_QWEN21 = (
    "Transform the anime character in image_1 into a next-gen hyper-realistic 3D CGI digital human full-body lookdev render "
    "(Unreal Engine 5 MetaHuman / Final Fantasy VII Remake cinematic CG heroine quality) of a gorgeous realistic young East Asian woman "
    "wearing the exact costume from image_1. Realistic human facial and body anatomy (STRICTLY NOT anime face, NOT oversized anime eyes, NOT plastic doll), "
    "luminous porcelain subsurface-scattering skin with delicate realistic pores, physical XGen hair strands falling naturally by gravity, "
    "flagship PBR satin, lace, gold metal, and iridescent leather shaders, standing gracefully in a clean bright light-gray 3D lookdev studio "
    "with soft three-point HDRI lighting and subtle ground shadow."
)

PROMPT_ZIMAGE_REAL_2D = (
    "Candid unretouched full-body commercial studio fashion photograph of a real-life 20-year-old East Asian female model wearing a bespoke "
    "lavender-and-navy star-themed cosplay outfit with plush purple cat ears, long silky gravity-draped wavy lavender-to-pink wig, "
    "heterochromatic colored contact lenses (left eye red-magenta, right eye amber-gold), navy cropped top with gold-trimmed four-pointed star, "
    "white-and-navy wide-sleeve outer jacket, pleated navy shorts over white chiffon ruffles, single left thigh garter, white knit slouch socks, "
    "glossy purple platform shoes, and plush purple cat tail. Shot on Canon EOS R5 85mm f/1.4L in a bright airy light-gray seamless photo studio, "
    "ultra-soft high-key studio strobe lighting, authentic real human skin texture with subtle pores and delicate rosy makeup, realistic individual "
    "eyelashes and stray wig fibers, authentic fabric weave and natural creases, subtle optical lens grain, genuine real-world photograph."
)

PROMPT_ZIMAGE_REAL_3D = (
    "Flagship next-gen cinematic 3D CGI digital human full-body lookdev render (Unreal Engine 5 MetaHuman / Final Fantasy VII Remake quality) "
    "of a gorgeous realistic young East Asian woman wearing a bespoke lavender-and-navy star-themed costume with cat ears, gravity-draped wavy "
    "lavender-to-pink XGen groom hair, realistic heterochromatic eyes (left magenta, right amber-gold), navy cropped top with four-pointed star, "
    "white-and-navy wide-sleeve coat, white chiffon ruffles, left thigh garter, slouch socks, glossy iridescent platform shoes, and fluffy cat tail. "
    "Realistic human facial proportions (not anime, not BJD doll), soft subsurface-scattering skin with fine pores, crisp PBR cloth/metal/leather shaders, "
    "clean bright light-gray 3D studio cyclorama with soft HDRI three-point lighting."
)


def run_cmd(cmd: list[str], cwd: Path | None = None) -> None:
    print(">>>", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=True)


def http_json(url: str, data: dict | None = None, timeout: int = 60) -> dict:
    body = json.dumps(data).encode("utf-8") if data is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8").strip()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:2000]
        raise RuntimeError(f"HTTP {e.code} on {url}: {detail}") from e


def ensure_comfy_installed() -> None:
    if not COMFY_DIR.exists():
        run_cmd(["git", "clone", "--depth", "1", "https://github.com/comfyanonymous/ComfyUI.git", str(COMFY_DIR)])
    else:
        print(f"[COMFY] Already present at {COMFY_DIR}", flush=True)
    missing = []
    for mod in ("huggingface_hub", "hf_transfer", "PIL"):
        try:
            __import__(mod)
        except Exception:
            missing.append(mod)
    if missing or not (COMFY_DIR / ".deps_ok").exists():
        run_cmd([sys.executable, "-m", "pip", "install", "-q", "-r", str(COMFY_DIR / "requirements.txt")])
        run_cmd([sys.executable, "-m", "pip", "install", "-q", "comfy-aimdo", "comfy-kitchen", "huggingface_hub", "hf_transfer", "pillow"])
        (COMFY_DIR / ".deps_ok").write_text("ok")


def download_weights(specs: list[tuple[str, str, str]]) -> list[Path]:
    from huggingface_hub import hf_hub_download

    os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
    downloaded: list[Path] = []
    for repo_id, repo_file, rel_dst in specs:
        dst = COMFY_DIR / "models" / rel_dst
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_file() and dst.stat().st_size > 10_000_000:
            print(f"[REUSE] {dst.name} ({dst.stat().st_size/1e9:.2f} GB)", flush=True)
            continue
        t0 = time.time()
        print(f"[HF FAST] Downloading {dst.name} from {repo_id}...", flush=True)
        stage = Path("/content/dl_bench_stage")
        stage.mkdir(parents=True, exist_ok=True)
        local_f = Path(hf_hub_download(repo_id=repo_id, filename=repo_file, local_dir=str(stage)))
        shutil.move(str(local_f), str(dst))
        shutil.rmtree(stage, ignore_errors=True)
        elapsed = max(time.time() - t0, 1e-3)
        sz_gb = dst.stat().st_size / 1e9
        print(f"[READY] {dst.name} ({sz_gb:.2f} GB in {elapsed:.1f}s @ {sz_gb*1000/elapsed:.0f} MB/s)", flush=True)
        downloaded.append(dst)
    return downloaded


def cleanup_temp_weights(paths: list[Path]) -> None:
    for p in paths:
        if p.is_file() and not p.is_symlink() and str(p.resolve()).startswith("/content/ComfyUI/models/"):
            sz = p.stat().st_size / 1e9
            p.unlink()
            print(f"[CLEANUP] Freed {p.name} ({sz:.2f} GB)", flush=True)


class LogTailer:
    def __init__(self, log_path: Path):
        self.log_path = log_path
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _loop(self) -> None:
        pos = 0
        last_pct = ""
        while not self._stop.is_set():
            if self.log_path.exists():
                with open(self.log_path, "rb") as f:
                    f.seek(pos)
                    chunk = f.read()
                    pos = f.tell()
                if chunk:
                    text = chunk.decode("utf-8", errors="replace").replace("\r", "\n")
                    for line in text.splitlines():
                        s = line.strip()
                        if not s:
                            continue
                        if "%|" in s:
                            pct = s.split("%|", 1)[0].strip()
                            if pct == last_pct:
                                continue
                            last_pct = pct
                        if any(k in s for k in ("%|", "got prompt", "Prompt executed", "Loading", "ERROR", "Traceback", "OutOfMemoryError")):
                            print(f"  [comfy] {s}", flush=True)
            time.sleep(1.5)


def start_comfy(port: int = 8188) -> tuple[subprocess.Popen, LogTailer]:
    log_f = open(COMFY_LOG, "w")
    proc = subprocess.Popen(
        [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", str(port)],
        cwd=str(COMFY_DIR),
        stdout=log_f,
        stderr=subprocess.STDOUT,
    )
    tailer = LogTailer(COMFY_LOG)
    tailer.start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(90):
        try:
            http_json(f"{base}/system_stats")
            print("ComfyUI server ready!", flush=True)
            return proc, tailer
        except Exception:
            if proc.poll() is not None:
                tailer.stop()
                print(COMFY_LOG.read_text(errors="replace")[-3000:])
                raise RuntimeError("ComfyUI exited unexpectedly")
            time.sleep(2)
    tailer.stop()
    raise TimeoutError("ComfyUI did not start in 180s")


def stop_comfy(proc: subprocess.Popen, tailer: LogTailer) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proc.kill()
    tailer.stop()


def stage_input_image(src: Path, dst_name: str, target_wh: tuple[int, int] | None = None, max_side: int = 1664) -> str:
    from PIL import Image

    input_dir = COMFY_DIR / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    dst = input_dir / dst_name
    with Image.open(src) as im:
        im = im.convert("RGB")
        if target_wh is not None:
            im = im.resize(target_wh, Image.Resampling.LANCZOS)
        elif max(im.size) > max_side:
            scale = max_side / max(im.size)
            im = im.resize((max(64, round(im.width * scale)), max(64, round(im.height * scale))), Image.Resampling.LANCZOS)
        im.save(dst, format="PNG")
    return dst_name


def run_prompt(base: str, graph: dict[str, Any], label: str) -> tuple[Path, float]:
    t0 = time.time()
    res = http_json(f"{base}/prompt", {"prompt": graph})
    pid = res["prompt_id"]
    print(f"  [QUEUE] {label} (prompt_id={pid[:8]}...)", flush=True)
    last_hb = t0
    while True:
        hist = http_json(f"{base}/history/{pid}")
        if pid in hist:
            entry = hist[pid]
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(f"[{label}] ComfyUI error:\n{json.dumps(status, indent=2)}")
            for node_out in entry.get("outputs", {}).values():
                for img in node_out.get("images", []):
                    sub = img.get("subfolder", "")
                    p = COMFY_DIR / "output" / sub / img["filename"] if sub else COMFY_DIR / "output" / img["filename"]
                    return p, time.time() - t0
            raise RuntimeError(f"[{label}] No output image returned")
        now = time.time()
        if now - last_hb >= 10.0:
            print(f"  [WAIT] {label} elapsed={now - t0:.0f}s...", flush=True)
            last_hb = now
        time.sleep(1.5)


def build_qwen2511_a2r_graph(
    img_name: str,
    prompt_text: str,
    width: int,
    height: int,
    lora_strength: float,
    prefix: str,
    seed: int,
    steps: int = 28,
    cfg: float = 2.5,
) -> dict[str, Any]:
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_edit_2511_bf16.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_2.5_vl_7b.safetensors", "type": "qwen_image", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
        "4": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "anything2real_2601_A_final_patched.safetensors", "strength_model": lora_strength}},
        "5": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["4", 0], "shift": 3.0}},
        "6": {"class_type": "CFGNorm", "inputs": {"model": ["5", 0], "strength": 1.0}},
        "10": {"class_type": "LoadImage", "inputs": {"image": img_name}},
        "11": {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["2", 0], "prompt": prompt_text, "vae": ["3", 0], "image1": ["10", 0]}},
        "12": {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["2", 0], "prompt": "anime, 2d illustration, drawing, cartoon, bjd doll, plastic figurine, blurry, deformed", "vae": ["3", 0], "image1": ["10", 0]}},
        "13": {"class_type": "EmptySD3LatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "14": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["6", 0],
                "positive": ["11", 0],
                "negative": ["12", 0],
                "latent_image": ["13", 0],
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "15": {"class_type": "VAEDecode", "inputs": {"samples": ["14", 0], "vae": ["3", 0]}},
        "16": {"class_type": "SaveImage", "inputs": {"images": ["15", 0], "filename_prefix": prefix}},
    }


def build_qwen21_a2r_graph(
    img_name: str,
    prompt_text: str,
    resolution: int,
    lora_strength: float,
    prefix: str,
    seed: int,
    steps: int = 28,
    cfg: float = 1.0,
) -> dict[str, Any]:
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_2.1_bf16.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_8b_bf16.safetensors", "type": "qwen_image", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}},
        "4": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "Qwen2.1_Anything2RealCharacters.safetensors", "strength_model": lora_strength}},
        "10": {"class_type": "LoadImage", "inputs": {"image": img_name}},
        "11": {
            "class_type": "TextEncodeQwenImage21",
            "inputs": {
                "clip": ["2", 0],
                "prompt": prompt_text,
                "negative_prompt": "anime, 2d illustration, cartoon, bjd doll, plastic figurine, floating anime hair",
                "vae": ["3", 0],
                "resolution": resolution,
                "images.image_1": ["10", 0],
            },
        },
        "14": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["4", 0],
                "positive": ["11", 0],
                "negative": ["11", 1],
                "latent_image": ["11", 2],
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "15": {"class_type": "VAEDecode", "inputs": {"samples": ["14", 0], "vae": ["3", 0]}},
        "16": {"class_type": "SaveImage", "inputs": {"images": ["15", 0], "filename_prefix": prefix}},
    }


def build_zimage_refine_graph(
    img_name: str,
    prompt_text: str,
    denoise: float,
    prefix: str,
    seed: int,
    steps: int = 8,
) -> dict[str, Any]:
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_bf16.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b.safetensors", "type": "lumina2", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
        "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
        "10": {"class_type": "LoadImage", "inputs": {"image": img_name}},
        "11": {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["3", 0]}},
        "12": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt_text}},
        "13": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["12", 0]}},
        "14": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["4", 0],
                "positive": ["12", 0],
                "negative": ["13", 0],
                "latent_image": ["11", 0],
                "seed": seed,
                "steps": steps,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": denoise,
            },
        },
        "15": {"class_type": "VAEDecode", "inputs": {"samples": ["14", 0], "vae": ["3", 0]}},
        "16": {"class_type": "SaveImage", "inputs": {"images": ["15", 0], "filename_prefix": prefix}},
    }


def make_benchmark_grid(cc_root: Path, out_dir: Path) -> Path | None:
    from PIL import Image, ImageDraw, ImageFont

    h3_base = cc_root / "character-library" / "10_Gemini娘"
    whale_ref = cc_root / "colab-ai-media" / "config" / "style_refs" / "real_2d_style_single.jpg"

    rows = [
        (
            "Row 1: Real 2D Studio Portrait Comparison",
            [
                ("Target Style (Whale)", whale_ref),
                ("MiniMax-H3 (Prev)", h3_base / "real_2d/01_turnaround/A01_三视图_正面.png"),
                ("Qwen-Edit-2511 + A2R", out_dir / "01_qwen2511_a2r__real_2d.png"),
                ("Qwen-Image-2.1 + A2R", out_dir / "03_qwen21_a2r__real_2d.png"),
                ("Z-Image Refine (H3)", out_dir / "05_zimage_refine_h3__real_2d.png"),
                ("Z-Image Refine (Qwen)", out_dir / "06_zimage_refine_qwen__real_2d.png"),
            ],
        ),
        (
            "Row 2: Real 3D Digital Human Comparison",
            [
                ("MiniMax-H3 (Prev)", h3_base / "real_3d/01_turnaround/A01_三视图_正面.png"),
                ("Qwen-Edit-2511 + A2R 3D", out_dir / "02_qwen2511_a2r__real_3d.png"),
                ("Qwen-Image-2.1 + A2R 3D", out_dir / "04_qwen21_a2r__real_3d.png"),
                ("Z-Image Refine (3D)", out_dir / "07_zimage_refine_h3__real_3d.png"),
            ],
        ),
    ]

    cell_h = 820
    header_h = 44
    row_title_h = 36
    pad = 16
    font = ImageFont.load_default()
    rendered_rows: list[Image.Image] = []

    for rtitle, items in rows:
        tiles: list[Image.Image] = []
        for lbl, p in items:
            if not p.is_file():
                continue
            with Image.open(p) as im:
                im = im.convert("RGB")
                nw = max(64, int(round(im.width * (cell_h / im.height))))
                im = im.resize((nw, cell_h), Image.Resampling.LANCZOS)
            tile = Image.new("RGB", (nw, cell_h + header_h), (245, 245, 248))
            tile.paste(im, (0, header_h))
            draw = ImageDraw.Draw(tile)
            draw.rectangle([(0, 0), (nw, header_h)], fill=(28, 32, 44))
            draw.text((10, 14), lbl, fill=(255, 255, 255), font=font)
            tiles.append(tile)
        if not tiles:
            continue
        rw = sum(t.width for t in tiles) + pad * (len(tiles) + 1)
        rimg = Image.new("RGB", (rw, row_title_h + cell_h + header_h + pad), (255, 255, 255))
        draw = ImageDraw.Draw(rimg)
        draw.text((pad, 10), rtitle, fill=(30, 34, 48), font=font)
        x = pad
        for t in tiles:
            rimg.paste(t, (x, row_title_h))
            x += t.width + pad
        rendered_rows.append(rimg)

    if not rendered_rows:
        return None
    cw = max(r.width for r in rendered_rows)
    ch = sum(r.height for r in rendered_rows) + pad
    canvas = Image.new("RGB", (cw, ch), (255, 255, 255))
    y = 0
    for r in rendered_rows:
        canvas.paste(r, (0, y))
        y += r.height
    grid_path = out_dir / "open_real_compare_grid.jpg"
    canvas.save(grid_path, format="JPEG", quality=92)
    print(f"[GRID] Saved comparison grid -> {grid_path}", flush=True)
    return grid_path


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Benchmark Qwen-Image-Edit-2511+A2R, Qwen-Image-2.1+A2R, and Z-Image-Turbo.")
    p.add_argument("--cc-root", type=Path, default=DEFAULT_CC_ROOT)
    p.add_argument("--stages", default="qwen2511,qwen21,zimage", help="Comma-separated stages: qwen2511,qwen21,zimage")
    p.add_argument("--seed", type=int, default=20261127)
    p.add_argument("--keep-weights", action="store_true", help="Do not delete stage weights from local SSD after each stage.")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    cc_root: Path = args.cc_root
    out_dir = cc_root / "colab-ai-media" / "output" / "open_real_benchmark"
    anime_ref = cc_root / "ai-chan-sheets" / "参考原图" / "10_Gemini娘" / "原图_立绘_四角星猫耳.jpg"
    h3_real_2d = cc_root / "character-library" / "10_Gemini娘" / "real_2d" / "01_turnaround" / "A01_三视图_正面.png"
    h3_real_3d = cc_root / "character-library" / "10_Gemini娘" / "real_3d" / "01_turnaround" / "A01_三视图_正面.png"
    stages = [s.strip().lower() for s in args.stages.split(",") if s.strip()]

    if args.dry_run:
        assert anime_ref.is_file(), f"Missing {anime_ref}"
        json.dumps(build_qwen2511_a2r_graph("ref.png", PROMPT_REAL_2D_QWEN2511, 1024, 1664, 0.9, "t1", args.seed))
        json.dumps(build_qwen21_a2r_graph("ref.png", PROMPT_REAL_2D_QWEN21, 1280, 0.75, "t2", args.seed))
        json.dumps(build_zimage_refine_graph("ref.png", PROMPT_ZIMAGE_REAL_2D, 0.42, "t3", args.seed))
        print(f"[DRY-RUN OK] stages={stages} | anime_ref={anime_ref.name} | h3_real_2d_exists={h3_real_2d.is_file()}")
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    ensure_comfy_installed()
    anime_input = stage_input_image(anime_ref, "bench_gemini_anime.png", max_side=1664)
    results: list[dict[str, Any]] = []

    # Stage 1: Qwen-Image-Edit-2511 + Anything2Real 2601 A
    if "qwen2511" in stages:
        print("\n========== STAGE 1: Qwen-Image-Edit-2511 + Anything2Real 2601 A ==========", flush=True)
        dl = download_weights(QWEN2511_WEIGHTS)
        proc, tailer = start_comfy(8188)
        base = "http://127.0.0.1:8188"
        try:
            for fname, prompt_txt, lstr, s_off in [
                ("01_qwen2511_a2r__real_2d.png", PROMPT_REAL_2D_QWEN2511, 0.90, 0),
                ("02_qwen2511_a2r__real_3d.png", PROMPT_REAL_3D_QWEN2511, 0.75, 1),
            ]:
                g = build_qwen2511_a2r_graph(anime_input, prompt_txt, 1024, 1664, lstr, Path(fname).stem, args.seed + s_off)
                tmp_out, elapsed = run_prompt(base, g, fname)
                dst = out_dir / fname
                shutil.copy2(tmp_out, dst)
                os.sync()
                print(f"  [SAVED] {dst.name} in {elapsed:.1f}s", flush=True)
                results.append({"name": fname, "elapsed_sec": round(elapsed, 1)})
        finally:
            stop_comfy(proc, tailer)
            if not args.keep_weights:
                cleanup_temp_weights(dl)

    # Stage 2: Qwen-Image-2.1 + Qwen2.1_Anything2RealCharacters
    if "qwen21" in stages:
        print("\n========== STAGE 2: Qwen-Image-2.1 + Anything2RealCharacters ==========", flush=True)
        dl = download_weights(QWEN21_WEIGHTS)
        proc, tailer = start_comfy(8188)
        base = "http://127.0.0.1:8188"
        try:
            for fname, prompt_txt, lstr, s_off in [
                ("03_qwen21_a2r__real_2d.png", PROMPT_REAL_2D_QWEN21, 0.75, 10),
                ("04_qwen21_a2r__real_3d.png", PROMPT_REAL_3D_QWEN21, 0.65, 11),
            ]:
                g = build_qwen21_a2r_graph(anime_input, prompt_txt, 1280, lstr, Path(fname).stem, args.seed + s_off)
                tmp_out, elapsed = run_prompt(base, g, fname)
                dst = out_dir / fname
                shutil.copy2(tmp_out, dst)
                os.sync()
                print(f"  [SAVED] {dst.name} in {elapsed:.1f}s", flush=True)
                results.append({"name": fname, "elapsed_sec": round(elapsed, 1)})
        finally:
            stop_comfy(proc, tailer)
            if not args.keep_weights:
                cleanup_temp_weights(dl)

    # Stage 3: Z-Image-Turbo photorealism texture refinement pass
    if "zimage" in stages:
        print("\n========== STAGE 3: Z-Image-Turbo Photorealism Refine Pass ==========", flush=True)
        dl = download_weights(ZIMAGE_WEIGHTS)
        proc, tailer = start_comfy(8188)
        base = "http://127.0.0.1:8188"
        try:
            qwen_2d_out = out_dir / "01_qwen2511_a2r__real_2d.png"
            z_jobs = []
            if h3_real_2d.is_file():
                z_jobs.append(("05_zimage_refine_h3__real_2d.png", h3_real_2d, PROMPT_ZIMAGE_REAL_2D, 0.44, 20))
            if qwen_2d_out.is_file():
                z_jobs.append(("06_zimage_refine_qwen__real_2d.png", qwen_2d_out, PROMPT_ZIMAGE_REAL_2D, 0.36, 21))
            if h3_real_3d.is_file():
                z_jobs.append(("07_zimage_refine_h3__real_3d.png", h3_real_3d, PROMPT_ZIMAGE_REAL_3D, 0.48, 22))
            for fname, src_img, prompt_txt, dn, s_off in z_jobs:
                in_name = stage_input_image(src_img, f"z_in_{s_off}.png", target_wh=(1024, 1664))
                g = build_zimage_refine_graph(in_name, prompt_txt, dn, Path(fname).stem, args.seed + s_off)
                tmp_out, elapsed = run_prompt(base, g, fname)
                dst = out_dir / fname
                shutil.copy2(tmp_out, dst)
                os.sync()
                print(f"  [SAVED] {dst.name} in {elapsed:.1f}s", flush=True)
                results.append({"name": fname, "elapsed_sec": round(elapsed, 1)})
        finally:
            stop_comfy(proc, tailer)
            if not args.keep_weights:
                cleanup_temp_weights(dl)

    grid = make_benchmark_grid(cc_root, out_dir)
    manifest = {"created_at": time.strftime("%Y-%m-%d %H:%M:%S"), "results": results, "grid": str(grid) if grid else None}
    (out_dir / "benchmark_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    os.sync()
    print("\nALL OPEN-SOURCE REAL BENCHMARKS DONE! ->", out_dir, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
