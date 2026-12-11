# NOVA 卡载荷中文菜单字形修复 · wght=300 交付

2026-12-11 · 目标：修掉真机中文菜单的**缺笔 / 半字 / 方块**（不是乱码，也不是编码错误）。

---

## 1. 根因（已用离线数据证实）

`NotoSansSC-VF.ttf` 是可变字体，它的 `fvar` 里 **`wght` 轴的默认值是 100（Thin）**，不是 400（Regular）：

```
fvar axes: [('wght', min 100.0, DEFAULT 100.0, max 900.0)]
```

`port/gx9/cjk/fontlib.py` 的 `font()` 只做 `ImageFont.truetype(path, size)`，**从不设置变体轴**，于是每一个汉字都按最细字重光栅化。13–27 px 的细笔画量化成 4-bit 覆盖度时，整条笔画会归零——真机上就是缺笔、半字、看起来像方块。

不是下面这些（都已排除，见 §5）：

| 怀疑项 | 结论 |
|---|---|
| UTF-8 / GBK 编码错 | 排除。包里是 UTF-8，`gfx.c next_cp()` 正确解 1–4 字节 |
| 字形索引 / 码点错位 | 排除。包内 343 个字形与"同一字体同一字重的独立重光栅"**343/343 字段全等** |
| 字体缺字 → 方块/`?` | 排除。79 条译文用到的字符全部在对应字体 pack 里（C4 断言） |
| 图集/UV/行高错位 | 排除。`adv16` 全部等于 `size*16`，`off` 全部落在 blob 内，RLE 全部可解 |
| 语言包加载失败 | 排除。61,488 B < `i18n_pack.c` 的 64 KiB 上限，余量 4,048 B |

### 回归从哪一版开始

| 卡包 | 语言包 | F_ROW ink 中位数 | 真机 |
|---|---|---|---|
| `card-nova-zh`（2026-12-08） | 37,512 B | **0.460** | 中文正常 |
| `card-safety-gates` / `card-n12-lut`（2026-12-10） | 53,360 B | **0.292** | 缺笔 |
| 本次修复（wght=300） | 61,540 B（block 61,488） | **0.419** | 待上机 |

12-08 那个正常包**不是用这个 VF 生成的**：拿它逐字形去和本 VF 的不同字重比对，几何匹配率在 wght 450–500 处最高（51.8%），说明当时用的是静态 Regular 面。仓库里的 `NotoSansSC-VF.ttf` 是 2026-12-09 的 `0675aa9`（LUT 页提交）才加入的——从那一刻起，构建就开始按 fvar 默认的 Thin 出字。

---

## 2. 产物

| 文件 | 大小 | SHA-256 |
|---|---|---|
| `NOVALANG.BIN` | **61,540 B**（其中 zh block **61,488 B**） | `2a81ba206efcf5102157334c02ee2a3f5bf8000d0f3e8bce6d7e1baf2453cbd2` |
| 载荷 `GX9LDR.BIN` | **不变**，仍是 231,248 B | `88bac8f77471b15a61b157efdabeb713e6899c34fc377f5b16236a4b13e4f41e` |

> `61,488` 是 **zh block** 的字节数（语言包内部一块），`61,540` 是**磁盘文件**大小（多了 NLNG 头 8 B + 一条 44 B 目录项 + 4 B 对齐）。两者都对得上。

**载荷零改动**：在源码副本里按修改后的构建脚本重跑 `build_navv4_local.sh`，产出的 `GX9LDR_NAVV4.BIN` 与卡上已上机验证的 `88bac8f7…` **逐字节相同**（全量构建日志：`artefact … sha256 88bac8f7…`）。也就是说这次修复只改**构建期的字形生成**，碰不到任何已上机验证过的载荷逻辑（LUT apply、N12 键钩子、安全闸门）。

---

## 3. 怎么用

### 3.1 只上机验证（最省事）

把本目录的 `NOVALANG.BIN` 覆盖到 SD 卡根目录即可，**`GX9LDR.BIN` 不动**：

