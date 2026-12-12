# gx9-nova-menu · 本地改动补丁集（2026-12-09）

> ⚠️ **状态（2026-12-12 15:55，已核对）**：本目录到 **`0014`**。
> `0013` = 兄弟工作树 `f2b-lut-apply-hook` @ **`cdc35f5`** 的快照；
> `0014` = `cdc35f5..6ef711e` 的 **5 个提交**（LUT 强度接入生效路径、`NOVAUI.LUT` 持久化、
> LUT 页状态同步、apply 站点收养、签名强制换新 + EDIT 长按连发）。
> 源码工作树 @ **`6ef711e`**，**工作树干净**；这 5 个提交尚未 push（远端是 `angelevil-code`，
> 无写权限）。
> 当前卡 **`8ddeecb3…`**（235,720 B）+ `NOVALANG ff9575e7…`（62,256 B）+ GR-HI
> `b80f55fa…` + `NOVAUI.LUT`（`LUTSTR=4`）。已上机：LUT 强度/持久化/页面同步/apply 收养/
> AF-AE 唤回；**签名强制 + 长按连发已上机，用户报告疑似串键，未定位**；白屏未解。
> **上游 `origin/main` 已到 `e27be0e`（navv33：直通 LUT + 3 槽 + Fn2 修复）**；
> 自 fork 点 `18e93af` 起，本线 **46** 个提交、上游 **48** 个提交、零共享；
> `navv4/` 只在本分支演进，与上游 `navv2x/` 只能特性级互移。
> 兄弟对 `0001–0013` 的分诊（`reports/teammate-patches-2026-12-12.md`，对我方 `66bb54c`）不变：
> 仅 `0001`、`0009` 可干净 apply。
> 重建仍用兄弟工作树；`0014` 是普通 diff（`git apply`），本目录不保存完整源码树。

> 上游：<https://github.com/angelevil-code/gx9-nova-menu>，基线 **`18e93af`**。
> 本目录是我们在该基线上做的工作，以 `git format-patch` 形式保存；作者仓库无我们的写权限，
> 因此这些改动只存在于本地副本与这里。

## 八个补丁（按顺序应用）

| 补丁 | 内容 | 本地 commit |
|---|---|---|
| `0001-build-restore-link-scripts-portable-LLVM-env-for-cle.patch` | 补 4 个链接脚本、可移植 `tools/env.sh`、`fontlib` 字体路径、`BUILD-LOCAL.md` | `cbb8dc5` |
| `0002-feat-navv5-pages-SWALLOW-input-isolation-default-off.patch` | navv5：6 页 → **12 页 / 61 行 / 473 值**；`SWALLOW=0..3` 输入隔离（默认 0）；camset 骨架；测试与门禁 | `d018718` |
| `0003-camset-record-the-3-located-camera-row-writers-all-u.patch` | camset 候选表（Metering / Focus / Quality，全部 `verified=0`） | `3dc3969` |
| `0004-p1-add-the-p_code_patch-port-cp_patch-camset-round-6.patch` | `p_code_patch` 移植（入口名 `cp_patch`）+ camset 第六轮表 | `f19ea05` |
| `0005-feat-GX9-trim-drop-the-pages-the-GX9-already-has.patch` | **GX9 裁剪**：删 Exposure/Focus 两页与 GX9 原生已有的行 → **10 页 / 46 行 / 416 值**；`v4-edits.patch` 重算 | `aa4b31d` |
| `0006-fix-touch-site-signature-the-bl-bearing-word-is-not-an.patch` | **触摸签名修复**：改用入口+邻接+身份字扫描（`0x0102EBA9`），`SIG3` 只进日志；加只读 32 字节探针与 `kswtsig/kswt0..7` | `1b601a9` |
| `0007-feat-navv4-AWAY-1-keeps-the-hook-installed-and-hidden.patch` | **`AWAY=1` 常驻**：到期不 unhook 而隐藏，`AWAYKEY` 唤起、`AWAYMAX` 兜底；默认 0 行为不变 | `6d18f51` |
| `0008-feat-avprobe-read-avio-slot-table.patch` | **AVPROBE + LUTWRITE**：只读 AVIO `0x86357328+0x13c/+0x140`、8 槽状态表 `0x86357f08`/`0x86357f28`、两个 image 基址的 mode/签名、全局表 `0x85EEE9FC`；`LUTWRITE=1/2` 写 kind=0 / kind=1 槽 0 的 LUT section（写前备份、退出恢复或保留）。**普通 diff，用 `git apply`，不是 `git am`** | 工作树（未提交） |

`build_navv4_local.sh` 是本地构建脚本（相对上游 `build_navv4.sh` 的差异）：

- `GUARD_BINS` 去掉 3 个从未发布的 BIN（`NOVAHOLD_PIN_ZH` / `NOVANAV` / `NOVAHOLD`，后者本地已能构建）；
- `OSDOFF` 测试在缺 `out/ramdump/A1-liveview.BIN` 或 `out/loader_gx9.bin` 时明确 SKIP（这两份是真实硬件 dump，公开仓库没有）；
- 加入 `keyswallow.c` / `code_patch.c` 的编译与链接、`test_navv5_pages.py`。

