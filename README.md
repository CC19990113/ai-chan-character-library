# AI 娘多风格角色资产库 · AI-Chan Character Library

> 20 位 AI 娘角色 × 4 种风格 × 22 项标准化设定资产 = **1,760 张原版高清 PNG** + **160 张总览/拼图卡片** + **全套开源本地生成脚本**。

基于 [lmy414/ai-chan-sheets](https://github.com/lmy414/ai-chan-sheets) 的角色设定清单与提示词规范，全部使用**开源本地图像生成模型**在单卡 A100 上批量构建，提供统一目录结构与机器可读索引（[`library_index.json`](library_index.json) & `<角色>/character.json`），可直接用于角色一致性参考、视频制作、微调训练与 3D 资产重建。

---

## 视觉预览（以 `10_Gemini娘` 为例）

| 风格 | 总览设定卡（三视图 + 特写 + 服装/道具微距） |
|---|---|
| **真人 2D 棚拍** (`real_2d`) | ![Gemini real_2d](10_Gemini娘/real_2d/sheet_overview.jpg) |
| **动漫 2D 立绘** (`anime_2d`) | ![Gemini anime_2d](10_Gemini娘/anime_2d/sheet_overview.jpg) |
| **动漫 3D CG** (`anime_3d`) | ![Gemini anime_3d](10_Gemini娘/anime_3d/sheet_overview.jpg) |
| **动漫 Q 版** (`anime_q`) | ![Gemini anime_q](10_Gemini娘/anime_q/sheet_overview.jpg) |

---

## 开源模型管线

全部资产均由纯开源权重生成，无闭源商业绘图 API 依赖：

| 风格目录 | 定位 | 开源模型管线 | 说明 |
|---|---|---|---|
| `anime_2d` | 日系 2D 动漫设定图 | **MiniMax-H3-Image (BF16)** | A01 锚定三视图、头部裁切防全身漂移的表情组、单品微距 |
| `anime_3d` | 高精度 3D 动漫 CG 渲染 | **MiniMax-H3-Image (BF16)** | UE5 / Blender PBR 质感与统一三视图结构 |
| `anime_q` | 2.5–3 头身萌系 Q 版 | **MiniMax-H3-Image (BF16)** | A01 断开 VAE 破除原始头身锁，后续视角重新锁死 Q 版比例 |
| `real_2d` | 高调商业棚拍真人定妆照 | **Qwen-Image-2.1 (BF16) + Anything2RealCharacters LoRA → Z-Image-Turbo (BF16)** | Stage 1 强写实转换 + Stage 2 皮肤/织物微质感精修；B 组表情专项肌肉演技指令 + 低 denoise (`0.22`) 防表情磨平 |

---

## 全部 20 位角色索引图鉴

每位角色均包含完整 4 种风格 × 22 张资产（A01–A03 三视图、B01–B08 表情特写、C01–C04 服装单品、D01–D07 道具细节）：

| # | 角色 | 真人 2D (`real_2d`) | 动漫 2D (`anime_2d`) | 动漫 3D (`anime_3d`) | 动漫 Q 版 (`anime_q`) | 清单 |
|---:|---|---|---|---|---|---|
| 01 | 智谱 GLM 娘 · 阔耳狐娘 | [总览](01_智谱GLM娘_阔耳狐娘/real_2d/sheet_overview.jpg) · [22格](01_智谱GLM娘_阔耳狐娘/real_2d/all_assets_sheet.jpg) | [总览](01_智谱GLM娘_阔耳狐娘/anime_2d/sheet_overview.jpg) · [22格](01_智谱GLM娘_阔耳狐娘/anime_2d/all_assets_sheet.jpg) | [总览](01_智谱GLM娘_阔耳狐娘/anime_3d/sheet_overview.jpg) · [22格](01_智谱GLM娘_阔耳狐娘/anime_3d/all_assets_sheet.jpg) | [总览](01_智谱GLM娘_阔耳狐娘/anime_q/sheet_overview.jpg) · [22格](01_智谱GLM娘_阔耳狐娘/anime_q/all_assets_sheet.jpg) | [JSON](01_智谱GLM娘_阔耳狐娘/character.json) |
| 02 | GPT 娘 · 白龙娘 | [总览](02_GPT娘_白龙娘/real_2d/sheet_overview.jpg) · [22格](02_GPT娘_白龙娘/real_2d/all_assets_sheet.jpg) | [总览](02_GPT娘_白龙娘/anime_2d/sheet_overview.jpg) · [22格](02_GPT娘_白龙娘/anime_2d/all_assets_sheet.jpg) | [总览](02_GPT娘_白龙娘/anime_3d/sheet_overview.jpg) · [22格](02_GPT娘_白龙娘/anime_3d/all_assets_sheet.jpg) | [总览](02_GPT娘_白龙娘/anime_q/sheet_overview.jpg) · [22格](02_GPT娘_白龙娘/anime_q/all_assets_sheet.jpg) | [JSON](02_GPT娘_白龙娘/character.json) |
| 03 | DeepSeek 娘 · 鲸鱼娘 | [总览](03_DeepSeek娘_鲸鱼娘/real_2d/sheet_overview.jpg) · [22格](03_DeepSeek娘_鲸鱼娘/real_2d/all_assets_sheet.jpg) | [总览](03_DeepSeek娘_鲸鱼娘/anime_2d/sheet_overview.jpg) · [22格](03_DeepSeek娘_鲸鱼娘/anime_2d/all_assets_sheet.jpg) | [总览](03_DeepSeek娘_鲸鱼娘/anime_3d/sheet_overview.jpg) · [22格](03_DeepSeek娘_鲸鱼娘/anime_3d/all_assets_sheet.jpg) | [总览](03_DeepSeek娘_鲸鱼娘/anime_q/sheet_overview.jpg) · [22格](03_DeepSeek娘_鲸鱼娘/anime_q/all_assets_sheet.jpg) | [JSON](03_DeepSeek娘_鲸鱼娘/character.json) |
| 04 | 文心一言娘 · ERNIE | [总览](04_文心一言娘/real_2d/sheet_overview.jpg) · [22格](04_文心一言娘/real_2d/all_assets_sheet.jpg) | [总览](04_文心一言娘/anime_2d/sheet_overview.jpg) · [22格](04_文心一言娘/anime_2d/all_assets_sheet.jpg) | [总览](04_文心一言娘/anime_3d/sheet_overview.jpg) · [22格](04_文心一言娘/anime_3d/all_assets_sheet.jpg) | [总览](04_文心一言娘/anime_q/sheet_overview.jpg) · [22格](04_文心一言娘/anime_q/all_assets_sheet.jpg) | [JSON](04_文心一言娘/character.json) |
| 05 | 通义千问娘 · Qwen | [总览](05_通义千问娘_Qwen/real_2d/sheet_overview.jpg) · [22格](05_通义千问娘_Qwen/real_2d/all_assets_sheet.jpg) | [总览](05_通义千问娘_Qwen/anime_2d/sheet_overview.jpg) · [22格](05_通义千问娘_Qwen/anime_2d/all_assets_sheet.jpg) | [总览](05_通义千问娘_Qwen/anime_3d/sheet_overview.jpg) · [22格](05_通义千问娘_Qwen/anime_3d/all_assets_sheet.jpg) | [总览](05_通义千问娘_Qwen/anime_q/sheet_overview.jpg) · [22格](05_通义千问娘_Qwen/anime_q/all_assets_sheet.jpg) | [JSON](05_通义千问娘_Qwen/character.json) |
| 06 | Kimi 娘 · Moonshot | [总览](06_Kimi娘_Moonshot/real_2d/sheet_overview.jpg) · [22格](06_Kimi娘_Moonshot/real_2d/all_assets_sheet.jpg) | [总览](06_Kimi娘_Moonshot/anime_2d/sheet_overview.jpg) · [22格](06_Kimi娘_Moonshot/anime_2d/all_assets_sheet.jpg) | [总览](06_Kimi娘_Moonshot/anime_3d/sheet_overview.jpg) · [22格](06_Kimi娘_Moonshot/anime_3d/all_assets_sheet.jpg) | [总览](06_Kimi娘_Moonshot/anime_q/sheet_overview.jpg) · [22格](06_Kimi娘_Moonshot/anime_q/all_assets_sheet.jpg) | [JSON](06_Kimi娘_Moonshot/character.json) |
| 07 | 豆包 Seed 娘 | [总览](07_豆包Seed娘/real_2d/sheet_overview.jpg) · [22格](07_豆包Seed娘/real_2d/all_assets_sheet.jpg) | [总览](07_豆包Seed娘/anime_2d/sheet_overview.jpg) · [22格](07_豆包Seed娘/anime_2d/all_assets_sheet.jpg) | [总览](07_豆包Seed娘/anime_3d/sheet_overview.jpg) · [22格](07_豆包Seed娘/anime_3d/all_assets_sheet.jpg) | [总览](07_豆包Seed娘/anime_q/sheet_overview.jpg) · [22格](07_豆包Seed娘/anime_q/all_assets_sheet.jpg) | [JSON](07_豆包Seed娘/character.json) |
| 08 | MiniMax 娘 · 海螺 AI | [总览](08_MiniMax娘_海螺AI/real_2d/sheet_overview.jpg) · [22格](08_MiniMax娘_海螺AI/real_2d/all_assets_sheet.jpg) | [总览](08_MiniMax娘_海螺AI/anime_2d/sheet_overview.jpg) · [22格](08_MiniMax娘_海螺AI/anime_2d/all_assets_sheet.jpg) | [总览](08_MiniMax娘_海螺AI/anime_3d/sheet_overview.jpg) · [22格](08_MiniMax娘_海螺AI/anime_3d/all_assets_sheet.jpg) | [总览](08_MiniMax娘_海螺AI/anime_q/sheet_overview.jpg) · [22格](08_MiniMax娘_海螺AI/anime_q/all_assets_sheet.jpg) | [JSON](08_MiniMax娘_海螺AI/character.json) |
| 09 | Grok 娘 · xAI | [总览](09_Grok娘_xAI/real_2d/sheet_overview.jpg) · [22格](09_Grok娘_xAI/real_2d/all_assets_sheet.jpg) | [总览](09_Grok娘_xAI/anime_2d/sheet_overview.jpg) · [22格](09_Grok娘_xAI/anime_2d/all_assets_sheet.jpg) | [总览](09_Grok娘_xAI/anime_3d/sheet_overview.jpg) · [22格](09_Grok娘_xAI/anime_3d/all_assets_sheet.jpg) | [总览](09_Grok娘_xAI/anime_q/sheet_overview.jpg) · [22格](09_Grok娘_xAI/anime_q/all_assets_sheet.jpg) | [JSON](09_Grok娘_xAI/character.json) |
| 10 | Gemini 娘 · 哈基米娘 | [总览](10_Gemini娘/real_2d/sheet_overview.jpg) · [22格](10_Gemini娘/real_2d/all_assets_sheet.jpg) | [总览](10_Gemini娘/anime_2d/sheet_overview.jpg) · [22格](10_Gemini娘/anime_2d/all_assets_sheet.jpg) | [总览](10_Gemini娘/anime_3d/sheet_overview.jpg) · [22格](10_Gemini娘/anime_3d/all_assets_sheet.jpg) | [总览](10_Gemini娘/anime_q/sheet_overview.jpg) · [22格](10_Gemini娘/anime_q/all_assets_sheet.jpg) | [JSON](10_Gemini娘/character.json) |
| 11 | Claude 娘 · Anthropic | [总览](11_Claude娘_Anthropic/real_2d/sheet_overview.jpg) · [22格](11_Claude娘_Anthropic/real_2d/all_assets_sheet.jpg) | [总览](11_Claude娘_Anthropic/anime_2d/sheet_overview.jpg) · [22格](11_Claude娘_Anthropic/anime_2d/all_assets_sheet.jpg) | [总览](11_Claude娘_Anthropic/anime_3d/sheet_overview.jpg) · [22格](11_Claude娘_Anthropic/anime_3d/all_assets_sheet.jpg) | [总览](11_Claude娘_Anthropic/anime_q/sheet_overview.jpg) · [22格](11_Claude娘_Anthropic/anime_q/all_assets_sheet.jpg) | [JSON](11_Claude娘_Anthropic/character.json) |
| 12a | DeepSeek 娘 · 冬装小肥鱼 | [总览](12_DeepSeek娘_Q版冬装__冬装小肥鱼/real_2d/sheet_overview.jpg) · [22格](12_DeepSeek娘_Q版冬装__冬装小肥鱼/real_2d/all_assets_sheet.jpg) | [总览](12_DeepSeek娘_Q版冬装__冬装小肥鱼/anime_2d/sheet_overview.jpg) · [22格](12_DeepSeek娘_Q版冬装__冬装小肥鱼/anime_2d/all_assets_sheet.jpg) | [总览](12_DeepSeek娘_Q版冬装__冬装小肥鱼/anime_3d/sheet_overview.jpg) · [22格](12_DeepSeek娘_Q版冬装__冬装小肥鱼/anime_3d/all_assets_sheet.jpg) | [总览](12_DeepSeek娘_Q版冬装__冬装小肥鱼/anime_q/sheet_overview.jpg) · [22格](12_DeepSeek娘_Q版冬装__冬装小肥鱼/anime_q/all_assets_sheet.jpg) | [JSON](12_DeepSeek娘_Q版冬装__冬装小肥鱼/character.json) |
| 12b | DeepSeek 娘 · 冬装小肥鱼 2 | [总览](12_DeepSeek娘_Q版冬装__冬装小肥鱼2/real_2d/sheet_overview.jpg) · [22格](12_DeepSeek娘_Q版冬装__冬装小肥鱼2/real_2d/all_assets_sheet.jpg) | [总览](12_DeepSeek娘_Q版冬装__冬装小肥鱼2/anime_2d/sheet_overview.jpg) · [22格](12_DeepSeek娘_Q版冬装__冬装小肥鱼2/anime_2d/all_assets_sheet.jpg) | [总览](12_DeepSeek娘_Q版冬装__冬装小肥鱼2/anime_3d/sheet_overview.jpg) · [22格](12_DeepSeek娘_Q版冬装__冬装小肥鱼2/anime_3d/all_assets_sheet.jpg) | [总览](12_DeepSeek娘_Q版冬装__冬装小肥鱼2/anime_q/sheet_overview.jpg) · [22格](12_DeepSeek娘_Q版冬装__冬装小肥鱼2/anime_q/all_assets_sheet.jpg) | [JSON](12_DeepSeek娘_Q版冬装__冬装小肥鱼2/character.json) |
| 13 | GPT 娘 · Q 版白紫龙娘 | [总览](13_GPT娘_Q版白紫龙娘/real_2d/sheet_overview.jpg) · [22格](13_GPT娘_Q版白紫龙娘/real_2d/all_assets_sheet.jpg) | [总览](13_GPT娘_Q版白紫龙娘/anime_2d/sheet_overview.jpg) · [22格](13_GPT娘_Q版白紫龙娘/anime_2d/all_assets_sheet.jpg) | [总览](13_GPT娘_Q版白紫龙娘/anime_3d/sheet_overview.jpg) · [22格](13_GPT娘_Q版白紫龙娘/anime_3d/all_assets_sheet.jpg) | [总览](13_GPT娘_Q版白紫龙娘/anime_q/sheet_overview.jpg) · [22格](13_GPT娘_Q版白紫龙娘/anime_q/all_assets_sheet.jpg) | [JSON](13_GPT娘_Q版白紫龙娘/character.json) |
| 14 | DeepSeek 娘 · Claude 工牌工作服 | [总览](14_DeepSeek娘_Claude工牌工作服/real_2d/sheet_overview.jpg) · [22格](14_DeepSeek娘_Claude工牌工作服/real_2d/all_assets_sheet.jpg) | [总览](14_DeepSeek娘_Claude工牌工作服/anime_2d/sheet_overview.jpg) · [22格](14_DeepSeek娘_Claude工牌工作服/anime_2d/all_assets_sheet.jpg) | [总览](14_DeepSeek娘_Claude工牌工作服/anime_3d/sheet_overview.jpg) · [22格](14_DeepSeek娘_Claude工牌工作服/anime_3d/all_assets_sheet.jpg) | [总览](14_DeepSeek娘_Claude工牌工作服/anime_q/sheet_overview.jpg) · [22格](14_DeepSeek娘_Claude工牌工作服/anime_q/all_assets_sheet.jpg) | [JSON](14_DeepSeek娘_Claude工牌工作服/character.json) |
| 15 | MiMo 兔娘 · 机能外套 | [总览](15_MiMo兔娘_甶丶_机能外套/real_2d/sheet_overview.jpg) · [22格](15_MiMo兔娘_甶丶_机能外套/real_2d/all_assets_sheet.jpg) | [总览](15_MiMo兔娘_甶丶_机能外套/anime_2d/sheet_overview.jpg) · [22格](15_MiMo兔娘_甶丶_机能外套/anime_2d/all_assets_sheet.jpg) | [总览](15_MiMo兔娘_甶丶_机能外套/anime_3d/sheet_overview.jpg) · [22格](15_MiMo兔娘_甶丶_机能外套/anime_3d/all_assets_sheet.jpg) | [总览](15_MiMo兔娘_甶丶_机能外套/anime_q/sheet_overview.jpg) · [22格](15_MiMo兔娘_甶丶_机能外套/anime_q/all_assets_sheet.jpg) | [JSON](15_MiMo兔娘_甶丶_机能外套/character.json) |
| 16 | MiMo 兔娘 · 女仆装 | [总览](16_MiMo兔娘_Immyxxr_女仆装/real_2d/sheet_overview.jpg) · [22格](16_MiMo兔娘_Immyxxr_女仆装/real_2d/all_assets_sheet.jpg) | [总览](16_MiMo兔娘_Immyxxr_女仆装/anime_2d/sheet_overview.jpg) · [22格](16_MiMo兔娘_Immyxxr_女仆装/anime_2d/all_assets_sheet.jpg) | [总览](16_MiMo兔娘_Immyxxr_女仆装/anime_3d/sheet_overview.jpg) · [22格](16_MiMo兔娘_Immyxxr_女仆装/anime_3d/all_assets_sheet.jpg) | [总览](16_MiMo兔娘_Immyxxr_女仆装/anime_q/sheet_overview.jpg) · [22格](16_MiMo兔娘_Immyxxr_女仆装/anime_q/all_assets_sheet.jpg) | [JSON](16_MiMo兔娘_Immyxxr_女仆装/character.json) |
| 17 | LongCat 娘 · 现代外套 | [总览](17_LongCat娘_美团龙猫_现代外套/real_2d/sheet_overview.jpg) · [22格](17_LongCat娘_美团龙猫_现代外套/real_2d/all_assets_sheet.jpg) | [总览](17_LongCat娘_美团龙猫_现代外套/anime_2d/sheet_overview.jpg) · [22格](17_LongCat娘_美团龙猫_现代外套/anime_2d/all_assets_sheet.jpg) | [总览](17_LongCat娘_美团龙猫_现代外套/anime_3d/sheet_overview.jpg) · [22格](17_LongCat娘_美团龙猫_现代外套/anime_3d/all_assets_sheet.jpg) | [总览](17_LongCat娘_美团龙猫_现代外套/anime_q/sheet_overview.jpg) · [22格](17_LongCat娘_美团龙猫_现代外套/anime_q/all_assets_sheet.jpg) | [JSON](17_LongCat娘_美团龙猫_现代外套/character.json) |
| 18 | Mistral 娘 · 法棍猫猫 | [总览](18_Mistral娘_法棍猫猫/real_2d/sheet_overview.jpg) · [22格](18_Mistral娘_法棍猫猫/real_2d/all_assets_sheet.jpg) | [总览](18_Mistral娘_法棍猫猫/anime_2d/sheet_overview.jpg) · [22格](18_Mistral娘_法棍猫猫/anime_2d/all_assets_sheet.jpg) | [总览](18_Mistral娘_法棍猫猫/anime_3d/sheet_overview.jpg) · [22格](18_Mistral娘_法棍猫猫/anime_3d/all_assets_sheet.jpg) | [总览](18_Mistral娘_法棍猫猫/anime_q/sheet_overview.jpg) · [22格](18_Mistral娘_法棍猫猫/anime_q/all_assets_sheet.jpg) | [JSON](18_Mistral娘_法棍猫猫/character.json) |
| 19 | Muse 娘 · Meta AI | [总览](19_Muse娘_Meta_AI/real_2d/sheet_overview.jpg) · [22格](19_Muse娘_Meta_AI/real_2d/all_assets_sheet.jpg) | [总览](19_Muse娘_Meta_AI/anime_2d/sheet_overview.jpg) · [22格](19_Muse娘_Meta_AI/anime_2d/all_assets_sheet.jpg) | [总览](19_Muse娘_Meta_AI/anime_3d/sheet_overview.jpg) · [22格](19_Muse娘_Meta_AI/anime_3d/all_assets_sheet.jpg) | [总览](19_Muse娘_Meta_AI/anime_q/sheet_overview.jpg) · [22格](19_Muse娘_Meta_AI/anime_q/all_assets_sheet.jpg) | [JSON](19_Muse娘_Meta_AI/character.json) |

---

## 目录结构

```text
ai-chan-character-library/
├── library_index.json              # 全部 20 个角色总索引
├── scripts/                        # 开源生成与 3D 导出脚本
│   ├── build_character_library_real.py  # 真人 2D（Qwen-Image-2.1 + A2R -> Z-Image-Turbo）
│   ├── build_character_library_h3.py    # 动漫 2D / 3D / Q 版（MiniMax-H3-Image）
│   ├── test_open_real_models.py         # ComfyUI 节点构图与工具函数
│   └── export_character_glb.py          # 阶段二：Hunyuan3D-2mv 多视图 .glb 导出
└── <char_slug>/
    ├── character.json              # 单角色资产清单
    └── {real_2d,anime_2d,anime_3d,anime_q}/
        ├── sheet_overview.jpg      # 设定总览卡（左三视图 + 右特写/单品）
        ├── all_assets_sheet.jpg    # 全 22 项资产 QA 拼图
        ├── 01_turnaround/          # A01 正面 / A02 左侧 / A03 背面
        ├── 02_expressions/         # B01–B08 8 种表情特写
        ├── 03_outfits/             # C01–C04 服装拆分单品
        └── 04_details/             # D01–D07 道具与装饰微距
```

---

## 本地 / Colab 复现生成

在 Google Colab（A100 High-RAM）中克隆上游清单 `ai-chan-sheets` 后即可一键复现或按需补刷单个角色/分组：

```bash
# 1) 生成真人 2D 棚拍风格（支持 --chars / --groups / --force 断点续跑）
python3 -u scripts/build_character_library_real.py \
  --cc-root /path/to/workspace \
  --chars all --styles real_2d

# 2) 仅补刷 B 组 8 表情（强面部演技指令 + Z-Image denoise=0.22 锁表情）
python3 -u scripts/build_character_library_real.py \
  --cc-root /path/to/workspace \
  --chars 10_Gemini娘 --styles real_2d --groups B --force

# 3) 生成动漫 2D / 3D / Q 版三风格（MiniMax-H3-Image）
python3 -u scripts/build_character_library_h3.py \
  --cc-root /path/to/workspace \
  --chars all --styles anime_2d,anime_3d,anime_q --unassign
```

> 提示：本仓库包含 1,760 张原版高清 PNG（约 4.54 GB）。如仅需浏览文档或拉取部分角色，推荐使用浅克隆 + 稀疏检出：
> ```bash
> git clone --depth 1 --filter=blob:none --sparse https://github.com/CC19990113/ai-chan-character-library.git
> cd ai-chan-character-library
> git sparse-checkout set 10_Gemini娘 scripts
> ```

---

## 版权与致谢

- 上游角色设定清单与提示词规范来自 [lmy414/ai-chan-sheets](https://github.com/lmy414/ai-chan-sheets)（CC BY-NC-SA 4.0）。
- 原始角色设计与版权归各位原作者所有（ZipZipPipe、@甶丶、@Immyxxr 等），详见 [`版权与授权.md`](版权与授权.md) 与 [`LICENSE`](LICENSE)。
- **仅限非商业学习与二次创作使用**；权利人如有异议请提 Issue，我们将第一时间移除相关内容。
