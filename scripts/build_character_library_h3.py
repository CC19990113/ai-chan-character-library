#!/usr/bin/env python3
"""Build the unified multi-style AI Character Asset Library using MiniMax-H3-Image (BF16).

Reads all 20 character specs from `CC/ai-chan-sheets` and outputs a standardized, reusable
character library under `CC/character-library/`:

  CC/character-library/
    ├── library_index.json
    └── <char_slug>/
        ├── character.json
        ├── anime_2d/   (2D Anime character sheet — crisp lineart & cel/soft shading)
        ├── anime_3d/   (3D Anime CG model render — UE5/Blender high-poly PBR render)
        ├── anime_q/    (Chibi / Q-version 2-2.5 head proportion anime sheet)
        ├── real_2d/    (Photorealistic studio portrait sheet — clean light-gray/white cyclorama)
        ├── real_3d/    (Photorealistic 3D digital human render — MetaHuman/Arnold PBR model)
        └── meshes/     (Reserved for stage-2 .glb 3D mesh exports via export_character_glb.py)

Within each style folder:
  - 01_turnaround/   (A01 front, A02 left, A03 back — chained from A01 for 100% identity lock)
  - 02_expressions/  (B01..B08 — anchored on A01 head/shoulder crop with lower-body prompt stripped)
  - 03_outfits/      (C01..C04 — enlarged standalone garment pieces)
  - 04_details/      (D01..D07 — enlarged macro detail shots of accessories/props)
  - sheet_overview.jpg  (Studio layout card: 3 turnarounds left + main close-up & 4 macro details right)
  - all_assets_sheet.jpg (Full 22-asset QA contact sheet)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_CC_ROOT = Path("/content/drive/MyDrive/CC")
COMFY_DIR = Path("/content/ComfyUI")
COMFY_LOG = Path("/content/comfy_char_lib_h3.log")

MINIMAX_WEIGHTS = [
    (
        "MiniMax-H3-Image/diffusion_models/minimax_h3_image_pruned_bf16.safetensors",
        "diffusion_models/minimax_h3_image_pruned_bf16.safetensors",
        "Comfy-Org/MiniMax-H3-Image",
        "diffusion_models/minimax_h3_image_pruned_bf16.safetensors",
    ),
    (
        "MiniMax-H3-Image/text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
        "text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
        "Comfy-Org/MiniMax-H3-Image",
        "text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
    ),
    (
        "MiniMax-H3-Image/vae/minimax_h3_image_vae_fp16.safetensors",
        "vae/minimax_h3_image_vae_fp16.safetensors",
        "Comfy-Org/MiniMax-H3-Image",
        "vae/minimax_h3_image_vae_fp16.safetensors",
    ),
]

GROUP_SUBDIR = {
    "A": "01_turnaround",
    "B": "02_expressions",
    "C": "03_outfits",
    "D": "04_details",
}

ALL_STYLES = ("anime_2d", "anime_3d", "anime_q", "real_2d", "real_3d")

STYLE_PROFILES: dict[str, dict[str, str]] = {
    "anime_2d": {
        "category": "anime",
        "label": "动漫 2D",
        "bg": "纯白无纹理背景（#FFFFFF），柔和均匀棚拍平光，无环境场景，无文字、无标尺、无水印、无拼贴网格。",
        "turnaround_style": (
            "【渲染风格：精细日系 2D 动漫设定图】沿用原画高水准日系二次元插画风格，清晰干净的细线稿、柔和通透的薄涂赛璐璐光影、明亮发丝高光与精细服饰纹理；"
            "保持原始少女身形比例与五官特征，不改成写实照片或 3D 渲染。"
        ),
        "expression_style": (
            "【渲染风格：精细日系 2D 动漫表情特写】清晰细线稿、柔和薄涂上色、通透眼神光，与参考图完全同一画师、同一脸型与配色。"
        ),
        "detail_style": (
            "【渲染风格：精细日系 2D 动漫设定单品放大图】清晰干净的二次元线稿与柔和薄涂，纹样、刺绣、蕾丝、金属边缘极度锐利清晰，独立居中放大展示。"
        ),
    },
    "anime_3d": {
        "category": "anime",
        "label": "动漫 3D 建模",
        "bg": "纯白至极浅灰纯净无影棚背景，三点柔光棚拍照明，无环境场景，无文字、无标尺、无水印、无拼贴网格。",
        "turnaround_style": (
            "【渲染风格：高精度日系 3D 动漫角色建模渲染】Unreal Engine 5 / Blender Cycles 顶级日系 3D 动漫 CG 角色高模（类似次世代二次元 3D 旗舰游戏/动画电影角色资产），"
            "精致立体五官与柔和次表面散射（SSS）细腻肌肤，一根根清晰塑形的立体发束，真实 PBR 材质区分（丝绸缎面、哑光布料、蕾丝、金属金边与虹彩宝石光泽），"
            "边缘平滑无锯齿、结构严谨适合后续 3D 网格重建，正面/侧面/背面完全统一的 3D 角色模型。"
        ),
        "expression_style": (
            "【渲染风格：高精度日系 3D 动漫角色面部特写渲染】UE5 / Blender Cycles 高模 3D 动漫 CG 渲染，次表面散射细腻肌肤、立体通透晶莹瞳孔与睫毛、精致立体发丝，与参考 3D 模型完全同一张脸。"
        ),
        "detail_style": (
            "【渲染风格：高精度 3D 动漫道具/服装资产棚拍微距渲染】UE5 / Blender Cycles PBR 3D 资产独立展示，精确立体厚度、金属倒角高光、织物法线纹理与宝石折射，白底无影棚微距居中放大，适合作为 3D 装备参考。"
        ),
    },
    "anime_q": {
        "category": "anime",
        "label": "动漫 Q 版",
        "bg": "纯白无纹理背景（#FFFFFF），明亮柔和均匀平光，无环境场景，无文字、无标尺、无水印、无拼贴网格。",
        "turnaround_style": (
            "Adorable 2.5-head-tall Japanese Chibi / Nendoroid character illustration (STRICTLY chibi proportions: short stubby cute legs, "
            "tiny rounded hands, compact plump A-line outfit silhouette, cute round cheeks with a moderately-sized balanced chibi head — "
            "NOT tall anime proportions, NOT giant deformed balloon head). Clean, smooth, slightly thick soft dark-colored outlines like "
            "high-end Japanese acrylic standee / sticker merchandise art, bright crisp flat/soft cel shading, big glossy expressive eyes "
            "with cute star highlights and soft pink blush.\n"
            "【渲染风格：精致日系 2.5 头身萌系 Q 版立绘（参考粘土人/徽章周边比例）】务必将原角色的修长身材彻底重塑为小短腿、小圆手、饱满可爱的 2.5 头身萌系 Q 版比例（头部圆润适中不畸形巨大，腿短而可爱），"
            "采用干净顺滑、略带均匀粗度的深色彩色描边与清透软糯平涂渐变，完整保留原角色全部标志发色、兽耳/头饰、异色瞳左右关系与服饰纹样。"
        ),
        "expression_style": (
            "Cute Japanese Chibi character bust close-up matching <Picture 1> exactly: balanced cute round chibi face, clean slightly thick "
            "soft dark colored outlines, bright glossy eyes, soft pink blush, crisp flat/soft cel shading.\n"
            "【渲染风格：精致日系 Q 版表情特写】保持与 <Picture 1> 完全一致的萌系圆润 Q 版画风、柔和深色彩色线稿与明亮上色。"
        ),
        "detail_style": (
            "Cute Japanese Chibi-proportioned standalone accessory/outfit item illustration matching the art style of <Picture 1>: slightly "
            "chunky adorable silhouette, clean smooth dark-colored outlines, crisp cel shading, centered enlarged on pure white background.\n"
            "【渲染风格：精致 Q 版风服装/道具单品放大图】保留全部核心纹样与配色，清晰柔和深色彩色线稿配干净明快薄涂，纯白底居中放大。"
        ),
    },
    "real_2d": {
        "category": "real",
        "label": "真人 2D 棚拍定妆",
        "bg": "High-key dreamy light-lavender-white seamless photography studio background with ultra-soft diffused beauty lighting, airy luminous atmosphere, and delicate soft floor shadow under the shoes. NO dark shadows, NO outdoor clutter, NO text, NO watermark, NO multi-panel collage.",
        "turnaround_style": (
            "Dreamy high-key Japanese/East-Asian studio fashion cosplay lookbook photograph of an extraordinarily pretty, delicate young East Asian woman "
            "(early twenties, ethereal idol-like beauty with porcelain-fair luminous skin, soft rosy blush under expressive bright almond eyes, gentle airy bangs, "
            "sweet natural radiant smile, delicate refined jawline). "
            "Shot on a medium-format camera with 85mm f/1.4 lens in a bright airy cool-tinted off-white cyclorama studio with ultra-soft wrap-around high-key diffused light "
            "(matching the exact ethereal photography aesthetic, luminous porcelain-skin color grading, soft airy glow, graceful natural feminine model pose, "
            "and luxury couture fabric rendering of <Picture 2>, while 100% of the character design, hair color, ears/tail, heterochromia, and outfit come strictly from <Picture 1>). "
            "LUXURY REALISM & POSE: Graceful, relaxed, natural fashion model posture (NOT stiff military T-pose, NOT rigid spread fingers); flowing silky realistic long wig with soft feathery curls, "
            "bespoke couture real-fabric costume with lush soft drapes, delicate chiffon ruffles, crisp satin sheen, fine gold embroidery, sheer white stockings/socks, and glossy polished shoes. "
            "100% genuine high-end Japanese studio beauty photography — NOT anime 2D drawing, NOT BJD doll, NOT cheap rigid mannequin, NOT harsh yellowish lighting.\n"
            "【核心美学：对标高调清透唯美日系/国风美少女商业棚拍写真】肤色通透冷白细腻（绝不暗黄发灰）、妆面清甜精致如顶级偶像/cosplay写真模特、柔美空气感高调棚光与轻盈发丝光泽；"
            "体态自然优雅柔和（严禁呆板立正军姿与僵硬摊手），服装全部呈现高级定制真丝/雪纺/蕾丝/刺绣/漆皮质感。"
        ),
        "expression_style": (
            "Dreamy high-key studio beauty close-up photograph (head and shoulders portrait) of the EXACT SAME ethereal young East Asian female model from <Picture 1>. "
            "Luminous porcelain-fair real human skin with delicate translucent blush, bright sparkling expressive eyes with exact left/right eye colors, soft wispy bangs, "
            "gentle airy high-key studio glow, silky hair strands, refined Japanese magazine portrait photography. Strictly real human photography — NOT anime, NOT doll.\n"
            "【渲染风格：高调清透唯美日系美少女棚拍面部特写】必须与 <Picture 1> 是同一位冷白通透清甜真人少女模特，柔美空气光影与精致妆容。"
        ),
        "detail_style": (
            "High-key luxury studio macro still-life photograph of the single bespoke couture garment/accessory/prop from <Picture 1>, "
            "shot with a 100mm macro lens in a bright airy off-white studio with soft luminous diffused light. "
            "Show exquisite real chiffon ruffles, satin sheen, fine metallic gold embroidery, glossy resin/gem star accents, or soft plush faux fur. "
            "NO person or face in frame, centered and enlarged cleanly.\n"
            "【渲染风格：高调洁净商业棚拍高定实物微距静物摄影】精致真实面料/蕾丝/刺绣/金属/漆皮微距特写，通透柔光，无人物出镜，居中放大。"
        ),
    },
    "real_3d": {
        "category": "real",
        "label": "真人 3D 数字人建模",
        "bg": "High-key luminous pale-gray-white 3D lookdev cyclorama studio background with cinematic soft three-point HDRI beauty lighting, delicate rim light, and soft ground shadow. NO dark muddy shadows, NO text, NO watermark, NO collage.",
        "turnaround_style": (
            "Exquisite next-gen cinematic 3D CGI digital human character render (Final Fantasy VII Remake Tifa/Aerith & Stellar Blade / Unreal Engine 5 flagship Asian heroine lookdev quality) "
            "recreating the exact character design and outfit from <Picture 1> as a breathtakingly beautiful young East Asian 3D digital heroine. "
            "AESTHETIC & REALISM: Harmonious, gorgeous East Asian realistic 3D female face with soft luminous porcelain-fair subsurface-scattering (SSS) skin, "
            "expressive crystal-clear 3D eyes with soft realistic lashes, delicate youthful beauty (STRICTLY avoid uncanny valley, avoid harsh rough aged skin, avoid rigid anime doll proportions), "
            "graceful natural relaxed heroine standing posture (NOT stiff awkward T-pose), airy ultra-fine XGen/Groom flowing 3D hair strands, "
            "and luxury physically-based PBR 3D silk/chiffon/embroidery/metallic/iridescent leather materials lit by bright airy high-key 3D studio lighting "
            "(matching the luminous color harmony and graceful studio elegance of <Picture 2>, while clearly rendered as a sculpted next-gen 3D CGI digital human model).\n"
            "【核心美学：顶级次世代唯美写实 3D 美少女数字人（类似 FF7 重制版蒂法/爱丽丝、剑星级电影 CG LookDev）】绝美和谐的写实 3D 东亚少女五官（彻底远离恐怖谷与粗糙灰暗肌理），"
            "柔和通透冷白次表面散射肌肤、轻盈细腻 3D 毛发 Groom、高定 PBR 织物金属光泽、自然优雅微倾站姿与明亮高调 3D 棚光。"
        ),
        "expression_style": (
            "Exquisite next-gen cinematic 3D CGI digital human head-and-shoulders beauty close-up (FF7 Remake / UE5 flagship heroine lookdev) "
            "of the EXACT SAME gorgeous young East Asian 3D heroine from <Picture 1>. Luminous soft porcelain SSS skin, crystal-clear expressive realistic 3D eyes, "
            "delicate lashes, silky XGen hair strands, high-key soft studio beauty lighting. Zero uncanny valley, clearly high-end realistic 3D CGI.\n"
            "【渲染风格：顶级次世代唯美写实 3D 美少女面部特写】与 <Picture 1> 完全同一张绝美 3D 数字人脸孔，清透柔和 SSS 肌肤与明亮高调棚光。"
        ),
        "detail_style": (
            "Flagship next-gen 3D PBR couture garment/prop asset lookdev render (Maya Arnold / Marmoset Toolbag 4) of the single item from <Picture 1>, "
            "enlarged and centered on a bright airy off-white studio background with luminous soft studio lighting, showcasing clean 3D geometry, silk/lace micro-normals, "
            "metallic gold sheen, and iridescent shader reflections. NO person in frame.\n"
            "【渲染风格：顶级次世代 3D PBR 高定装备/服装资产微距渲染】明亮清透高调 3D 棚拍光影，立体结构与材质细节极度精致，居中放大。"
        ),
    },
}

# Sentences in original repo prompts that hard-lock 2D anime style, anime proportions, or flat sheet look
STYLE_LOCK_PATTERNS = [
    re.compile(r"沿用原图[^。\n]*?(?:塑料玩偶|照片|真实感|写实|3D)[^。\n]*?[。.]?"),
    re.compile(r"不要改成照片[^。\n]*?[。.]?"),
    re.compile(r"不改成照片[^。\n]*?[。.]?"),
    re.compile(r"纯白无纹理背景[^。\n]*?每张图只绘制本任务指定的一个对象或视图[。.]?"),
    re.compile(r"角色身份唯一来自[^。\n]*?[。.]"),
    re.compile(r"娇小活泼的少女体型[。.]?"),
]

# Stiff T-pose / rigid mannequin phrases that ruin real-life fashion studio photography
STIFF_POSE_PATTERNS = [
    re.compile(r"镜头正交[、，,]?无透视夸张[，,。.]?"),
    re.compile(r"人物竖直站立[、，,]?双脚自然平行[，,。.]?"),
    re.compile(r"双臂自然垂落并稍向外分开[，,。.]?"),
    re.compile(r"手指自然伸展[（(][^）)]*[）)][，,。.]?"),
    re.compile(r"手指自然伸展[，,。.]?"),
    re.compile(r"改为中性的设定图站姿[）)]?[，,。.]?"),
    re.compile(r"平静温和的微笑[（(][^）)]*[）)][，,。.]?"),
]

REAL_GRACEFUL_POSE = {
    "A01": (
        "【正面模特站姿】采用与 <Picture 2> 同款优雅自然的日系时尚美少女棚拍站姿：身体自然放松微带曲线、双腿纤细自然轻并或优雅微微交错、"
        "双手自然轻柔垂落或轻拢在身前（绝不僵硬立正或僵硬张开五指）、头部微微俏皮轻倾、清甜灵动微笑直视镜头，全身从头顶到鞋底完整入画。"
    ),
    "A02": (
        "【左侧优雅回眸站姿】保持与 <Picture 1> 完全同一位绝美真人少女与同一套实体定制服装、同样高调冷白清透棚光："
        "身体自然侧转向画面左侧完整展示侧面剪裁、长发垂坠与身后尾巴，头部柔和自然微转向镜头甜美回眸，双臂自然轻垂放松，全身完整入画。"
    ),
    "A03": (
        "【背面优雅站姿】保持与 <Picture 1> 完全同一位真人少女、同一套实体定制服装与同样高调冷白清透棚光："
        "标准优雅背面全身站立，长发自然披散垂坠、后背服装细节/腰带/尾巴与鞋跟清晰完整入画，姿态柔和自然不僵硬。"
    ),
}

# Styles whose A01 breaks out of 2D anime proportions/domain (disconnect VAE pixel lock on A01 so
# Qwen3-VL preserves every design detail while DiT freely renders true human / true 2.5-head chibi anatomy;
# then A02/A03/B/C/D re-enable VAE anchored on the generated domain-native A01!)
CROSS_DOMAIN_A01_STYLES = {"real_2d", "real_3d", "anime_q"}
REAL_STYLE_REF_REL = Path("colab-ai-media/config/style_refs/real_2d_style_single.jpg")


@dataclass
class CharacterSpec:
    slug: str
    display_name: str
    sheet_dir: Path
    ref_dir: Path
    primary_ref: Path
    preview_sheet: Path
    section_views: dict[str, Path]  # "A"/"B"/"C"/"D" -> viewing jpg
    prompts: list[dict[str, Any]]   # sorted 22 task dicts


def resolve_primary_ref(ai_chan_root: Path, sheet_dir: Path, manifest: dict[str, Any]) -> Path:
    """Robustly locate the best primary character illustration for any of the 20 characters."""
    pref = manifest.get("primary_reference", "")
    if pref and not pref.startswith("<"):
        cand = ai_chan_root / pref
        if cand.is_file():
            return cand

    # Determine source reference directory (handles 12_DeepSeek娘_Q版冬装 nested variants)
    rel = sheet_dir.relative_to(ai_chan_root / "设定图")
    top_char_name = rel.parts[0]
    ref_dir = ai_chan_root / "参考原图" / top_char_name

    # If pref had a placeholder like "<角色工程>/00_参考原图/原图_立绘_记者与海螺.jpg", match by basename
    if pref:
        base_name = Path(pref).name
        cand = ref_dir / base_name
        if cand.is_file():
            return cand

    # Search image files in ref_dir with priority heuristics
    img_exts = {".png", ".jpg", ".jpeg", ".webp"}
    imgs = [p for p in sorted(ref_dir.iterdir()) if p.is_file() and p.suffix.lower() in img_exts] if ref_dir.is_dir() else []
    if not imgs:
        # Fallback to full preview sheet
        prev = sheet_dir / "完整设定图_浏览预览.jpg"
        if prev.is_file():
            return prev
        raise FileNotFoundError(f"No reference image found for {sheet_dir}")

    # Priority: exact variant stem match -> 立绘+全身 -> 立绘 -> 来源原图 -> 三视图 -> largest file
    variant_stem = rel.parts[-1]
    for p in imgs:
        if p.stem == variant_stem:
            return p
    for kw in ("立绘_全身", "立绘", "来源原图", "三视图", "参考图_白底"):
        matches = [p for p in imgs if kw in p.name]
        if matches:
            return max(matches, key=lambda x: x.stat().st_size)
    return max(imgs, key=lambda x: x.stat().st_size)


def discover_section_views(sheet_dir: Path) -> dict[str, Path]:
    vdir = sheet_dir / "便于查看"
    out: dict[str, Path] = {}
    if not vdir.is_dir():
        return out
    patterns = {
        "A": "*01_三视图*查看用*",
        "B": "*02_表情*查看用*",
        "C": "*03_服装*查看用*",
        "D": "*04_道具细节*查看用*",
    }
    for grp, pat in patterns.items():
        hits = sorted(vdir.glob(pat))
        if hits:
            out[grp] = hits[0]
    return out


def discover_characters(ai_chan_root: Path, filters: list[str] | None = None) -> list[CharacterSpec]:
    """Fast 2-level discovery (avoids slow recursive rglob over Google Drive FUSE)."""
    specs: list[CharacterSpec] = []
    sheet_root = ai_chan_root / "设定图"
    skip_dirs = {"提示词", "生成记录", "便于查看", "原图切片", "__pycache__"}

    # Collect manifest dirs within depth <= 2 without traversing prompt/log/image subdirs
    manifest_paths: list[Path] = []
    for top in sorted(sheet_root.iterdir()):
        if not top.is_dir() or top.name.startswith("."):
            continue
        # Early filter by top directory name when --chars is specified (huge speedup on Drive FUSE!)
        if filters and not any(f in top.name for f in filters):
            continue
        direct = top / "制作清单.json"
        if direct.is_file():
            manifest_paths.append(direct)
        else:
            for sub in sorted(top.iterdir()):
                if not sub.is_dir() or sub.name.startswith(".") or sub.name in skip_dirs:
                    continue
                sub_m = sub / "制作清单.json"
                if sub_m.is_file():
                    manifest_paths.append(sub_m)

    for mpath in manifest_paths:
        cdir = mpath.parent
        rel = cdir.relative_to(sheet_root)
        slug = "__".join(rel.parts)  # e.g. 12_DeepSeek娘_Q版冬装__冬装小肥鱼
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        display_name = manifest.get("character", slug)
        if filters and not any(f in slug or f in display_name for f in filters):
            continue
        primary_ref = resolve_primary_ref(ai_chan_root, cdir, manifest)
        preview = cdir / "完整设定图_浏览预览.jpg"
        if not preview.is_file():
            preview = primary_ref
        section_views = discover_section_views(cdir)
        pdir = cdir / "提示词"
        prompts: list[dict[str, Any]] = []
        for pf in sorted(pdir.glob("*.json")):
            pdata = json.loads(pf.read_text(encoding="utf-8"))
            tid = pdata.get("id", pf.stem)
            grp = tid[0].upper()
            prompts.append(
                {
                    "id": tid,
                    "group_letter": grp,
                    "group": pdata.get("group", GROUP_SUBDIR.get(grp, "misc")),
                    "size_orig": pdata.get("size", "1536x1536"),
                    "prompt_raw": pdata["prompt"].strip(),
                    "source_json": str(pf.relative_to(ai_chan_root)),
                }
            )
        specs.append(
            CharacterSpec(
                slug=slug,
                display_name=display_name,
                sheet_dir=cdir,
                ref_dir=ai_chan_root / "参考原图" / rel.parts[0],
                primary_ref=primary_ref,
                preview_sheet=preview,
                section_views=section_views,
                prompts=prompts,
            )
        )
    return specs


def split_identity_and_task(raw_prompt: str) -> tuple[str, str]:
    """Split repo prompt into (character_identity_paragraph, task_specific_paragraph)."""
    if "\n" in raw_prompt:
        parts = [p.strip() for p in raw_prompt.split("\n") if p.strip()]
        if len(parts) >= 2:
            return parts[0], "\n".join(parts[1:])
    idx = raw_prompt.find("本次只绘制")
    if idx > 0:
        return raw_prompt[:idx].strip(), raw_prompt[idx:].strip()
    return "", raw_prompt


def strip_style_locks(text: str, relax_stiff_pose: bool = False) -> str:
    cleaned = text
    for pat in STYLE_LOCK_PATTERNS:
        cleaned = pat.sub("", cleaned)
    if relax_stiff_pose:
        for pat in STIFF_POSE_PATTERNS:
            cleaned = pat.sub("", cleaned)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def target_size_for_task(group_letter: str, style: str, orig_size: str) -> tuple[int, int]:
    """Return H3-friendly (width, height) multiples of 32 within sweet-spot pixel area."""
    if group_letter == "A":
        # Full-body turnaround: 3:5 vertical (Q-version uses balanced 4:5 like reference)
        if style == "anime_q":
            return (1536, 1920)
        return (1536, 2560)
    if group_letter == "B":
        return (1536, 1536)
    # C (outfits) and D (enlarged details): square 1536x1536 for crisp zoomed detail
    if "x" in orig_size:
        try:
            w, h = [int(v) for v in orig_size.lower().split("x", 1)]
            if w > h * 1.3:
                return (1920, 1440)
            if h > w * 1.3:
                return (1440, 1920)
        except ValueError:
            pass
    return (1536, 1536)


def compose_h3_prompt(task: dict[str, Any], style: str, has_second_ref: bool, second_ref_is_style: bool = False) -> str:
    """Build style-adapted, leak-free MiniMax-H3-Image prompt for A/B/C/D tasks."""
    prof = STYLE_PROFILES[style]
    is_real = style in ("real_2d", "real_3d")
    grp = task["group_letter"]
    tid = task["id"]
    identity, task_body = split_identity_and_task(task["prompt_raw"])
    identity_clean = strip_style_locks(identity, relax_stiff_pose=is_real)
    task_clean = strip_style_locks(task_body, relax_stiff_pose=is_real)

    if grp == "A":
        if tid.startswith("A01"):
            if second_ref_is_style:
                ref_anchor = (
                    "【双图分工（严格遵守）】\n"
                    "- <Picture 1> = 唯一角色设计来源：100% 还原 <Picture 1> 的角色发型、发色、兽耳/尾巴、左右异色瞳、发饰徽记与整套服装结构配色；\n"
                    "- <Picture 2> = 仅作摄影美学/棚拍光影/通透清甜少女妆面/高定面料与优雅站姿参考（绝不照搬 <Picture 2> 的蓝发、女仆装或鲸鱼元素！）。\n"
                    "请严格生成一张单人全身正面照（严禁拼贴多视角网格）。"
                )
            elif has_second_ref:
                ref_anchor = "严格以 <Picture 1> 的角色原始立绘为核心人设身份，参考 <Picture 2> 的三视图结构与完整设定细节，将角色转换并重绘为下方指定风格的严格正面全身设定图。"
            else:
                ref_anchor = "严格以 <Picture 1> 的角色原始立绘为核心人设身份，将角色转换并重绘为下方指定风格的严格正面全身设定图。"
        else:
            ref_anchor = (
                "严格锁定 <Picture 1> 中同一位角色的脸型、五官、清透冷白妆面、材质质感、发色、服饰剪裁与高调棚拍光影（必须 100% 是同一个人、同一套实体服装与同一影棚光线），"
                "同时参考 <Picture 2> 对应角度的侧/背面造型结构，完成本次指定角度的全身图。"
                if has_second_ref
                else "严格锁定 <Picture 1> 中同一位角色的脸型、清透冷白妆面、材质、服饰与高调棚拍光影（100% 同一个人同一套衣服），完成本次指定角度的全身图。"
            )
        pose_override = REAL_GRACEFUL_POSE.get(tid[:3], "") if is_real else ""
        parts = [prof["turnaround_style"], ref_anchor, pose_override, identity_clean, task_clean, prof["bg"]]
        return "\n".join(p for p in parts if p)

    if grp == "B":
        # CRITICAL FIX: Strip full-body identity paragraph so H3 strictly renders head+shoulders bust close-up!
        return (
            f"{prof['expression_style']}\n"
            "【严格构图锁定】只参考 <Picture 1> 的头肩特写角色身份、五官脸型、瞳色左右关系、发型发饰、耳饰、领口与渲染风格。"
            "画面必须严格限定在头部与肩胸近景特写（胸口以上），绝对禁止画出腰部、裙子、双腿、鞋子、猫尾/尾巴或全身！\n"
            f"{task_clean}\n"
            f"{prof['bg']}"
        )

    # C (enlarged garment pieces) & D (enlarged prop/accessory details)
    ref_anchor = (
        "严格参考 <Picture 1> 中该角色身上对应部件的材质、配色与渲染风格，并结合 <Picture 2> 的拆解结构，单独放大居中绘制本次指定的单品/细节特写；绝对禁止出现人物脸部或人体，绝对禁止拼贴多个物件。"
        if has_second_ref
        else "严格参考 <Picture 1> 中该角色身上对应部件的外观、配色与材质质感，单独放大居中绘制本次指定的单品/细节特写；绝对禁止出现人物或人体。"
    )
    return f"{prof['detail_style']}\n{ref_anchor}\n{task_clean}\n{prof['bg']}"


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
    # Fast skip if core runtime deps are already installed in this Colab VM
    missing = []
    for mod in ("comfy_aimdo", "comfy_kitchen", "huggingface_hub", "hf_transfer", "PIL"):
        try:
            __import__(mod)
        except Exception:
            missing.append(mod)
    if missing or not (COMFY_DIR / ".deps_ok").exists():
        print(f"[PIP] Installing ComfyUI & helper deps (missing={missing})...", flush=True)
        run_cmd([sys.executable, "-m", "pip", "install", "-q", "-r", str(COMFY_DIR / "requirements.txt")])
        run_cmd([sys.executable, "-m", "pip", "install", "-q", "comfy-aimdo", "comfy-kitchen", "huggingface_hub", "hf_transfer", "pillow"])
        (COMFY_DIR / ".deps_ok").write_text("ok")
    else:
        print("[PIP] Dependencies already installed, skipping pip.", flush=True)


def sequential_copy(src: Path, dst: Path, chunk_mb: int = 16) -> None:
    total = src.stat().st_size
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".copying")
    if tmp.exists():
        tmp.unlink()
    t0 = time.time()
    copied = 0
    last_log = t0
    buf_size = chunk_mb * 1024 * 1024
    with open(src, "rb") as fin, open(tmp, "wb") as fout:
        while True:
            buf = fin.read(buf_size)
            if not buf:
                break
            fout.write(buf)
            copied += len(buf)
            now = time.time()
            if now - last_log >= 5.0 or copied == total:
                speed = copied / max(now - t0, 1e-3) / 1e6
                print(f"  [DRIVE COPY] {src.name}: {copied*100/max(total,1):5.1f}% @ {speed:.1f} MB/s", flush=True)
                last_log = now
    tmp.rename(dst)


def stage_h3_weights(drive_models: Path, source: str = "hf") -> None:
    from huggingface_hub import hf_hub_download

    os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
    for rel_src, rel_dst, repo_id, repo_file in MINIMAX_WEIGHTS:
        src = drive_models / rel_src
        dst = COMFY_DIR / "models" / rel_dst
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(dst.suffix + ".copying")
        if tmp.exists():
            tmp.unlink()

        if dst.is_file() and not dst.is_symlink() and dst.stat().st_size > 100_000_000:
            if not src.is_file() or dst.stat().st_size == src.stat().st_size:
                print(f"[REUSE LOCAL] {dst.name} ({dst.stat().st_size/1e9:.2f} GB)", flush=True)
                continue
            dst.unlink()
        elif dst.is_symlink() or dst.exists():
            dst.unlink()

        if source == "symlink" and src.is_file():
            os.symlink(src, dst)
            print(f"[SYMLINK] {dst.name}", flush=True)
        elif source == "drive" and src.is_file():
            sequential_copy(src, dst)
        else:
            t0 = time.time()
            print(f"[HF FAST] Downloading {dst.name} from {repo_id}...", flush=True)
            stage = Path("/content/dl_hf_stage")
            stage.mkdir(parents=True, exist_ok=True)
            local_f = Path(hf_hub_download(repo_id=repo_id, filename=repo_file, local_dir=str(stage)))
            shutil.move(str(local_f), str(dst))
            shutil.rmtree(stage, ignore_errors=True)
            elapsed = max(time.time() - t0, 1e-3)
            sz_gb = dst.stat().st_size / 1e9
            print(f"[READY LOCAL] {dst.name} ({sz_gb:.2f} GB in {elapsed:.1f}s @ {sz_gb*1000/elapsed:.0f} MB/s)", flush=True)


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
                        if any(
                            k in s
                            for k in (
                                "%|",
                                "got prompt",
                                "Prompt executed",
                                "Model storage policy",
                                "Loading",
                                "prepared for",
                                "Starting server",
                                "ERROR",
                                "Traceback",
                                "Exception",
                                "OutOfMemoryError",
                            )
                        ):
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


def detect_minimax_image_keys(base: str | None, count: int = 2) -> list[str]:
    default_keys = [f"images.image_{i}" for i in range(count)]
    if not base:
        return default_keys
    try:
        info = http_json(f"{base}/object_info/MiniMaxH3ImageConditioning")["MiniMaxH3ImageConditioning"]["input"]
        opt = info.get("optional", {})
        img_spec = opt.get("images")
        if isinstance(img_spec, list) and len(img_spec) >= 2 and isinstance(img_spec[1], dict):
            tpl = img_spec[1].get("template", {})
            if "names" in tpl and isinstance(tpl["names"], list):
                return [f"images.{n}" for n in tpl["names"][:count]]
            if "prefix" in tpl:
                pref = tpl["prefix"]
                return [f"images.{pref}{i}" for i in range(count)]
    except Exception as e:
        print(f"[SCHEMA] Warning detecting MiniMax autogrow keys: {e}", flush=True)
    return default_keys


def stage_input_image(src: Path, input_dir: Path, dst_name: str, max_side: int = 2048, crop_top_frac: float | None = None) -> str:
    """Copy/resize (and optionally top-crop for head/shoulder busts) into ComfyUI/input/."""
    from PIL import Image

    input_dir.mkdir(parents=True, exist_ok=True)
    dst = input_dir / dst_name
    with Image.open(src) as im:
        im = im.convert("RGB")
        w, h = im.size
        if crop_top_frac is not None:
            crop_h = max(64, int(round(h * crop_top_frac)))
            # Make roughly square centered horizontally around head/shoulders
            side = min(w, crop_h)
            x0 = max(0, (w - side) // 2)
            im = im.crop((x0, 0, x0 + side, crop_h))
            w, h = im.size
        if max(w, h) > max_side:
            scale = max_side / max(w, h)
            im = im.resize((max(64, round(w * scale)), max(64, round(h * scale))), Image.Resampling.LANCZOS)
        im.save(dst, format="PNG")
    return dst_name


def build_h3_graph(
    prompt_text: str,
    width: int,
    height: int,
    ref_names: list[str],
    image_keys: list[str],
    filename_prefix: str,
    seed: int,
    steps: int = 6,
    anchor_vae: bool = True,
) -> dict[str, Any]:
    cond_inputs: dict[str, Any] = {
        "clip": ["2", 0],
        "prompt": prompt_text,
        "width": width,
        "height": height,
    }
    if anchor_vae:
        cond_inputs["vae"] = ["3", 0]
    graph: dict[str, Any] = {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {
                "unet_name": "minimax_h3_image_pruned_bf16.safetensors",
                "weight_dtype": "default",
            },
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
                "type": "minimax",
                "device": "default",
            },
        },
        "3": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": "minimax_h3_image_vae_fp16.safetensors"},
        },
        "5": {"class_type": "MiniMaxH3ImageConditioning", "inputs": cond_inputs},
        "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
        "7": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["1", 0],
                "positive": ["5", 0],
                "negative": ["6", 0],
                "latent_image": ["5", 1],
                "seed": seed,
                "steps": steps,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
        "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": filename_prefix}},
    }
    for idx, rname in enumerate(ref_names):
        nid = str(20 + idx)
        graph[nid] = {"class_type": "LoadImage", "inputs": {"image": rname}}
        cond_inputs[image_keys[idx]] = [nid, 0]
    return graph


def run_prompt(base: str, prompt_graph: dict[str, Any], label: str) -> tuple[Path, float]:
    t0 = time.time()
    res = http_json(f"{base}/prompt", {"prompt": prompt_graph})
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
            raise RuntimeError(f"[{label}] No output image returned by ComfyUI")
        now = time.time()
        if now - last_hb >= 10.0:
            print(f"  [WAIT] {label} elapsed={now - t0:.0f}s...", flush=True)
            last_hb = now
        time.sleep(1.5)


def render_style_overview(style_dir: Path) -> Path | None:
    """Compose studio character sheet card (3 turnarounds left + main close-up & 4 macro details right)."""
    from PIL import Image, ImageOps

    a_imgs = sorted((style_dir / "01_turnaround").glob("*.png"))
    b_imgs = sorted((style_dir / "02_expressions").glob("*.png"))
    c_imgs = sorted((style_dir / "03_outfits").glob("*.png"))
    d_imgs = sorted((style_dir / "04_details").glob("*.png"))
    if not a_imgs:
        return None

    target_h = 1200
    pad = 16
    border_col = (210, 214, 224)

    def fit_height(path: Path, h: int) -> Image.Image:
        with Image.open(path) as im:
            im = im.convert("RGB")
            nw = max(64, int(round(im.width * (h / im.height))))
            return im.resize((nw, h), Image.Resampling.LANCZOS)

    def fit_box(path: Path, box_w: int, box_h: int) -> Image.Image:
        with Image.open(path) as im:
            im = im.convert("RGB")
            contained = ImageOps.contain(im, (box_w - 8, box_h - 8), Image.Resampling.LANCZOS)
            tile = Image.new("RGB", (box_w, box_h), (255, 255, 255))
            tile.paste(contained, ((box_w - contained.width) // 2, (box_h - contained.height) // 2))
            return ImageOps.expand(tile, border=2, fill=border_col)

    left_imgs = [fit_height(p, target_h) for p in a_imgs[:3]]
    left_w = sum(im.width for im in left_imgs) + pad * (len(left_imgs) + 1)

    detail_pool = (d_imgs[:2] + c_imgs[:2] + d_imgs[2:])[:4]
    has_right_panel = bool(b_imgs or detail_pool)

    if not has_right_panel:
        canvas = Image.new("RGB", (left_w, target_h + pad * 2), (255, 255, 255))
        x = pad
        for im in left_imgs:
            canvas.paste(im, (x, pad))
            x += im.width + pad
        out_path = style_dir / "sheet_overview.jpg"
        canvas.save(out_path, format="JPEG", quality=92)
        return out_path

    # Right column: top big face close-up + bottom 2x2 macro detail grid
    right_w = 560
    top_h = 560
    sub_w = (right_w - pad) // 2
    sub_h = (target_h - top_h - pad * 2) // 2

    canvas = Image.new("RGB", (left_w + right_w + pad, target_h + pad * 2), (255, 255, 255))
    x = pad
    for im in left_imgs:
        canvas.paste(im, (x, pad))
        x += im.width + pad

    rx = left_w
    if b_imgs:
        face_tile = fit_box(b_imgs[0], right_w, top_h)
        canvas.paste(face_tile, (rx, pad))
    for idx, dp in enumerate(detail_pool):
        row, col = divmod(idx, 2)
        tile = fit_box(dp, sub_w, sub_h)
        tx = rx + col * (sub_w + pad)
        ty = pad + top_h + pad + row * (sub_h + pad)
        canvas.paste(tile, (tx, ty))

    out_path = style_dir / "sheet_overview.jpg"
    canvas.save(out_path, format="JPEG", quality=92)
    return out_path


def render_all_assets_contact_sheet(style_dir: Path) -> Path | None:
    """Render a compact 22-tile QA contact sheet for rapid full-set inspection."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    all_pngs: list[Path] = []
    for sub in ("01_turnaround", "02_expressions", "03_outfits", "04_details"):
        d = style_dir / sub
        if d.is_dir():
            all_pngs.extend(sorted(d.glob("*.png")))
    if not all_pngs:
        return None

    cols = 6
    rows = (len(all_pngs) + cols - 1) // cols
    tw, th = 360, 420
    lbl_h = 30
    pad = 12
    font = ImageFont.load_default()
    canvas = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + lbl_h + pad) + pad), (248, 249, 252))
    draw = ImageDraw.Draw(canvas)

    for idx, p in enumerate(all_pngs):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = pad + r * (th + lbl_h + pad)
        with Image.open(p) as im:
            im = ImageOps.contain(im.convert("RGB"), (tw, th), Image.Resampling.LANCZOS)
        tile = Image.new("RGB", (tw, th), (255, 255, 255))
        tile.paste(im, ((tw - im.width) // 2, (th - im.height) // 2))
        canvas.paste(tile, (x, y + lbl_h))
        draw.rectangle([(x, y), (x + tw, y + lbl_h)], fill=(34, 38, 52))
        draw.text((x + 8, y + 8), p.stem[:32], fill=(255, 255, 255), font=font)

    out_path = style_dir / "all_assets_sheet.jpg"
    canvas.save(out_path, format="JPEG", quality=90)
    return out_path


def update_character_manifest(lib_root: Path, char: CharacterSpec) -> dict[str, Any]:
    char_dir = lib_root / char.slug
    char_dir.mkdir(parents=True, exist_ok=True)
    (char_dir / "meshes").mkdir(parents=True, exist_ok=True)

    styles_index: dict[str, Any] = {}
    for st in ALL_STYLES:
        sdir = char_dir / st
        if not sdir.is_dir():
            continue
        groups_data: dict[str, list[str]] = {}
        for sub in ("01_turnaround", "02_expressions", "03_outfits", "04_details"):
            gdir = sdir / sub
            groups_data[sub] = [str(p.relative_to(char_dir)) for p in sorted(gdir.glob("*.png"))] if gdir.is_dir() else []
        styles_index[st] = {
            "category": STYLE_PROFILES[st]["category"],
            "label": STYLE_PROFILES[st]["label"],
            "overview": str((sdir / "sheet_overview.jpg").relative_to(char_dir)) if (sdir / "sheet_overview.jpg").is_file() else None,
            "contact_sheet": str((sdir / "all_assets_sheet.jpg").relative_to(char_dir)) if (sdir / "all_assets_sheet.jpg").is_file() else None,
            "assets": groups_data,
            "total_images": sum(len(v) for v in groups_data.values()),
        }

    meshes = {p.stem: str(p.relative_to(char_dir)) for p in sorted((char_dir / "meshes").glob("*.glb"))}
    data = {
        "slug": char.slug,
        "display_name": char.display_name,
        "model": "MiniMax-H3-Image-BF16",
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "source_primary_ref": str(char.primary_ref),
        "styles": styles_index,
        "meshes": meshes,
    }
    (char_dir / "character.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def update_library_index(lib_root: Path) -> None:
    entries = []
    for cjson in sorted(lib_root.glob("*/character.json")):
        d = json.loads(cjson.read_text(encoding="utf-8"))
        entries.append(
            {
                "slug": d["slug"],
                "display_name": d["display_name"],
                "manifest": str(cjson.relative_to(lib_root)),
                "styles_ready": {k: v["total_images"] for k, v in d.get("styles", {}).items()},
                "meshes_ready": list(d.get("meshes", {}).keys()),
            }
        )
    idx = {
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "generator": "MiniMax-H3-Image (BF16)",
        "style_schema": {
            "anime": ["anime_2d", "anime_3d", "anime_q"],
            "real": ["real_2d"],
        },
        "total_characters": len(entries),
        "characters": entries,
    }
    (lib_root / "library_index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Build 20-character 5-style asset library using MiniMax-H3-Image.")
    p.add_argument("--cc-root", type=Path, default=DEFAULT_CC_ROOT, help="Path to CC folder on Drive.")
    p.add_argument("--out-root", type=Path, default=None, help="Library root (default: <cc-root>/character-library).")
    p.add_argument("--chars", default="all", help="Comma-separated character slug substrings (e.g. '10_Gemini娘' or '01_,03_'), or 'all'.")
    p.add_argument("--styles", default=",".join(ALL_STYLES), help="Comma-separated styles: anime_2d,anime_3d,anime_q,real_2d,real_3d")
    p.add_argument("--groups", default="A,B,C,D", help="Comma-separated groups to generate: A,B,C,D")
    p.add_argument("--seed", type=int, default=20261126, help="Base seed.")
    p.add_argument("--steps", type=int, default=6, help="KSampler steps (MiniMax-H3 default 6).")
    p.add_argument("--source", choices=("hf", "drive", "symlink"), default="hf", help="Weight source (hf ~400MB/s fastest).")
    p.add_argument("--force", action="store_true", help="Regenerate existing images instead of resuming.")
    p.add_argument("--dry-run", action="store_true", help="Validate all characters, refs, prompts, and ComfyUI graphs locally.")
    p.add_argument("--unassign", action="store_true", help="Call google.colab.runtime.unassign() when finished.")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    cc_root: Path = args.cc_root
    ai_chan_root = cc_root / "ai-chan-sheets"
    drive_models = cc_root / "colab-ai-media" / "models"
    lib_root = args.out_root or (cc_root / "character-library")

    styles = [s.strip() for s in args.styles.split(",") if s.strip()]
    for st in styles:
        if st not in STYLE_PROFILES:
            raise ValueError(f"Unknown style '{st}'. Valid: {list(STYLE_PROFILES.keys())}")
    groups = {g.strip().upper() for g in args.groups.split(",") if g.strip()}
    for g in groups:
        if g not in GROUP_SUBDIR:
            raise ValueError(f"Unknown group '{g}'. Valid: A,B,C,D")

    print(
        f"[INIT] build_character_library_h3 | chars={args.chars} | styles={styles} | groups={sorted(groups)}",
        flush=True,
    )
    filters = None if args.chars.strip().lower() == "all" else [f.strip() for f in args.chars.split(",") if f.strip()]
    chars = discover_characters(ai_chan_root, filters=filters)
    print(f"[DISCOVER] Matched {len(chars)} character(s): {[c.slug for c in chars]}", flush=True)

    if not chars:
        raise RuntimeError(f"No characters matched --chars={args.chars}")

    if args.dry_run:
        total_jobs = 0
        for c in chars:
            selected_tasks = [t for t in c.prompts if t["group_letter"] in groups]
            assert c.primary_ref.is_file(), f"Missing primary ref for {c.slug}: {c.primary_ref}"
            for st in styles:
                for t in selected_tasks:
                    prompt_text = compose_h3_prompt(t, st, has_second_ref=(t["group_letter"] != "B"))
                    w, h = target_size_for_task(t["group_letter"], st, t["size_orig"])
                    refs = ["ref1.png"] if t["group_letter"] == "B" else ["ref1.png", "ref2.png"]
                    g = build_h3_graph(prompt_text, w, h, refs, ["images.image_0", "images.image_1"], t["id"], args.seed, args.steps)
                    json.dumps(g)
                    total_jobs += 1
            print(
                f"[DRY-RUN] {c.slug:38s} | tasks={len(selected_tasks):2d} x {len(styles)} styles | "
                f"primary={c.primary_ref.name} | views={sorted(c.section_views.keys())}"
            )
        est_min = total_jobs * 22 / 60.0
        est_cu = est_min / 60.0 * 11.2
        print(f"[DRY-RUN OK] {len(chars)} characters, {total_jobs} total H3 images (~{est_min:.1f} min / ~{est_cu:.1f} CU on G4)")
        return 0

    lib_root.mkdir(parents=True, exist_ok=True)
    ensure_comfy_installed()
    stage_h3_weights(drive_models, source=args.source)
    proc, tailer = start_comfy(8188)
    base = "http://127.0.0.1:8188"
    input_dir = COMFY_DIR / "input"
    image_keys = detect_minimax_image_keys(base, count=2)
    print(f"[SCHEMA] MiniMax image input keys: {image_keys}", flush=True)

    real_style_ref_path = cc_root / REAL_STYLE_REF_REL
    real_style_ref_name: str | None = None
    if real_style_ref_path.is_file():
        real_style_ref_name = stage_input_image(real_style_ref_path, input_dir, "global_real_style_ref.png", max_side=1536)
        print(f"[STYLE REF] Loaded real studio aesthetic ref: {real_style_ref_path.name}", flush=True)
    else:
        print(f"[STYLE REF] Optional real style ref not found at {real_style_ref_path}; using prompt-only aesthetic.", flush=True)

    done_count = 0
    skip_count = 0
    t_global = time.time()

    try:
        for c_idx, char in enumerate(chars, 1):
            print(f"\n========== [{c_idx}/{len(chars)}] {char.slug} ({char.display_name}) ==========", flush=True)
            # Stage character's base source refs once into ComfyUI/input/
            src_primary_name = stage_input_image(char.primary_ref, input_dir, "char_primary.png", max_side=2048)
            src_views: dict[str, str] = {}
            for grp_k in ("A", "B", "C", "D"):
                vp = char.section_views.get(grp_k, char.preview_sheet)
                src_views[grp_k] = stage_input_image(vp, input_dir, f"char_view_{grp_k}.png", max_side=2048)

            # Ensure A01 always runs first so A02/A03/B/C/D can chain off本风格 A01
            ordered_tasks = sorted(
                [t for t in char.prompts if t["group_letter"] in groups],
                key=lambda x: (0 if x["id"].startswith("A01") else 1, x["id"]),
            )

            for st in styles:
                style_dir = lib_root / char.slug / st
                for sub in GROUP_SUBDIR.values():
                    (style_dir / sub).mkdir(parents=True, exist_ok=True)

                a01_path: Path | None = None
                a01_staged_name: str | None = None
                head_staged_name: str | None = None

                # If A01 already exists from a previous run, find it right away for chaining
                existing_a01 = sorted((style_dir / "01_turnaround").glob("A01*.png"))
                if existing_a01:
                    a01_path = existing_a01[0]

                for t_idx, task in enumerate(ordered_tasks):
                    grp = task["group_letter"]
                    tid = task["id"]
                    out_path = style_dir / GROUP_SUBDIR[grp] / f"{tid}.png"

                    if out_path.is_file() and not args.force:
                        skip_count += 1
                        if tid.startswith("A01"):
                            a01_path = out_path
                        continue

                    # Prepare chained reference images + VAE anchoring strategy
                    is_cross_domain = st in CROSS_DOMAIN_A01_STYLES
                    is_real = st in ("real_2d", "real_3d")
                    anchor_vae = True
                    second_ref_is_style = False
                    if tid.startswith("A01"):
                        if is_cross_domain:
                            # Cross-domain breakout: anchor_vae=False so Qwen3-VL preserves character design
                            # while DiT renders true ethereal human / true 2.5-head chibi anatomy!
                            anchor_vae = False
                            if is_real and real_style_ref_name:
                                ref_names = [src_primary_name, real_style_ref_name]
                                second_ref_is_style = True
                            else:
                                ref_names = [src_primary_name]
                        else:
                            ref_names = [src_primary_name, src_views["A"]]
                    else:
                        # Lock onto this style's newly generated A01 with VAE enabled!
                        if a01_path and a01_path.is_file() and a01_staged_name is None:
                            a01_staged_name = stage_input_image(a01_path, input_dir, "style_a01.png", max_side=2048)
                        anchor_full = a01_staged_name or src_primary_name

                        if grp == "B":
                            # Strict head+shoulders crop from this style's A01 -> prevents full-body drift!
                            if head_staged_name is None:
                                head_src = a01_path if (a01_path and a01_path.is_file()) else char.primary_ref
                                crop_frac = 0.52 if st == "anime_q" else 0.44
                                head_staged_name = stage_input_image(
                                    head_src, input_dir, "style_head_crop.png", max_side=1536, crop_top_frac=crop_frac
                                )
                            ref_names = [head_staged_name]
                        elif grp == "A" and is_cross_domain:
                            # For real_2d / real_3d / anime_q side & back views: anchor ONLY on this style's A01
                            ref_names = [anchor_full]
                        else:
                            ref_names = [anchor_full, src_views[grp]]

                    prompt_text = compose_h3_prompt(
                        task,
                        st,
                        has_second_ref=(len(ref_names) > 1),
                        second_ref_is_style=second_ref_is_style,
                    )
                    w, h = target_size_for_task(grp, st, task["size_orig"])
                    seed = args.seed + c_idx * 1000 + ALL_STYLES.index(st) * 100 + t_idx
                    graph = build_h3_graph(
                        prompt_text,
                        w,
                        h,
                        ref_names,
                        image_keys,
                        f"{char.slug}__{st}__{tid}",
                        seed,
                        steps=args.steps,
                        anchor_vae=anchor_vae,
                    )

                    label = f"{char.slug}/{st}/{tid}"
                    tmp_out, elapsed = run_prompt(base, graph, label)
                    shutil.copy2(tmp_out, out_path)
                    # Clean ComfyUI temp output to keep local SSD tidy during long 2000-image runs
                    try:
                        tmp_out.unlink()
                    except OSError:
                        pass
                    os.sync()
                    done_count += 1
                    print(
                        f"  [OK #{done_count}] {label} ({w}x{h}) in {elapsed:.1f}s -> {out_path.name}",
                        flush=True,
                    )

                    if tid.startswith("A01"):
                        a01_path = out_path
                        a01_staged_name = stage_input_image(a01_path, input_dir, "style_a01.png", max_side=2048)
                        head_staged_name = None  # Refresh head crop from freshly generated A01

                # Render studio overview card + full 22-asset contact sheet for this style
                ov = render_style_overview(style_dir)
                cs = render_all_assets_contact_sheet(style_dir)
                if ov:
                    print(f"  [CARD] {ov.relative_to(lib_root)}", flush=True)
                if cs:
                    print(f"  [QA SHEET] {cs.relative_to(lib_root)}", flush=True)
                os.sync()

            update_character_manifest(lib_root, char)
            update_library_index(lib_root)
            os.sync()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
        tailer.stop()

    total_min = (time.time() - t_global) / 60.0
    print(f"\nALL DONE! Generated={done_count}, Skipped={skip_count}, Elapsed={total_min:.1f} min", flush=True)
    print(f"Library Root: {lib_root}", flush=True)

    if args.unassign:
        print("[COLAB] Unassigning runtime to save CU...", flush=True)
        try:
            from google.colab import runtime  # type: ignore

            runtime.unassign()
        except Exception as e:
            print(f"[COLAB] unassign warning: {e}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
