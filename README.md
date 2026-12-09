# gx9-firmware-lab

> **Panasonic Lumix DC-GX9（国行）固件研究与 NOVA 移植准备**
> 中文主 README · 最后更新 2026-12-09

---

## 0. 一句话

这个仓库记录的是一台**国行 GX9** 的固件逆向、刷机链、救回路径，以及把
[NOVA](https://github.com/frxncyyy/nova) 移植过来的准备工作。

**它不是成品固件，不是给普通用户的刷机包，也不提供任何官方固件或密钥。**

---

## 1. 这是什么 / 不是什么

**是：**

- GX9 1.5 固件的地址表（带字节级证据与可信度分级）
- 造包 / 验签 / 审计 / 反汇编工具（纯离线）
- 刷机路径、变砖诊断、救回步骤（真机实测记录）
- 自制载荷源码（LUT、显示冻结、按键轮询等实验）
- 与另一条独立路线的交叉验证记录

**不是：**

- ❌ 一键刷机工具
- ❌ 官方固件下载站
- ❌ 签名私钥 / 厂商密钥的存放处
- ❌ 对任何机型、任何固件版本的兼容性承诺

---

## 2. 当前状态（2026-12-10 凌晨）

> 完整汇总见 [`out/analysis-project-status-2026-12-10.md`](out/analysis-project-status-2026-12-10.md)。

### 2.1 一眼版

| 模块 | 状态 | 证据 / 备注 |
|---|---|---|
| 相机 / 刷机 / 救回 | ✅ 正常 | `GX9_auto_stage1_3key.bin`；回放可刷、可回滚；`PLAYBACK + Q.MENU` 救回 |
| 卡载荷菜单 | ✅ 11 页真机 | `navv6-LUT`（11/47/432）；`NAVV5` / `NAVV5-trim` 真机 |
| 输入隔离 | ✅ 按键真机；🟡 触摸待复验 | `kswinst=3`；`kswst=0` 但点屏 AF 框未复验 |
| LUT apply | ✅ 真机生效 | F2B2 预览 + JPEG；2B3b `apst=0`、钩子留下 |
| LUT 颜色 | ✅ 修正表真机验证 | `PANA4263` 木桌暖橙；GR-HI 高对比黑白 |
| 菜单守卫 | ✅ 已修复（alpha 50%） | v4 `42da7011…`：`pixres=0`、`pixt=0`、`composed=1`；菜单与 LUT 页真机 |
| SMP 跨核缓存 | ✅ 已修复（v6） | 五条补丁路径 IRQ 锁 + `gx9_icache_sync_smp`（ICIALLUIS/BPIALLIS）；菜单+LUT 行为不变；跨核执行未直接证明 |
| 主动呼出 | 🟡 部分 / 已知问题 | auto-hide + AF/AE 成功；Fn2 隐藏会丢相机信息显示；隐藏 Fn2 彻底退出后不能呼出；常驻键钩子未做 |
| 值写相机 | 🟡 仅离线 | navv10 页 0：24 读 / 22 写；3 行写不进；从未上机 |
| UI `p_ui_call` | 🟡 离线原型 | `out/card-ui-n1/`；判据见卡包 README |
| 新卡加载点 `0x8407D030` | ⚠️ 未刷 | 离线包 + 审计通过 |

### 2.2 LUT 线（2026-12-09）

#### 2.2.1 五次测试

| 测试 | 载荷 | 结果 |
|---|---|---|
| Flight 2A | 219,852 B `3349ca0a…` | `apst=0`、`apcalls=269`、`aplr=0x0403F323`（dispatcher）、`apsec=0x0738E50C`（kind=0） |
| Flight 2B | 222,464 B `80352f11…` | `apwrite=171`、`apwmode=7`、`apwflags=7`、`apsel=1`、slot 6；写入路径工作 |
| Flight 2B2 | 222,512 B `76bc4bfe…` | 预览 + JPEG 出 LUT；`apwrite=489`、`apwflags=7`、`apsel=3`、slot 7 |
| Flight 2B3 | 222,448 B `9f20d762…` | `why=0x16` + CFG 超 1023 B；`lutapply=0`；未测到作者规则 |
| Flight 2B3b | 同 payload，280 B 短 CFG | `cfg=25`、`apst=0`、`apsel=3`；菜单 `REFUSE why=0x16`，apply 钩子留下，LUT 生效 |

#### 2.2.2 🔴 木桌变蓝：Cb/Cr 轴写反（2026-12-09 深夜）

- **根因**：`tmp/cube2novaluts.py:126-127` 把 `cb` 用了 `icr`、`cr` 用了 `icb`；9³ 表的色度轴整体转置。
- **证据**：15 个源 `.cube` 跑脚本的输出与卡上 `NOVALUTS.BIN` 逐字节相同；修正两行后恰为现表的色度轴转置。
- **数值**：输入 RGB(180,90,40)，卡上表输出约 `(74,132,201)` 蓝；修正表约 `(199,95,14)` 暖橙。
- **影响**：F2B2 的 `PANA4258`、2B3b 的 `PANA4261` 蓝桌都是这张错表；**apply 路径本身成功**。
- **修复（已完成并真机验证）**：交换两行、重生成 `NOVALUTS.BIN`（新表 `cef15d2a…`）；
  `tools/test_novaluts_cbcr.py` PASS；2B3b 卡包与 F: 已换新表。**2026-12-09 22:20 真机**：
  `apst=0`、`apcalls=2`、`apwrite=2`、`apwflags=5`、`apsel=3`；木桌恢复暖橙
  （`PANA4263` 中心 `(204,124,9)`）；当次菜单仍 `REFUSE why=0x16`，随后在 v4 修复（§2.2.4）。证据：
  `out/hwlogs/20261209/LUT-FIX-cef15d2a.NOVAHOLD.LOG` 与 `PANA4263-LUT-FIX-evidence.jpg`。详见
  [`out/analysis-lut-cbcr-swap-2026-12-09.md`](out/analysis-lut-cbcr-swap-2026-12-09.md)。

#### 2.2.3 2B3b 结果更正（菜单守卫已在 v4 修复，见 2.2.4）

- 日志：`when=install verdict=REFUSE why=0x16 cfg=25`，但 `apst=0`、`apsel=3`、`luton=1`。
- 安装顺序：先装 apply 钩子，后做像素守卫；守卫失败只撤菜单钩子，`LUTKEEP=1` 跳过
  `nav_lut_apply_release()`，所以 apply 钩子留在 RAM。
- `apst=0` 证明站点是原字（F2B2 残留会返回 `-1`）；`PANA4260`（F2B3 无钩）橙、
  `PANA4261`（2B3b）蓝，同机同 EXIF——蓝是 2B3b 自己的钩子写的。
- **结论：2B3b 的 LUT 功能成功；菜单没弹是 `why=0x16` 守卫。** 下次干净测试：拔电池 ≥10 s →
  普通卡拍木桌基线（应橙）→ 优先 playback 插卡；P/取景则用明亮有纹理场景 + `SETTLE=12000–15000`。

#### 2.2.4 菜单恢复 + LUT 页闭环（2026-12-09 23:14）

- v4 载荷 **222,976 B / `42da7011…`**：守卫 alpha 阈值 90%→50%，采样前 clean+invalidate，
  并用 `PL0` 校正 `front/back`；5 秒重试保留。
- 真机：`verdict=HOOKED-THEN-RELEASED`、`composed=1`、`pixres=0`、`pixt=0`、`pixa=1360`、
  `held_ms=6244`、`intact=18/18`；菜单到 LUT 页（`page=10 pages=11`、`edits=1`）。
- LUT：`apst=0`、`apcalls=373`、`apwrite=373`、`apwmode=7`、`apwflags=5`、`apsel=1`。
- 照片：`PANA4272.JPG` 高对比黑白（R=G=B，中心 90/90/90）。
- `apu1=0` 但 JPEG 仍有 LUT：`apu1` 不是 still/JPEG 的可靠判据；看 PC 上的 JPEG 文件。
- **还没证明**：多表实时切换（单表 GR-HI）；`0x05`/`0x07` 纯亮度判据；守卫修复尚未进 navv11。
  详见 [`out/analysis-menu-lut-success-2026-12-09.md`](out/analysis-menu-lut-success-2026-12-09.md)。

#### 2.2.5 SMP 与主动呼出（2026-12-10 凌晨）

- **SMP v6** `96fa6fc5…`：swap/mute/osd_off/LUT/UI 五条补丁路径统一 `irq_lock` +
  `gx9_icache_sync_smp`（DCCMVAC + ICIALLUIS + BPIALLIS）；393 项静态检查 0 失败；
  菜单+LUT 行为不变。跨核实际执行与 `ACTLR.SMP` 仍未直接验证。
- **AWAY v7** `1640e453…`：HOLD 15 秒自动隐藏 + AF/AE 呼出成功（用户确认）；
  隐藏时 `blank_osd` 清 OSD 平面，唤醒时重装 SWALLOW/OSD。
- **AWAY v8** `6beb341f…`：可见 Fn2 也进入 AWAY；隐藏 AF/AE 呼出，隐藏 Fn2 彻底退出；
  真机 `awayn=2`、`awake=1`、`awayf=758`、`awaydead=0`。
- **已知问题**：
  1. `blank_osd` 清整块 OSD 平面，相机边缘信息显示（曝光/直方图）在隐藏态消失；
     隐藏 Fn2 彻底退出后信息恢复。
  2. 隐藏 Fn2 是完整 `unhook()`，之后 AF/AE 不能再呼出；与“Fn2 退出后仍可呼出”不符。
  3. 正确解是**常驻按键钩子**（上游 NOVA 的 `key_after` 模型），不再依赖 AWAY/交换钩子。
- **F: 已恢复**为 v4 已知正常卡 `42da7011…`（菜单+LUT、Fn2 正常退出、无 AWAY）。
  实验卡 `out/card-away1-bad/`、`out/card-away2/`、`out/card-away3/` 不要日常用。

### 2.3 navv10：三卡计划（未上机）

[`angelevil-code/gx9-nova-menu`](https://github.com/angelevil-code/gx9-nova-menu) 的 `origin/main`
已发布 navv10：**221,448 B / `8a390f05…`**，9 页 + Camera，页 0 真读 24 / 真写 22，
SMP、选择性静音、`GX9S` 自校验。**从未上真机**；3 行（ISO Limit / Shading Comp. / Stabilizer）
离线证不了写。

同一张 SD 卡依次换 3 个卡包：

| # | 卡包 | 测什么 | 判据 |
|---|---|---|---|
| 1 | `GX9卡-探针v3-安全` | 机器干净、四站点、My Menu | `presitcode` 四个 0；`mylist=FFFF…` |
| 2 | `GX9卡-设置读取` | level-0 读通道、页 0 行表 | `rdsum … ok=3`；无 `l2write` |
| 3 | `GX9卡-navv10-真读写` | 24 读 / 22 写 + level-1 + 9 页 | `p0wr … ok=1`；相机自己的菜单也变 |

备选 `GX9卡-navv10-对照`（`REAL=0`）。一次 USB 是普通 PTP 的 `gphoto2 --list-all-config`
（约 10 分钟，只读；不是 service mode）。公共仓库缺 `repo/`、`out/`、链接脚本；
**测试不需要重建**，直接用 `artifacts/`。详见
[`out/analysis-navv10-integration-2026-12-09.md`](out/analysis-navv10-integration-2026-12-09.md)。

### 2.4 菜单版本

| 版本 | 页/行/值 | 状态 |
|---|---|---|
| `NAVV3` 204,448 B `d8b45b77…` | 4 / 17 / 76 | ✅ 真机四页 |
| `NAVV5` 211,692 B `e4cef720…` | 12 / 61 / 473 | ✅ 真机十二页（`SWALLOW=0`） |
| `NAVV5-trim` 211,564 B `2eacb316…` | 10 / 46 / 416 | ✅ 真机；按键/触摸 patch 均应用 |
| `navv6-LUT` 217,800 B `086a1c62…` | 11 / 47 / 432 | ✅ LUT 页真机；后续 Flight 2A/2B/2B2/2B3b 见 §2.2 |
| `navv10` 221,448 B `8a390f05…` | 9 页 + Camera / 32 行 | 🟡 离线；三卡计划见 §2.3 |
| `navv6-UI` 221,524 B `1ef0177f…` | 11 / 47 / 432 | 🟡 旧 UI 原型；不建议上机，改用 `out/card-ui-n1/` |

- 菜单操作：`←/→` 翻页、`↑/↓` 选行、`MENU/SET` 编辑/确认、`Fn2` 或 `AF/AE LOCK` 退出；
  默认保持 60 秒。`AWAY=1` 已真机：auto-hide 后 AF/AE 可呼出；Fn2 隐藏会丢相机信息显示，
  隐藏 Fn2 彻底退出后不能再呼出（见 §2.2.5）。
- `NAVV5-trim` 按 GX9 原生菜单裁剪（删 Exposure / Focus 等）；补丁集在
  [`patches/gx9-nova-menu/`](patches/gx9-nova-menu/README.md)（基线 `18e93af`）。

### 2.5 历史：LUT 失败路径（保留）

旧的 builder / lookup / swap 直写槽三类做法都失败；**不要再 hook `0x8405056C`、`0x841BAFC0`
或盲写 image 槽**。完整记录见
[`out/analysis-route-review-2026-12-09.md`](out/analysis-route-review-2026-12-09.md)。

### 2.6 已知限制（重要）


1. **串键 / 串触摸**：默认 `SWALLOW=0`，相机仍消费按键与触摸（↓ 可能打开自拍/驱动模式、点屏会改对焦区域）。
   `SWALLOW=1/2/3` 可在菜单期间静音按键发布者 `0x041B4EE4` / 触摸构造 `0x041F8A8A`（两处原地 4 字节补丁，
   失败关闭、写后回读）。**真机（2026-12-09）**：`SWALLOW=3` 下按键 patch 成功、矩阵键串键消失
   （`kswinst=1`、`kswq=1`、`kswl=0`）；触摸构造器 patch 已能应用（2026-12-09 晚 `kswst=0`），
   但“点屏后 AF 框是否还移动”待独立复验；完整触摸 tramp（P-1）前置 `cp_patch` 已就绪但未接入。
   边界：只静音“矩阵键/触摸 → 相机 GUI”的事件发布（`msg 0xE8001` / `0xE8410`），
   **不涉及电源拨杆、快门释放、镜头/存储/USB**——电源开关走独立电源管理域（`0x841FE7AC`/`0x841FE82A`，`0xFF0B001C` bit30/31），
   不读 `0x062191A8`、不调用 `0x041B4EE4`；菜单退出或 60 秒超时即写回原字节。
2. **值写相机：navv10 页 0 已离线验证 24 读 / 22 写，但从未上机**：写走固件自己的 level-2
   commit `p_call(0x04270043)` + 回读；3 行（ISO Limit / Shading Comp. / Stabilizer）离线写不进；
   level-1 原生界面交接未证实。GX9 的 `p_ui_call` 原型保留为 N1 备选（`out/card-ui-n1/`，未上机）。
   详见 [`out/analysis-navv10-integration-2026-12-09.md`](out/analysis-navv10-integration-2026-12-09.md)。
3. 除 Camera 页（navv10 页 0）外，Image Quality / Video / Overlays 等页的「值」目前只改显示，
   不写相机设置；逐行映射仍不完整（12 行中 3 可执行 / 3 猜测 / 5 未定位 / 1 需原生屏幕）。
4. `NAVV5-trim` 已真机（十页；按键/触摸 patch 均应用，`kswst=0`）；触摸后 AF 框行为待复验；
   `AWAY=1` 已真机：auto-hide + AF/AE 可呼出；Fn2 隐藏会丢相机信息显示、隐藏 Fn2 彻底退出后
   不能呼出（见 §2.2.5）；navv10 三卡见 §2.3。
5. 干净克隆无法直接构建：上游缺 4 个链接脚本、字体未入库；本地重建与一键命令见
   [`patches/gx9-nova-menu/README.md`](patches/gx9-nova-menu/README.md) 与上游 `BUILD-LOCAL.md`。
6. 构建速度：编译/link 只占几秒，约 10 分钟花在 Unicorn 测试套件（单线程 CPU 模拟，GPU 帮不上）。
   `FAST=1 ... build_navv4_local.sh` 跳过三套重 UI/页面套件和 OSDOFF，实测 **32 秒**；
   静态检查、store、novahold 回归仍跑。**出卡前跑全量（不设 FAST）**。

---

## 3. 重要风险（先读这一节）

### 3.1 刷机风险

- **刷机有黑屏风险。** 本仓库记录过一次真实事故（v6）：刷入后黑屏、USB 不枚举、
  电源键与 AF/MF 拨杆无效，但 OIS/AF 仍在工作。
- **唯一可靠的救回路径**：拔电池 ≥ 2 分钟 → 卡根目录放回滚包 → **先插卡** →
  按住 `PLAYBACK + Q.MENU` → 上电 → 进回放模式 → 更新确认。
- **三键在事故态无效**：`0x83F79020` 处三路 ADC 全 0、`0x062191A8` 全 0，
  键扫描任务没有启动。不要指望三键兜底。
- **⛔ 永远不要刷 `GX9_auto.bin` v6**（sha256 `8f737048…`）。

### 3.2 不成熟度（未验证项，如实列出）

| 项 | 状态 |
|---|---|
| `0x8407D030` 卡加载点 | 静态 + 另一路线真机十几轮；**本机未刷** |
| 显示冻结（swap 漏斗 `0x0480A442`） | ✅ v3 真机冻结/释放/退出；`NAVV4` 的 `OSDOFF` 仅离线检查 |
| 签名全 0 / 验签失败 | ✅ **2026-12-09 复核**：ECDSA 失败是致命的（`0x04027850 bne` → `0x040279F8` 错误出口）；全零签名走单独的 unsigned gate（`sig[0]==0 && [sl+0x68]!=0`）；`policy==1` 是另一条旁路。详见 [`out/analysis-ecdsa-sigzero-2026-12-08.md`](out/analysis-ecdsa-sigzero-2026-12-08.md) |
| 四核 icache 一致性 | ✅ 载荷补丁路径已改 `gx9_icache_sync_smp`（DCCMVAC + ICIALLUIS + BPIALLIS）+ IRQ 锁（v6/v8）；**跨核执行仍待实测**；固件自身 `0x843269A0` 仍只本核 |
| `KEY_SITE` | ✅ `0x062191A8`（真机实测，UP/DOWN/SET/BACK/AFAE） |
| `touch_hook` / `29:59` / `SRC_SITE0/1` | 未定位；`29:59` 在 `NAVV4` 只是 Video 页的显示模型，未接真实录像限制 |
| 串键 / 串触摸隔离 | 按键 ✅ 真机（`kswinst=3`）；触摸 patch ✅ 应用（`kswst=0`），AF 框行为待复验（见 §2.4） |
| 样本量 | 单台国行 GX9，不能保证其他区域/批次 |

### 3.3 数据与隐私

本仓库**不包含**：

- 官方固件包（`firmware/`，102.5 MB）
- 解密后的组件明文（`out/fw15/`）
- 造出的签名包（`out/packages/`）
- 上游 NOVA 源码（`.nova-src/`，含项目私钥）
- **EEPROM dump（`out/eep_dump/`，含设备唯一标识/校准数据）**

这些路径都在 `.gitignore` 里。如果你 fork 本项目，请同样不要提交它们。

### 3.4 法律与许可

- 固件版权归 Panasonic 所有；本仓库只做研究/个人备份，**不分发固件**。
- 上游 NOVA 使用 **MIT + Commons Clause**（禁止销售）；派生文件保留出处。
- 请遵守你所在地区的法律；**不要用于商业用途**。

---

## 4. 仓库结构

```
GX9-*.md             核心文档（总纲 / 地址表 / 刷机路径 / 变砖诊断 / 交接）
README.md            项目入口 + 现状 + 文档地图
PROGRESS.md          事实版进度与待办
docs/INDEX.md        全仓库文档索引、状态图例、维护规则
out/                 分析产物（out/README.md 是分析索引）
  analysis-*.md      各轮分析记录
tools/               造包 / 验签 / 审计 / 反汇编工具
port/                自制载荷源码（C / asm / 链接脚本）
usb/                 USB / service mode 工具（会连相机，慎用）
archive/             历史存档（archive/README.md 是归档说明）
  sessions/          历次会话的派发/交付/夜间总结
  collab/            协作信件（本地保留、不入库）
.nova-src/           上游 NOVA（不纳入本仓库，见 .gitignore）
```

---

## 5. 快速开始（只读，不碰相机）

```bash
# 0) 自备官方 1.5 包放到 firmware/GX9__V15.bin
#    SHA-256: c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801

# 1) 解包 + 逐组件校验（35 个组件）
python tools/fw15_extract.py

# 2) 地址表复验（25 通过 / 0 失败 / 5 未定位 / 1 运行期地址）
python gx9_analyze.py verify

# 3) 造包链自检（需要 .nova-src/，且不要提交它）
python tools/gx9_build.py selftest
```

> `usb/` 下的脚本会**连接相机并可能写 RAM**；读错地址可能冻结设备。
> 不熟悉时只跑 `python gx9_analyze.py verify` 这类纯离线命令。

---

## 6. 关键地址速查

| 项 | 地址 |
|---|---|
| `program` 加载 | `0x83E80000`（9,895,936 B） |
| `postboot1` 加载 | `0x847F0000`（4,456,448 B） |
| program 链接基址 | `0x03E80000`（service = `0x80000000` + linked） |
| 验签公钥 / 描述符 | `0x84622BAA` / `0x84622C40` |
| AES-128 内容密钥 | `0x847502C4` |
| 交换漏斗 `SWAP_SITE` | `0x8480A442`（调用者 `0x847F420A`，`bl` 在 `0x847F4218`） |
| **卡加载回调点（新）** | **`0x8407D030`**（原指令 `bl 0x8407C8EE`；所属函数 `0x8407CF78`） |
| blob 落点 | `0x84758000`（608 KiB，64 KiB 对齐） |
| 三键入口 | `0x83F7905E`（官方 `bl 0x83F7BF94`） |
| auto 早期点（⚠ 不能放文件 IO） | `0x83F79020`（`bl 0x841B5DBC`） |
| 按键掩码字 | `0x062191A8`（`+0x00` = 消抖后的合并键掩码） |
| `fs_open/read/write/close` | `0x84209A2C` / `0x84209BEA` / `0x84209C28` / `0x84209BC0` |
| 缓存原语（ARM 态） | clean+inv `0x84326778`；clean `0x8432688C`；icache `0x843269A0` |

> 详细表见 [`GX9-地址表-v0.md`](GX9-地址表-v0.md)，每条都带原始字节与判据。

---

## 7. 文档索引

> 全量状态表（现行 / 参考 / 历史 / 本地）见 [`docs/INDEX.md`](docs/INDEX.md)；
> 分析产物逐份索引见 [`out/README.md`](out/README.md)；归档说明见 [`archive/README.md`](archive/README.md)。

| 文档 | 内容 |
|---|---|
| [`docs/INDEX.md`](docs/INDEX.md) | **全仓库文档地图 + 状态 + 维护规则** |
| [`GX9-总纲.md`](GX9-总纲.md) | 全局判断、目标、路线 |
| [`GX9-地址表-v0.md`](GX9-地址表-v0.md) | 25 条复验地址 + 字节证据 |
| [`GX9-刷机路径与更正.md`](GX9-刷机路径与更正.md) | 刷机入口、版本、回滚 |
| [`GX9-变砖诊断与挽回评估.md`](GX9-变砖诊断与挽回评估.md) | v6 事故全过程与救回（历史，必读） |
| [`GX9-交接文档-当前状态.md`](GX9-交接文档-当前状态.md) | 现状 + 待办 + 风险 |
| [`GX9-SD卡hook方案-交付说明.md`](GX9-SD卡hook方案-交付说明.md) | 早期 SD hook 方案（历史） |
| [`GX9-造包链验证报告.md`](GX9-造包链验证报告.md) | 造包/验签链 |
| [`out/README.md`](out/README.md) | 分析产物索引与状态 |
| [`out/analysis-route-review-2026-12-09.md`](out/analysis-route-review-2026-12-09.md) | **LUT 路线复查：两个 apply 调用点、`avio+0x138`、测试计划** |
| [`out/analysis-ldrhook-p0.md`](out/analysis-ldrhook-p0.md) | 新卡加载点离线包与审计 |
| [`out/analysis-swap-probe-plan.md`](out/analysis-swap-probe-plan.md) | 显示冻结探针设计 |
| [`out/analysis-ecdsa-sigzero-2026-12-08.md`](out/analysis-ecdsa-sigzero-2026-12-08.md) | 签名全 0 复核 |
| [`out/analysis-collab-crosscheck-2026-12-08.md`](out/analysis-collab-crosscheck-2026-12-08.md) | 与另一路线交叉验证 |
| [`archive/README.md`](archive/README.md) | 历史归档说明（含 sessions / collab） |
| [`angelevil-code/gx9-nova-menu`](https://github.com/angelevil-code/gx9-nova-menu) | NOVA 卡载荷源码 / 构建 / 真机证据（外部仓库） |

---

## 8. 上游与许可证

- **NOVA**：<https://github.com/frxncyyy/nova>
  许可证：**MIT + Commons Clause License Condition v1.0**（禁止销售）。
  `.nova-src/` 是本地的上游克隆，**不纳入本仓库**。
- 本仓库原创代码与文档：**MIT**（见 [`LICENSE`](LICENSE)）。
- 派生自 NOVA 的文件（如 `port/gx9_lut.h`）保留上游许可与出处（见 [`NOTICE`](NOTICE)）。
- **不包含**任何官方固件、厂商密钥、签名包、EEPROM 数据。

---

## 9. 免责声明

本项目仅用于**固件研究、互操作性与个人备份**。刷机可能损坏设备、失去保修，
甚至导致相机无法恢复。作者不对任何直接或间接损失负责。
在动手之前，请确认你能接受最坏结果，并准备好回滚路径。

如果你只是想给 GX9 增加功能，请优先使用官方固件与官方更新流程。