## 0009 / 0010（2026-12-11）：CJK 字重修复

| 补丁 | 内容 | 必需 |
|---|---|---|
| `0009-cjk-font-weight.patch` | `port/gx9/cjk/fontlib.py` 新增 `cjk_font()`，把 CJK 面固定到 `NOVA_CJK_WGHT`（默认 **300**）；`verify_glyphs.py` 同步 + `en.txt` 重复行放宽 | **是**（修中文缺笔根因） |
| `0010-cjk-regression-test.patch` | 新增 `port/gx9/navv4/test_navv4_cjk.py`（C1–C5，含字重 ink 下限）；两个 `build_navv4*.sh` 在打完语言包后调用它 | 建议 |
## 0011（2026-12-11 晚）：本轮代码改动全量快照

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0011-our-line-2026-12-11.patch` | **普通 diff**（`git apply`）：字体 wght=300、LUT 页 help 分组、LUT 回放门控（LR `0x0403E07A` 清空 section）、EDIT 焦点（`st.repaint` 整页 recompose）、`nav_reopen` 补装 OSDOFF、相关测试与 `v4-edits.patch` | `2a6a941` |

**已知**：`edit` 套件仍有 4 项断言待随 `st.repaint` 更新（cancel 残留、整页 compose 的像素范围、compose 次数）；
不影响真机行为，详见 `out/analysis-ui-focus-osdoff-swallow-2026-12-11.md`。

**根因**：`NotoSansSC-VF.ttf` 的 `fvar` `wght` 默认是 100（Thin），`fontlib.py` 不设变体轴，
汉字全部按 Thin 出图，4-bit 量化后整条笔画归零。**未改** `i18n_pack.c` / `LANG_MAX` / 任何载荷逻辑。

产物与说明见 `out/font-w300/`（`NOVALANG.BIN` 61,540 B / `2a81ba20…`；载荷仍 `88bac8f7…`），
分析见 `out/analysis-nova-menu-cjk-2026-12-11.md`。

## 应用

```bash
git clone https://github.com/angelevil-code/gx9-nova-menu.git
cd gx9-nova-menu
git checkout -b gx9-work 18e93af
git am ../patches/gx9-nova-menu/000[1-7]*.patch
git apply ../patches/gx9-nova-menu/0008-feat-avprobe-read-avio-slot-table.patch
```

## 构建前置

1. 上游 NOVA 源码放进 `repo/developer`（仓库不含；`BUILD-LOCAL.md` 有哈希锚点）；
2. 字体放进 `port/gx9/cjk/fonts/`（Barlow ×3、NotoSans-Medium、NotoSansSymbols2、NotoSansSC-VF）；
3. LLVM-MinGW 或 `LD`/`clang` 的 armv7a 目标（`tools/env.sh` 会找，或设 `LLVM_MINGW_BIN`）；
4. `pip install unicorn`。

```bash
cd port/gx9/navv4
NOVA_CJK_FONT="<...>/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" sh build_navv4_local.sh
```

产物：`out/GX9LDR_NAVV4.BIN` **217,800 B / sha256 `086a1c62fc719b3ed7ef55ec6e538030743cfabbe1cb73133d32d30c0175c3cf`**（含 AVPROBE + LUTWRITE），
语言包 `port/gx9/navv4/out/NOVALANG.BIN` 55,200 B。

## 许可证

上游 NOVA 为 **MIT + Commons Clause**（禁止销售）。本补丁集是其派生作品，沿用上游许可并保留出处；
本仓库不包含上游完整源码树，也不含官方固件、密钥、EEPROM 数据。

## 0012（2026-12-11 深夜）：navv19 五项复用落地

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0012-navv19-transplant-2026-12-11.patch` | **普通 diff**（`git apply`）：pix_guard（花屏正解）、keyfilter（按码过滤）、idgate 收养（免拔电池）、周期 final 日志、cardgate fail-safe、cancel 残留修复、edit/v5 套件时序断言更新 | `f2b-lut-apply-hook` @ `aef61b9`（= `4982318` + 0012） |

**五项改动的要点**：

1. **pix_guard**（`pix_guard.c/h`，新增）：采样 front buffer 8 个点，判全 0 / 全 FF / alpha 不合法 / 全同色；未就绪则放行一帧重试，300 帧超时后 unhook。集成在 `hook_swap` 首次 compose 前；CFG `PIXGUARD=`/`PIXRETRY=`；日志 `pix=/pixz=/pixo=/pixa=/pixu=`。
2. **keyfilter**（`keyfilter.c/h/.S`，新增）：patch `record_writer` 入口 `0x041B4F6C` → thunk `0x03E9F0E4` → `kf_entry`；在掩码层过滤且**只清组 A**（组 B/C/D 放行，避免位空间不同构误伤）；CFG `KEYFILTER=`/`MUTE_MASK=`；日志 `kf=/kfmask=/kffired=/kfcleared=`。
3. **idgate 收养**：`idgate_check` 加 `mute2_patch`/`key_patch`，接受"原值或本飞行自己的字"；`keyhook` 导出 `keyhook_patch()`。
4. **写日志单出口 + 周期 final**：`log_emit(2)` 每 200 个被抑制 exchange 重写 `when=final`，不锁 `logged_final`。
5. **cardgate fail-safe**：`fuse_card_file_present` 改为只有 `-1`（open 失败）才算不存在。

