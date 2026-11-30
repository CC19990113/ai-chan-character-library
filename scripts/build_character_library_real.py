#!/usr/bin/env python3
"""Build the Photorealistic `real_2d` and `real_3d` branches of `CC/character-library/`
using the validated open-source champion pipeline:
  - Stage 1: Qwen-Image-2.1 (BF16) + WarmBloodAban/Qwen2.1_Anything2RealCharacters
  - Stage 2: Z-Image-Turbo (BF16) skin/velvet/fabric micro-texture polish pass

Writes directly into the unified `CC/character-library/<char_slug>/{real_2d,real_3d}/` structure
and updates `character.json` + `library_index.json`, seamlessly complementing `build_character_library_h3.py`
(which handles `anime_2d`, `anime_3d`, `anime_q`).

Key design choices:
  - Batch-runs all Qwen-Image-2.1 jobs first, then switches ONCE to Z-Image-Turbo for all polish passes
    (zero repeated 40GB model reload overhead, auto-cleans temp weights if desired).
  - Applies fuller graceful adult feminine proportions & contoured tailored bodice styling, normal adult
    human hand proportions, gravity-draped luxury velvet/satin/chiffon fabrics, clean studio floor shadow,
    and zero floating background stars.
  - Chains A02 (strict 90° left profile), A03 (strict back), B01..B08 (head+shoulders crop), C01..C04
    (enlarged studio product garments), and D01..D07 (enlarged macro props) off the character's Real-2D A01.
  - Builds `real_3d` directly FROM `real_2d` outputs (never from 2D anime), eliminating the BJD doll look.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_character_library_h3 import (  # noqa: E402
    COMFY_DIR,
    DEFAULT_CC_ROOT,
    GROUP_SUBDIR,
    CharacterSpec,
    discover_characters,
    render_all_assets_contact_sheet,
    render_style_overview,
    split_identity_and_task,
    stage_input_image as stage_crop_image,
    strip_style_locks,
    update_character_manifest,
    update_library_index,
)
from test_open_real_models import (  # noqa: E402
    QWEN21_WEIGHTS,
    ZIMAGE_WEIGHTS,
    build_qwen21_a2r_graph,
    build_zimage_refine_graph,
    cleanup_temp_weights,
    download_weights,
    ensure_comfy_installed,
    run_prompt,
    stage_input_image,
    start_comfy,
    stop_comfy,
)

# Per-character tailored bodice refinement overrides (optional)
CHARACTER_BODICE_NOTES: dict[str, str] = {
    "10_Gemini娘": (
        "BODICE TAILORING (STRICT): Fitted contoured deep-navy velvet halter cropped bodice with a plunging sculpted "
        "V-neck cutout and crisp gold-trimmed edges, a small four-pointed star pendant below the high collar, and a golden "
        "star clasp at center chest — strictly NO white ruffled bib covering the neckline; accentuate a notably large, "
        "full, well-defined bustline with natural realistic velvet fabric tension and gold piping."
    ),
}


# Strong English facial-muscle acting cues for Group B expressions so neither Qwen2.1 nor Z-Image flattens them into a blank model stare
EXPRESSION_ACTING_CUES: list[tuple[str, str]] = [
    (
        "自然微笑",
        "warm bright genuine smile with clearly upturned mouth corners, soft happy crinkled eyes, and relaxed cheerful eyebrows",
    ),
    (
        "平静",
        "calm serene poised neutral expression, relaxed even eyebrows, gently closed resting lips, composed direct gaze at camera",
    ),
    (
        "惊讶",
        "unmistakably surprised astonished expression: eyes opened wide with clearly raised high arched eyebrows and mouth visibly open in a small rounded 'O' gasp",
    ),
    (
        "害羞",
        "deeply shy flustered blushing expression: vivid rosy pink blush across both cheeks and nose bridge, bashfully averted eyes glancing slightly sideways/downward, timid embarrassed little smile",
    ),
    (
        "鼓腮",
        "unmistakably pouting puffed-cheeks expression: BOTH cheeks visibly inflated and rounded full of air, tightly pursed sulky pouted lips, cute annoyed furrowed eyebrows glaring playfully",
    ),
    (
        "小得意",
        "playful smug proud grin: mischievous confident upturned smirk, sparkling lively eyes, slightly raised proud chin and cheeky raised eyebrow",
    ),
    (
        "闭眼轻笑",
        "joyful happy closed-eyes smile: both eyes gently curved shut into happy crescent arcs with cheerful smile lines and bright upturned smiling lips",
    ),
    (
        "笑眯眯",
        "beaming cheerful squinting-eyes smile: eyes narrowed into joyful smiling crescents with a bright wide radiant happy smile",
    ),
    (
        "认真",
        "intense focused serious expression: noticeably knitted determined eyebrows, sharp concentrated direct gaze, firm straight resolute closed lips (NOT smiling)",
    ),
    (
        "委屈",
        "pitiful hurt aggrieved expression: strongly upturned worried inner eyebrows (puppy-dog sorrowful brows), glistening watery teary eyes on the verge of tears, visibly downturned trembling pouty lower lip",
    ),
]


def get_expression_acting_cue(task: dict[str, Any]) -> str:
    hay = f"{task.get('id', '')} {task.get('prompt_raw', '')}"
    for kw, cue in EXPRESSION_ACTING_CUES:
        if kw in hay:
            return cue
    return f"clear distinct expressive facial emotion matching {task.get('id', 'expression')} with unmistakable eyebrow, eye, and mouth action"


def build_real2d_prompt(char: CharacterSpec, task: dict[str, Any], is_from_a01: bool) -> str:
    grp = task["group_letter"]
    tid = task["id"]
    identity, task_body = split_identity_and_task(task["prompt_raw"])
    identity_clean = strip_style_locks(identity, relax_stiff_pose=True)
    task_clean = strip_style_locks(task_body, relax_stiff_pose=True)
    bodice_note = CHARACTER_BODICE_NOTES.get(char.slug, "")

    if grp == "A":
        if tid.startswith("A01"):
            return (
                "Transform image_1 into a breathtaking, 100% authentic full-body commercial studio fashion photograph of an "
                "extraordinarily pretty 21-year-old East Asian female model wearing a bespoke custom-tailored physical real-fabric "
                "recreation of the outfit in image_1. "
                "PROPORTIONS & BODY: Voluptuous, curvy adult feminine hourglass silhouette with a notably large, prominent, full "
                "bustline and sculpted fitted tailoring (clearly fuller and curvier than a slim teen frame), realistic normal adult "
                "human hand proportions (NOT tiny anime hands). "
                f"{bodice_note} "
                "LUXURY REAL FABRICS & GRAVITY: Heavy physically sewn velvet, satin, and soft layered cotton-chiffon ruffles draping "
                "naturally downward with real seams, soft fabric creases, and realistic weight; silky wavy wig falling naturally with gravity; "
                "thick ribbed knit socks and glossy patent-leather shoes standing on a bright airy light-lavender-white seamless cyclorama "
                "studio floor with soft natural shoe shadow. "
                "PORCELAIN REALISM: Authentic luminous porcelain-fair East Asian real human skin with fine natural pores, delicate rosy "
                "studio beauty makeup, crisp realistic eyes preserving exact eye colors/heterochromia from image_1, graceful relaxed "
                "fashion model standing pose facing front, NO floating background stars, NO text, NO collage. Shot on Canon EOS R5 85mm f/1.4L.\n"
                f"角色与细节依据：{identity_clean}\n{task_clean}"
            )
        if tid.startswith("A02"):
            return (
                "Keep the EXACT SAME real-life East Asian female model, exact porcelain beauty makeup, exact voluminous full bustline, "
                "exact tailored velvet/satin/chiffon real-fabric costume, and exact bright airy off-white cyclorama photography studio from image_1. "
                "STRICTLY rotate her into a clean 90-degree LEFT SIDE PROFILE full-body standing photograph (body and face turned cleanly to the left "
                "so the full side silhouette, hair drape, sleeves, side skirt, tail/back accessories, and side profile of shoes are completely visible; "
                "do NOT keep her facing the front camera). Natural adult hand proportions, natural floor shadow, shot on Canon EOS R5 85mm f/1.4L.\n"
                f"侧面要求：{task_clean}"
            )
        return (
            "Keep the EXACT SAME real-life East Asian female model, exact wig color and texture, exact tailored real-fabric costume, and exact "
            "bright airy off-white cyclorama photography studio from image_1. "
            "STRICTLY rotate her into a clean FULL BACK VIEW full-body standing photograph (facing directly away from the camera, showing the full "
            "back of hair, back of head accessories, back bodice/ribbons, tail, back skirt/shorts, and heels cleanly with natural floor shadow). "
            "Shot on Canon EOS R5 85mm f/1.4L.\n"
            f"背面要求：{task_clean}"
        )

    if grp == "B":
        cue = get_expression_acting_cue(task)
        return (
            "Commercial studio beauty portrait close-up photograph (STRICTLY head and shoulders only, framed above the chest — NO waist, NO legs, "
            "NO hands, NO full body) of the EXACT SAME real-life East Asian female model from image_1. "
            "Preserve her exact face, porcelain-fair real human skin with subtle pores, delicate rosy makeup, exact left/right eye colors, wig, "
            "headwear, and neckline collar from image_1. "
            f"FACIAL EXPRESSION ACTING (MANDATORY — DO NOT USE A BLANK NEUTRAL MODEL STARE): {cue}. "
            "Clearly and expressively change her eyebrows, eyelids, cheeks, and mouth shape to perform this exact emotion unmistakably. "
            "Bright airy off-white studio background, soft beauty-dish lighting, Canon EOS R5 85mm f/1.4L.\n"
            f"表情要求：{task_clean}"
        )

    # C (outfits) & D (macro details)
    return (
        "High-key luxury commercial studio macro product still-life photograph of ONLY the single bespoke physical garment/accessory/prop "
        "specified below, matching the exact real velvet/satin/chiffon/gold-embroidery/metal/plush materials worn by the model in image_1. "
        "Enlarged and centered cleanly on a bright off-white seamless studio sweep with soft diffused lighting, crisp real stitching and "
        "material texture. STRICTLY NO human body, NO face, NO mannequin head, NO text, NO collage. Canon EOS R5 100mm Macro lens.\n"
        f"单品细节要求：{task_clean}"
    )


def build_real3d_from_real2d_prompt(char: CharacterSpec, task: dict[str, Any]) -> str:
    grp = task["group_letter"]
    bodice_note = CHARACTER_BODICE_NOTES.get(char.slug, "")
    if grp == "A":
        return (
            "Transform the real-life studio photograph in image_1 into a flagship next-gen hyper-realistic 3D CGI digital human full-body "
            "lookdev render (Unreal Engine 5 MetaHuman / Final Fantasy VII Remake cinematic movie heroine asset). "
            "Strictly preserve the exact camera angle (front / left side / back), exact gorgeous adult East Asian face, generous full "
            "feminine bustline and adult proportions, normal adult hands, exact eye colors, and exact outfit silhouette from image_1. "
            f"{bodice_note} "
            "Render as a sculpted next-gen 3D CGI model with luminous skin subsurface scattering (SSS) and subtle pores, fine XGen 3D hair groom, "
            "physically accurate PBR velvet/satin/chiffon normal maps, beveled metallic star shaders, glossy clearcoat shoes, and three-point HDRI "
            "3D lookdev rim lighting on a clean neutral light-gray 3D studio cyclorama with soft ground shadow. "
            "Clearly a realistic 3D CGI digital human model — NOT flat 2D anime, NOT BJD plastic doll, NO floating background stars."
        )
    if grp == "B":
        return (
            "Transform the real-life studio beauty close-up in image_1 into a flagship next-gen hyper-realistic 3D CGI digital human "
            "head-and-shoulders expression render (Unreal Engine 5 MetaHuman / FF7 Remake cinematic lookdev). "
            "Strictly preserve the exact head-and-shoulders framing, exact facial expression, exact eye colors, and exact headwear/collar from image_1 "
            "with luminous porcelain SSS skin, subtle pores, wet corneal reflections, and fine XGen 3D hair groom on a clean light-gray 3D studio background."
        )
    return (
        "Transform the real-life studio product macro photograph in image_1 into a flagship next-gen 3D PBR prop/garment asset lookdev render "
        "(Maya Arnold / Marmoset Toolbag 4). Strictly preserve the exact single isolated object, shape, embroidery, and colors from image_1, "
        "showcasing crisp 3D geometry bevels, cloth weave normal maps, stitched seam displacement, metallic roughness, and iridescent shaders "
        "centered and enlarged on a clean off-white 3D studio background. NO person in frame."
    )


def build_zimage_polish_prompt(char: CharacterSpec, task: dict[str, Any], style: str) -> str:
    grp = task["group_letter"]
    bodice_note = CHARACTER_BODICE_NOTES.get(char.slug, "")
    if style == "real_2d":
        if grp == "A":
            return (
                "Candid unretouched full-body commercial studio fashion photograph of a gorgeous 21-year-old East Asian female model with a "
                "generous, prominent full adult bustline, graceful hourglass figure, and natural normal-sized adult hands. "
                f"{bodice_note} "
                "Authentic bespoke physical velvet, satin, and layered cotton-chiffon cosplay costume with natural downward gravity drape, "
                "visible stitched seams, plush faux-fur accessories, thick knit socks, and glossy patent-leather shoes on a bright airy "
                "light-lavender-white seamless photography studio floor with soft natural shoe shadow. "
                "Authentic porcelain-fair real human skin with subtle pores and delicate rosy makeup, realistic silky wig fibers, "
                "Canon EOS R5 85mm f/1.4L, subtle authentic DSLR optical grain, NO floating background stars."
            )
        if grp == "B":
            cue = get_expression_acting_cue(task)
            return (
                "Candid unretouched commercial studio beauty close-up photograph (head and shoulders only) of a gorgeous 21-year-old East Asian "
                f"female model performing this EXACT facial expression: {cue}. "
                "STRICTLY PRESERVE the exact eyebrow angle, open/closed eye state, puffed cheeks or blush, and exact mouth/lip shape from the input image "
                "(do NOT relax, neutralize, or flatten the expression). "
                "Authentic porcelain-fair real human skin, subtle pores, delicate rosy studio makeup, realistic eyelashes, "
                "silky wig hair fibers, bright airy off-white cyclorama studio background, Canon EOS R5 85mm f/1.4L, subtle DSLR grain."
            )
        return (
            "Unretouched high-key commercial studio macro product photograph of a single physical tailored velvet/satin/lace costume item or "
            "metallic prop centered on a clean off-white seamless studio sweep, crisp real fabric weave, fine stitching, authentic specular "
            "reflections, Canon EOS R5 100mm Macro lens, NO person in frame."
        )
    # real_3d polish
    if grp == "A":
        return (
            "Flagship next-gen cinematic 3D CGI digital human full-body lookdev render (Unreal Engine 5 MetaHuman / Final Fantasy VII Remake), "
            "gorgeous adult East Asian 3D heroine with generous full bustline and realistic human proportions, luminous porcelain skin subsurface "
            "scattering with subtle pores, ultra-fine XGen hair groom, crisp PBR velvet/satin/chiffon weave normals and metallic shaders, "
            "bright neutral light-gray 3D lookdev studio with three-point HDRI rim lighting and soft floor shadow, NOT anime, NOT BJD doll."
        )
    if grp == "B":
        return (
            "Flagship next-gen cinematic 3D CGI digital human head-and-shoulders close-up render (UE5 MetaHuman / FF7 Remake), "
            "luminous porcelain skin SSS with fine pores, realistic wet eye reflections, silky XGen 3D hair groom, soft 3D lookdev lighting."
        )
    return (
        "Flagship next-gen 3D PBR garment/prop asset lookdev render (Maya Arnold / Marmoset Toolbag 4), crisp 3D geometry bevels, "
        "realistic cloth weave normals, metallic roughness, clean off-white 3D studio lighting, NO person in frame."
    )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Build photorealistic real_2d & real_3d character library via Qwen-Image-2.1 + Z-Image-Turbo.")
    p.add_argument("--cc-root", type=Path, default=DEFAULT_CC_ROOT)
    p.add_argument("--out-root", type=Path, default=None, help="Default: <cc-root>/character-library")
    p.add_argument("--chars", default="all", help="Comma-separated character slug substrings (e.g. '10_Gemini娘') or 'all'.")
    p.add_argument("--styles", default="real_2d", help="Subset of: real_2d,real_3d (default: real_2d)")
    p.add_argument("--groups", default="A,B,C,D", help="Subset of: A,B,C,D")
    p.add_argument("--seed", type=int, default=20261128)
    p.add_argument("--steps", type=int, default=28, help="Qwen-Image-2.1 steps.")
    p.add_argument("--lora-2d", type=float, default=0.80, help="Anything2RealCharacters LoRA strength for real_2d.")
    p.add_argument("--lora-3d", type=float, default=0.35, help="Anything2RealCharacters LoRA strength for real_3d (photo->3D).")
    p.add_argument("--zimage-denoise-2d", type=float, default=0.38, help="Z-Image-Turbo skin/fabric polish denoise for real_2d A/C/D (B2 champion=0.38).")
    p.add_argument("--zimage-denoise-b", type=float, default=0.22, help="Lower Z-Image-Turbo denoise for Group B expressions so facial acting stays locked (default: 0.22).")
    p.add_argument("--zimage-denoise-3d", type=float, default=0.32, help="Z-Image-Turbo lookdev polish denoise for real_3d.")
    p.add_argument("--skip-zimage", action="store_true", help="Skip Stage-2 Z-Image polish pass.")
    p.add_argument("--keep-weights", action="store_true", help="Keep downloaded Qwen2.1/Z-Image weights on local SSD.")
    p.add_argument("--force", action="store_true", help="Regenerate existing images.")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--unassign", action="store_true")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    cc_root: Path = args.cc_root
    ai_chan_root = cc_root / "ai-chan-sheets"
    lib_root = args.out_root or (cc_root / "character-library")

    styles = [s.strip() for s in args.styles.split(",") if s.strip()]
    for st in styles:
        if st not in ("real_2d", "real_3d"):
            raise ValueError(f"Unsupported real style '{st}'. Valid: real_2d, real_3d")
    groups = {g.strip().upper() for g in args.groups.split(",") if g.strip()}
    for g in groups:
        if g not in GROUP_SUBDIR:
            raise ValueError(f"Unknown group '{g}'. Valid: A,B,C,D")

    print(f"[INIT] build_character_library_real | chars={args.chars} | styles={styles} | groups={sorted(groups)}", flush=True)
    filters = None if args.chars.strip().lower() == "all" else [f.strip() for f in args.chars.split(",") if f.strip()]
    chars = discover_characters(ai_chan_root, filters=filters)
    if not chars:
        raise RuntimeError(f"No characters matched --chars={args.chars}")
    print(f"[DISCOVER] Matched {len(chars)} character(s): {[c.slug for c in chars]}", flush=True)

    if args.dry_run:
        total_jobs = 0
        for c in chars:
            tasks = [t for t in c.prompts if t["group_letter"] in groups]
            assert c.primary_ref.is_file(), f"Missing primary ref for {c.slug}"
            for t in tasks:
                if "real_2d" in styles:
                    p2 = build_real2d_prompt(c, t, is_from_a01=not t["id"].startswith("A01"))
                    json.dumps(build_qwen21_a2r_graph("r.png", p2, 1280, args.lora_2d, t["id"], args.seed, args.steps))
                    json.dumps(build_zimage_refine_graph("r.png", build_zimage_polish_prompt(c, t, "real_2d"), args.zimage_denoise_2d, t["id"], args.seed))
                    total_jobs += 1
                if "real_3d" in styles:
                    p3 = build_real3d_from_real2d_prompt(c, t)
                    json.dumps(build_qwen21_a2r_graph("r.png", p3, 1280, args.lora_3d, t["id"], args.seed, args.steps))
                    json.dumps(build_zimage_refine_graph("r.png", build_zimage_polish_prompt(c, t, "real_3d"), args.zimage_denoise_3d, t["id"], args.seed))
                    total_jobs += 1
            print(f"[DRY-RUN] {c.slug:38s} | tasks={len(tasks):2d} x {len(styles)} styles | bodice_override={c.slug in CHARACTER_BODICE_NOTES}")
        est_min = total_jobs * 45 / 60.0
        est_cu = est_min / 60.0 * 11.0
        print(f"[DRY-RUN OK] {len(chars)} characters, {total_jobs} real assets (~{est_min:.1f} min / ~{est_cu:.1f} CU on A100)")
        return 0

    lib_root.mkdir(parents=True, exist_ok=True)
    ensure_comfy_installed()
    input_dir = COMFY_DIR / "input"
    t_global = time.time()

    # Collect items that need Stage-2 Z-Image polish: list of (raw_path, final_path, char, task, style, seed)
    zimage_queue: list[tuple[Path, Path, CharacterSpec, dict[str, Any], str, int]] = []
    qwen_done = 0

    # ==================== STAGE 1: Qwen-Image-2.1 + Anything2RealCharacters ====================
    print("\n========== STAGE 1: Qwen-Image-2.1 + Anything2RealCharacters ==========", flush=True)
    dl_q = download_weights(QWEN21_WEIGHTS)
    proc, tailer = start_comfy(8188)
    base = "http://127.0.0.1:8188"
    try:
        for c_idx, char in enumerate(chars, 1):
            print(f"\n--- [{c_idx}/{len(chars)}] {char.slug} ({char.display_name}) ---", flush=True)
            ordered_tasks = sorted(
                [t for t in char.prompts if t["group_letter"] in groups],
                key=lambda x: (0 if x["id"].startswith("A01") else 1, x["id"]),
            )
            char_dir = lib_root / char.slug
            for st in styles:
                for sub in GROUP_SUBDIR.values():
                    (char_dir / st / sub).mkdir(parents=True, exist_ok=True)

            # Use character's primary illustration for A01 (preserving exact design & lively silhouette)
            src_primary_in = stage_input_image(char.primary_ref, "real_src_primary.png", max_side=1664)
            real2d_a01_path: Path | None = None
            real2d_a01_in: str | None = None
            real2d_head_in: str | None = None

            # Check pre-existing real_2d A01 for resume (also keep when --groups excludes A, e.g. --groups B --force)
            existing_a01 = sorted((char_dir / "real_2d" / "01_turnaround").glob("A01*.png"))
            if existing_a01 and (not args.force or "A" not in groups):
                real2d_a01_path = existing_a01[0]

            # Pass 1A: real_2d
            if "real_2d" in styles:
                for t_idx, task in enumerate(ordered_tasks):
                    grp = task["group_letter"]
                    tid = task["id"]
                    final_path = char_dir / "real_2d" / GROUP_SUBDIR[grp] / f"{tid}.png"
                    raw_path = char_dir / "real_2d" / GROUP_SUBDIR[grp] / f".raw_{tid}.png"

                    if final_path.is_file() and not args.force:
                        if tid.startswith("A01"):
                            real2d_a01_path = final_path
                        continue

                    seed = args.seed + c_idx * 1000 + t_idx
                    # Checkpoint resume: if Stage-1 raw image already exists from an interrupted run, reuse it for Stage-2 Z-Image!
                    if not args.skip_zimage and raw_path.is_file() and raw_path.stat().st_size > 10_000 and not args.force:
                        print(f"  [RESUME RAW] {char.slug}/real_2d/{tid} -> queued for Z-Image", flush=True)
                        if tid.startswith("A01"):
                            real2d_a01_path = raw_path
                        zimage_queue.append((raw_path, final_path, char, task, "real_2d", seed + 50000))
                        continue

                    if tid.startswith("A01"):
                        in_name = src_primary_in
                    else:
                        if real2d_a01_path and real2d_a01_path.is_file() and real2d_a01_in is None:
                            real2d_a01_in = stage_input_image(real2d_a01_path, "real2d_a01.png", max_side=1664)
                        if grp == "B":
                            if real2d_head_in is None:
                                hsrc = real2d_a01_path if (real2d_a01_path and real2d_a01_path.is_file()) else char.primary_ref
                                real2d_head_in = stage_crop_image(hsrc, input_dir, "real2d_head.png", max_side=1280, crop_top_frac=0.44)
                            in_name = real2d_head_in
                        else:
                            in_name = real2d_a01_in or src_primary_in

                    res = 1280 if grp == "A" else 1152
                    prompt_txt = build_real2d_prompt(char, task, is_from_a01=not tid.startswith("A01"))
                    g = build_qwen21_a2r_graph(in_name, prompt_txt, res, args.lora_2d, f"{char.slug}__real2d__{tid}", seed, args.steps)
                    tmp_out, el = run_prompt(base, g, f"{char.slug}/real_2d/{tid}")
                    target_save = final_path if args.skip_zimage else raw_path
                    shutil.copy2(tmp_out, target_save)
                    try:
                        tmp_out.unlink()
                    except OSError:
                        pass
                    os.sync()
                    qwen_done += 1
                    print(f"  [QWEN OK #{qwen_done}] {char.slug}/real_2d/{tid} in {el:.1f}s", flush=True)

                    if tid.startswith("A01"):
                        real2d_a01_path = target_save
                        real2d_a01_in = stage_input_image(real2d_a01_path, "real2d_a01.png", max_side=1664)
                        real2d_head_in = None
                    if not args.skip_zimage:
                        zimage_queue.append((raw_path, final_path, char, task, "real_2d", seed + 50000))

            # Pass 1B: real_3d (built directly FROM real_2d corresponding asset!)
            if "real_3d" in styles:
                for t_idx, task in enumerate(ordered_tasks):
                    grp = task["group_letter"]
                    tid = task["id"]
                    final_path = char_dir / "real_3d" / GROUP_SUBDIR[grp] / f"{tid}.png"
                    raw_path = char_dir / "real_3d" / GROUP_SUBDIR[grp] / f".raw_{tid}.png"

                    if final_path.is_file() and not args.force:
                        continue

                    # Prefer matching real_2d (raw or final), fallback to real_2d A01, then primary ref
                    r2_raw = char_dir / "real_2d" / GROUP_SUBDIR[grp] / f".raw_{tid}.png"
                    r2_fin = char_dir / "real_2d" / GROUP_SUBDIR[grp] / f"{tid}.png"
                    src_for_3d = r2_fin if r2_fin.is_file() else (r2_raw if r2_raw.is_file() else (real2d_a01_path or char.primary_ref))
                    in_3d = stage_input_image(src_for_3d, f"real3d_in_{tid}.png", max_side=1664)

                    res = 1280 if grp == "A" else 1152
                    prompt_txt = build_real3d_from_real2d_prompt(char, task)
                    seed = args.seed + c_idx * 1000 + 500 + t_idx
                    g = build_qwen21_a2r_graph(in_3d, prompt_txt, res, args.lora_3d, f"{char.slug}__real3d__{tid}", seed, args.steps)
                    tmp_out, el = run_prompt(base, g, f"{char.slug}/real_3d/{tid}")
                    target_save = final_path if args.skip_zimage else raw_path
                    shutil.copy2(tmp_out, target_save)
                    try:
                        tmp_out.unlink()
                    except OSError:
                        pass
                    os.sync()
                    qwen_done += 1
                    print(f"  [QWEN OK #{qwen_done}] {char.slug}/real_3d/{tid} in {el:.1f}s", flush=True)
                    if not args.skip_zimage:
                        zimage_queue.append((raw_path, final_path, char, task, "real_3d", seed + 50000))
    finally:
        stop_comfy(proc, tailer)
        if not args.keep_weights:
            cleanup_temp_weights(dl_q)

    # ==================== STAGE 2: Z-Image-Turbo Skin & Fabric Micro-Texture Polish ====================
    if zimage_queue and not args.skip_zimage:
        print(f"\n========== STAGE 2: Z-Image-Turbo Polish ({len(zimage_queue)} images) ==========", flush=True)
        dl_z = download_weights(ZIMAGE_WEIGHTS)
        proc, tailer = start_comfy(8188)
        try:
            for idx, (raw_path, final_path, char, task, st, seed) in enumerate(zimage_queue, 1):
                from PIL import Image

                grp = task["group_letter"]
                tid = task["id"]
                with Image.open(raw_path) as _im:
                    rw, rh = _im.size
                # Keep exact aspect ratio snapped to multiples of 32 (max side 1664) — zero stretch!
                scale = min(1.0, 1664 / max(rw, rh))
                tw = max(512, round(rw * scale / 32) * 32)
                th = max(512, round(rh * scale / 32) * 32)
                zin = stage_input_image(raw_path, f"zpol_{idx % 4}.png", target_wh=(tw, th))
                dn = (args.zimage_denoise_b if grp == "B" else args.zimage_denoise_2d) if st == "real_2d" else args.zimage_denoise_3d
                ptxt = build_zimage_polish_prompt(char, task, st)
                gz = build_zimage_refine_graph(zin, ptxt, dn, f"zpol_{char.slug}_{st}_{tid}", seed)
                tmp_out, el = run_prompt(base, gz, f"ZImg {char.slug}/{st}/{tid}")
                shutil.copy2(tmp_out, final_path)
                try:
                    tmp_out.unlink()
                    raw_path.unlink()
                except OSError:
                    pass
                os.sync()
                print(f"  [ZIMG OK {idx}/{len(zimage_queue)}] {char.slug}/{st}/{tid} in {el:.1f}s", flush=True)
        finally:
            stop_comfy(proc, tailer)
            if not args.keep_weights:
                cleanup_temp_weights(dl_z)

    # Render overview cards, QA contact sheets, and update character.json + library_index.json
    for char in chars:
        char_dir = lib_root / char.slug
        for st in styles:
            sdir = char_dir / st
            if sdir.is_dir():
                ov = render_style_overview(sdir)
                cs = render_all_assets_contact_sheet(sdir)
                if ov:
                    print(f"[CARD] {ov.relative_to(lib_root)}", flush=True)
                if cs:
                    print(f"[QA SHEET] {cs.relative_to(lib_root)}", flush=True)
        update_character_manifest(lib_root, char)
    update_library_index(lib_root)
    os.sync()

    print(f"\nALL REAL ASSETS DONE in {(time.time() - t_global)/60.0:.1f} min -> {lib_root}", flush=True)
    if args.unassign:
        try:
            from google.colab import runtime  # type: ignore

            runtime.unassign()
        except Exception as e:
            print(f"[COLAB] unassign warning: {e}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