```
SD:  GX9LDR.BIN     ← 保持 88bac8f7…（不改）
SD:  NOVALANG.BIN   ← 换成这里这份（2a81ba20…）
SD:  NOVAHOLD.CFG / NOVAUI.CFG / NOVALUTS.BIN ← 不变
```

### 3.2 在兄弟工作树里让构建永久输出正确字重

两个 patch（都能 `git apply -p1` 或 `patch -p1`）：

| patch | 内容 | 是否必需 |
|---|---|---|
| `0009-cjk-font-weight.patch` | `fontlib.py` 新增 `cjk_font()`，把 CJK 面固定到 `NOVA_CJK_WGHT`（默认 300）；`verify_glyphs.py` 同步 + 放宽 en.txt 重复行 | **必需**（修根因） |
| `0010-cjk-regression-test.patch` | 新增 `port/gx9/navv4/test_navv4_cjk.py`；两个构建脚本在打完语言包后调用它 | 建议（防回归） |

应用：

```bash
cd D:/1Agents/LUMIX/gx9-nova-menu
git apply ../未命名项目/out/font-w300/0009-cjk-font-weight.patch
git apply ../未命名项目/out/font-w300/0010-cjk-regression-test.patch
```

### 3.3 可复现命令（不应用 patch 也能出这份包）

```bash
cd D:/1Agents/LUMIX/gx9-nova-menu/port/gx9/cjk
NOVA_CJK_FONT="D:/1Agents/LUMIX/gx9-nova-menu/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" \
NOVA_CJK_WGHT=300 \
python mklang.py ../navv4/out/NOVALANG.BIN
```

`NOVA_CJK_WGHT` 的语义（patch 里实现）：

- `300`（默认）：Light，**61,488 B**，装得进现有 64 KiB，**不动载荷** ← 本次交付
- `400`：Regular，**68,288 B**，超出 64 KiB → 必须同时把 `i18n_pack.c` 的 `LANG_MAX` 提到 ≥ 72 KiB 并重编载荷
- 不设 / `0`：保持旧行为（= fvar 默认 100 = Thin，**有 bug**）

> 注：`NOVA_CJK_WGHT` 只在**已打 patch** 的树上生效。未打 patch 时用 §3.1 直接换文件最省事。

---

## 4. 验证结果（全部离线，未碰相机、未刷固件）

1. **逐字形独立校验**：`verify_glyphs.py` 自己解析 NLNG/LBLK、自己重光栅、逐字段比对
   → `TOTAL glyph comparisons 343, mismatches 0 -> ALL EQUAL`；`RLE round-trip 343/343 bytes identical`
   （`verify-glyphs-w300.json`）
2. **新增回归测试** `test_navv4_cjk.py`（纯离线，不用 unicorn）：
   - 修复后的包 → `PASS: 79 strings, 343 glyphs, every assertion holds`
   - **修复前的上机包**（`card-n12-lut/NOVALANG.BIN`）→ **7 项 FAIL**，全部指向 Thin 字重
     （F_XS .444 / F_SM .387 / F_MD .344 / F_LG .273 / F_ROW .292，加上"pin 的 wght=100"两条）
   - 这说明测试真的能抓住这次回归，而不是摆设
3. **全量构建**：`build_navv4_local.sh`（不带 `FAST=1`）通过，语言包测试并入流水线；产物载荷 sha256 仍为 `88bac8f7…`
4. **字形检查结果（数值）**

| 字体 | 字号 | wght=100（坏） | wght=300（修） | 12-08 正常版 |
|---|---|---|---|---|
| F_XS | 13 | 0.490 | **0.545** | 0.556 |
| F_SM | 16 | 0.433 | **0.480** | 0.543 |
| F_MD | 20 | 0.353 | **0.408** | 0.470 |
| F_LG | 27 | 0.321 | **0.381** | 0.454 |
| F_ROW | 24 | 0.343 | **0.419** | 0.460 |