**验证**：全量构建 1596 条断言全过（442 + 406 + 38 + 419 + 167 + 124）。
中间构建 `233504 B / d80601d5…` 已被后续 `nav_flush` 补 DSB 取代；**最终产物
`233,880 B / 2f4ed003…`**，与兄弟 `out/GX9LDR_NAVV4.BIN` 和 `out/card-transplant-2026-12-11/` 一致。

**未上机**：SD 未换、固件未刷、EEPROM 未写。

## 0013（2026-12-12 凌晨）：pix_guard 重开修复 / 一项语言行 / 统一释放回读 / LUT 强度

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0013-our-line-2026-12-12.patch` | **普通 diff**（`git apply`）：`883c970..cdc35f5` 全量快照 | `f2b-lut-apply-hook` @ `aef61b9`..`cdc35f5` |

**四组改动**：

1. **pix_guard 重开修复**（`883c970`）：`PIX_SAMPLES` 8→64、`PG_FORCE_AFTER=8`（8 帧后强制接受）、
   `nav_reopen()` 里 `pix_guard_reset()+latch()`；修掉“AF/AE 重开但菜单被 guard 挡住”。
2. **首页语言行一项**（`1ba607d`/`37d8c92`/`87509aa`）：`V_LANG={"Chinese"}`，`zh.txt` 翻成「中文」；
   `v_lang/cur=0`；`TW` 表、`ui_oracle`、页面/编辑/store 测试同步；语言包 59,860→62,256 B。
3. **统一释放 + 逐站点回读**（`5dc4ae4`，navv22 式）：`nav_release_all()` 释放 keyfilter /
   keyswallow / OSDOFF / LUT / keyhook，回读漏斗、OSD applier、两个键站点、thunk、OSD 使能位，
   最后恢复漏斗；日志新增 `rbad=`。
4. **LUT 强度**（`beac004`/`cdc35f5`，navv21 式）：LUT 页第 2 行 `LUT strength`，五档
   0/25/50/75/100；`nav_lut_img.c` 按 `lutc.c:53-61` 混合（100% = 卡表字节复制、签名带 rung）；
   日志 `lutstr=`。**当前只在 RAM，重启回 100%**。

**验证**：全量构建 442 + 348 + 38 + **405** + **168** + 124 checks、0 failed；
产物 sealed **234,352 B / `f6efe704…`**。

**未上机**：SD 已写 `f6efe704`，但**尚未真机测试**；固件未刷、EEPROM 未写。

## 0014（2026-12-12 下午）：LUT 强度真正生效 / 持久化 / 页面同步 / apply 收养 / 签名强制 / 长按连发

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0014-our-line-2026-12-12-lut-fixes.patch` | **普通 diff**（`git apply`）：`cdc35f5..6ef711e` 的 5 个提交 | `f2b-lut-apply-hook` @ `cdc35f5`..`6ef711e` |

**五个提交**：

1. **`04f7059` 唤回 + 强度路径 + 键边沿 latch**
   `nav_release_all()` 仅在 `!PERSIST` 释放 keyhook；`nav_lut_apply_prepare()` 调用
   `lut_effective()`；`nav_lut_set_strength()` 改档触发 repack；键钩子每次键扫描 latch
   0→1 边沿，交换钩子合并消费。
2. **`a44b849` 强度持久化**
   `a:\NOVAUI.LUT` = `LUTSTR=0..4`；`entry()` 在 LUT section 打包前读入；`nav_persist()`
   在释放时写出（不在显示钩子里写卡）。
3. **`9c0bd5a` 页面同步 + 内容哈希签名**
   `ui_value_set_page()` + `nav_lut_ui_sync()`：LUT 页第 0/1 行跟随
   `nav_lut_sel()`/`nav_lut_strength()`；签名 serial = `FNV-1a(有效表 2187 B) + 计数`。
4. **`b01fd19` apply 站点收养**
   上一轮未释放留下的本构建 B.W 被收养（`apst=0`），不再 `-1` 拒绝。
5. **`6ef711e` 签名强制换新 + EDIT 长按连发**
   签名按固件规则与两个 unit shadow 比较，相同就递增 serial 重算；EDIT 按住 UP/DOWN
   400 ms 后每 100 ms 重复值切换，NAV 只移动一次。

**产物 / 上机**：`GX9LDR` **235,720 B / `8ddeecb3…`** + `NOVALANG ff9575e7…` + GR-HI +
`NOVAUI.LUT`；已上机验证 LUT 强度/持久化/页面同步/apply 收养/唤回；签名强制与长按已上机，
**用户报告疑似串键，未定位**；白屏未解。离线全量 458/348/38/405/… 全过。
