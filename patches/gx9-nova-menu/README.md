# gx9-nova-menu · 本地改动补丁集（2026-12-09）

> ⚠️ **状态（2026-12-11 深夜，已核对）**：本目录到 **`0012`**，对应兄弟工作树
> `D:\1Agents\LUMIX\gx9-nova-menu` 分支 `f2b-lut-apply-hook` @ **`aef61b9`**
> （`4982318` + 18 项改动，已提交；工作树干净）。`git apply -R --check 0012` 已确认
> **补丁与工作树逐字一致**；构建产物 **233,880 B / `2f4ed003…`**（+ `NOVALANG adbf9eac…`
> + GR-HI），与 `out/card-transplant-2026-12-11/` 和 SD 实况一致。
> 上一张卡是 UI 焦点 **`5c0492ab…`**（231,548 B，`0011` @ `4982318` 之前）；再上一张是
> 安全闸门 **`1cda2a30…`**（229,776 B，@ `46741c6`）。
> 上游 `origin/main` 已前进到 **`60c451a`（navv21 + navv24）**，与本地线从 `18e93af` 完全分叉；
> 上游是 `navv2x/` 目录，我们是 `navv4/`，**不能直接 rebase，只能特性级移植**。
> 重建仍用兄弟工作树；本目录不保存完整源码树。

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