（数值 = 字形包围盒内非零覆盖像素占比的中位数，越高笔画越完整。）

---

## 5. 对照图

| 文件 | 说明 |
|---|---|
| `side-by-side-menu-w100-vs-w300.png` | **推荐先看**：只保留真实菜单区（裁掉预览脚本的底部示例条） |
| `side-by-side-w100-vs-w300.png` | 完整预览（含底部字形示例条） |
| `before-w100-broken.png` / `after-w300-fixed.png` | 单张原图（720×620） |

看图要点：左（wght=100）「**面**」「**言**」「**辅**」「**强**」缺中间笔画；右（wght=300）笔画齐全。

图是用 `make_preview.py` 从**包内 4-bit 字形**逐像素画出来的（和真机 `gfx.c glyph_draw()` 同一条混合路径），不是用字体重新排版，所以能代表卡上的实际内容。

> 底部示例条里「删除 / 取消 / 返回 / 选择 / 更改」两侧都空着，是因为 `zh.txt` **没有这些条目**（它们不在菜单里被请求），不是缺字。真机不会请求这些串。

---

## 6. 已排除 / 未排除

**已排除（离线可证）**

- 编码：包里是 UTF-8，真机解码路径正确
- 字形索引/码点错位：343/343 逐字段全等
- 缺字→`?`：所有被绘制的字体 pack 覆盖完整（`C4`）
- 包结构损坏：id 升序唯一、offset 合法、RLE 全可解（`C2`）
- 包加载失败：61,488 ≤ 65,536，余 4,048 B
- 本次改动影响载荷：载荷字节不变（`88bac8f7…`）

**未排除 / 需要真机**

1. **wght=300 在真机 LCD 上的实际观感**。300 是 Light：数值上已明显好于 100，但比 12-08 那版（≈450–500）略细。若上机后仍觉得淡，改用 `NOVA_CJK_WGHT=400` **必须**同时提高 `LANG_MAX` 并重编载荷（本次按你的决定没有做）。
2. **13 px 的 F_XS 中文（预览卡底部 caption）**在真机上是否可读。13 px 汉字本来就紧，300 字重下 ink 0.545，理论上可读，但没有真机像素证据。
3. **`adv16` 与真机字距**：advance 全等于 `size*16`（全角），字间距不受字重影响；但字形外围 `bx/by` 随字重变化 0–1 px，真机上是否与拉丁文基线对齐需看一次实拍。

**上机判据（建议按顺序）**

1. 只换 `NOVALANG.BIN`，进 NOVA 菜单 → 「界面」「语言」「菜单样式」「S9 菜单辅助线」「强调度」五行应**笔画齐全**，无缺横、无空白块。
2. 切到第 1–5 页，看标题与行标签（F_LG / F_ROW）是否清晰、行内不重叠。
3. 打开预览卡片，看底部小字（F_XS）与帮助文字（F_SM）是否有整字缺失。
4. 若仍偏细 → 记录现象，改 `NOVA_CJK_WGHT=400` + 提高 `LANG_MAX` 的版本再上机；不要直接调 500+（`LANG_MAX` 撑不住）。

---

## 7. 目录内容

```
out/font-w300/
├── NOVALANG.BIN                        61,540 B  sha256 2a81ba20…
├── 0009-cjk-font-weight.patch          必需的根因修复（fontlib.py + verify_glyphs.py）
├── 0010-cjk-regression-test.patch      新增回归测试 + 构建脚本接入
├── test_navv4_cjk.py                   可直接拷进 port/gx9/navv4/ 运行
├── verify-glyphs-w300.json             逐字形校验结果（343/343 全等）
├── before-w100-broken.png              修复前
├── after-w300-fixed.png                修复后
├── side-by-side-menu-w100-vs-w300.png  菜单区并排对照（推荐）
├── side-by-side-w100-vs-w300.png       完整并排对照
└── README.md                           本文件
```

重建用的源码副本是临时的（已清理），按 §3.3 的复现命令可在任意克隆上重建同样的包。
