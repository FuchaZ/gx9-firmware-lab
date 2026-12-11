# gx9-firmware-lab

> **Panasonic Lumix DC-GX9（国行，固件 1.5）固件研究 · 刷机/救回链 · NOVA 卡载荷移植**
>
> 仅用于自有设备的固件研究、互操作性与个人备份。不提供官方固件、签名密钥或一键刷机工具。

---

## 1. 项目定位

本仓库把 GX9 固件逆向、刷机/救回、卡载荷开发三条线放在一起，重点是**可复验的地址、可回滚的刷写、可重复的真机证据**。

| 本仓库提供 | 本仓库不提供 |
|---|---|
| GX9 1.5 地址表（字节级证据 + 可信度分级） | 官方固件镜像 / 下载站 |
| 造包、验签、审计、反汇编工具（纯离线） | 签名私钥 / 厂商密钥 |
| 刷机路径、变砖诊断、救回步骤（真机记录） | 一键刷机工具 |
| 卡载荷源码与真机日志（菜单 / LUT / 输入隔离） | 对其他机型或固件版本的兼容性承诺 |
| 与独立路线的交叉验证记录 | 商业用途授权 |

> 与 Panasonic 无关联。刷机有风险，动手前先读 §4。

---

## 2. 当前状态（2026-12-11）

> **2026-12-11 下午最新：hookmsg 事故已救回，相机恢复官方 1.5 原版（插卡正常）。**
>
> 目标是把“读卡”从 `0x8407D030`（仅媒体 type 0/2，即拍照写卡才触发）前移到
> `0x8407CF9A`（媒体循环每轮取消息前），实现“插卡即出菜单”。
>
> - 包：`GX9_hookmsg_v154_signed.bin` = `16da2b30…`，包头/程序版本 **`0x0154`**，
>   **项目签名**；改动 4 块 / 225 B：`0x8407CF9A`(4 B) + `0x84758000`(220 B) + 版本字节(1 B)。
> - 刷入**成功**（`out/SERVICE-MODE-FLASH-PROCEDURE.md` 的流程）。
> - **结果：插卡必崩并循环重启；拔卡完全正常**（固件未损坏，可当普通相机用）。
> - 已试 8 种软件手段全部失败，根因：`0x9c` 只写 D-cache，而该 hook 在媒体任务循环里执行，
>   那时缓存已刷新；gate patch 能生效是因为它服务的三键门在开机早期读取。
> - **当时的结论（已被下午的救回推翻）**：软件层到头，需编程器/维修治具整体重刷 flash。
> - 详见 [`out/INCIDENT-2026-12-11-hookmsg-boot-loop.md`](docs/rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md)、
>   [`out/SERVICE-MODE-FLASH-PROCEDURE.md`](docs/rescue/SERVICE-MODE-FLASH-PROCEDURE.md)、
>   [`out/analysis-hookmsg-2026-12-11.md`](out/analysis-hookmsg-2026-12-11.md)。
>
> **2026-12-11 下午：救回成功（软件路径，未拆机）。** 卡根官方原包改名 `MC282.upd`，
> 三键 **↑**（`AF/AE + PLAY + ↑`）冷启动 → 卡在 program 启动前挂载、插卡不再崩；
> 回放 updater 读高版本项目签名包 → 弹更新 → 按「是」→ 约 25% 弹“请关闭相机然后重新打开”
> → 照做重启 → **program 回到官方 1.5 原样（`0x0151`）**。
> service mode 只读核对 9 个历史改动区全部官方（见
> [`out/INCIDENT-2026-12-11-hookmsg-boot-loop.md`](docs/rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md) §10.2）。
> 完整方案与备选仍保留在 [`out/RESCUE-PLAN-2026-12-11.md`](docs/rescue/RESCUE-PLAN-2026-12-11.md)。

| 模块 | 状态 | 摘要 |
|---|---|---|
| 相机 / 刷机 / 救回 | ✅ | **官方 1.5 原版（2026-12-11 下午救回）**：hook/loader/桩/项目公钥/版本抬高全部不存在；插卡正常；service mode 9 区核对全部官方 |
| 卡载荷菜单 | ⚠️ | 历史真机通过（11 页 / 47 行 / 432 值）；2026-12-10 晚回滚后最新测试未复现；见 §2 下文 |
| LUT 页 + apply | ✅ | 菜单选 LUT，预览与 JPEG 均生效；Cb/Cr 修正表已验证 |
| 菜单守卫 | ✅ | alpha 90%→50%；`pixres=0`、`composed=1`，菜单与 LUT 页真机 |
| 载荷安全闸门 | ⚠️ | 2026-12-10 历史真机通过（`stage=2 fail=0 refuse=-`）；当前回滚后最新测试没有 `NOVAHOLD.LOG`/`GX9BOOT.RUN`，载荷未进入 FUSE，未决 |
| LUT 静态收口 | ✅ | `LUTFLAGS=0x07` 路径 2026-12-10 上机通过（`lutflags=7`、`apwrite=295/apwflags=7`）；`0x05` A/B、`LUTPROBE`、多表 UI、`LUT3D_HOOK` 仍未上机；见 `out/lut-static-report-2026-12-10.md` |
| SMP 跨核缓存 | ✅ | 五条代码补丁路径 IRQ 锁 + `ICIALLUIS/BPIALLIS`；跨核实测待补 |
| 主动呼出 | ✅ | N12 常驻键钩子（`PERSIST=1`）：Fn2 退出后 AF/AE 半秒长按可呼出，可多次复现；2026-12-10 上机通过（`reopen=4`）；AWAY 退役 |
| 多表实时切换 | 🟡 | 单表 GR-HI 已验证；2 表包已备，未上机 |
| 值写相机 | 🟡 | navv10 页 0：24 读 / 22 写，仅离线；从未上机 |
| 触摸隔离 | 🟡 | 构造器 patch 已应用；点屏 AF 框待复验 |
| 新卡加载点 `0x8407D030` | ✅ | 当前 hybrid 固件已刷入；canary 在挂载成功时写出 `GX9TRIG.TXT`；菜单载荷仍待复测 |

**当前相机（2026-12-11 下午，最新事实）**：**官方 1.5 原版**（program `0x0151`）。
program 的 9 个历史改动区（`0x8407CF9A` / `0x8407D030` / `0x8407D06A` / `0x84758000` /
`0x84759000` / `0x847E0000` / `0x03E9F000` / `0x83F60000` / 公钥块 `0x84622BAA`）
service mode 只读核对**全部与官方逐字节相同**；policy `0x0000`。
→ **hook / loader / 桩 / 项目公钥 / 版本抬高全部不存在，插卡正常。**
救回过程见 [`out/INCIDENT-2026-12-11-hookmsg-boot-loop.md`](docs/rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md) §10。
旧的变砖/回滚记录（novax9 → 1.5/0x0153）见 [`out/analysis-novax9-rollback-2026-12-10.md`](out/analysis-novax9-rollback-2026-12-10.md)
与 [`out/analysis-nova-trigger-after-novax9-2026-12-11.md`](out/analysis-nova-trigger-after-novax9-2026-12-11.md)。

**2026-12-11 02:44 当前 SD（task-model 测试卡已写入）**：`F:\GX9LDR.BIN` =
**232,492 B / `2292603d…`**；`F:\NOVAHOLD.CFG` = 550 B / `ad4b5d1c…`（`SETTLE=3000`、
`FUSE=0 SAFE=0 IDGATE=0`、`PERSIST=0`、`LUTAPPLY=0`）；`F:\NOVALANG.BIN` = 55,200 B /
`2a48a366…`；`NOVALUTS`/`NOVAUI` 不变。旧卡根（旧 payload/CFG/lang/log）备份在
`F:\_pre_task_model_20261211\`；`GX9F/A/U.TXT` 留在根目录。**未刷固件/EEPROM。**

**旧 SD 快照（2026-12-11 01:43，已被 02:44 task-model 卡覆盖）**：`GX9LDR.BIN` = **1cda2a30**（12:06 构建、12:18 上机
的旧版），`NOVAHOLD.CFG` 已恢复为原 12:18 配置（`SETTLE=8000`、`FUSE=1 SAFE=1 IDGATE=1`，
`49c70e89…`；trigger-only 版本保存在
`out/card-trigger-hotplug-2026-12-11/NOVAHOLD.CFG.sd-trigger-only`），`NOVALANG.BIN` = 旧的
53,360 B。**这不是最新修复版。** 它的行为是：菜单能合成（01:37/01:43 日志
`composed=1`、`waited=0`、`held_ms≈5.5 s`），但仍要“第二次重启后的第一次拍照写卡”
才触发；Fn2 退出后 AF/AE 不能再次呼出（旧版没有 `PERSIST`/keyhook）。
13:40 的 N12 日志 `N12-KEYHOOK-88bac8f7.NOVAHOLD.LOG` 给出修复：
`persist=1 keyhook=0 kh_n=3105 reopen=4 reopenf=0`，即 Fn2 退出后长按 AF/AE 可再次呼出。
N12+LUT 卡包（`out/card-n12-lut-2026-12-10/`）与 N12+LUT+w300 卡包
（`out/card-n12-lut-cjk-2026-12-11/`）已备，**当前 SD 尚未换入**。

**2026-12-11 补充（用户纠正 + ROM BACKUP 实测）**：初次触发回归发生在 **15:00 左右试 novax9
之后**；12:18 和 13:40 同一张卡/同一载荷的初次触发都正常。01:55 ROM BACKUP 对比结果：
`GX9F`/`GX9A` 与 12-06 原始 dump **逐字节相同**，policy `0xc00d=0x0000`；**EEPROM policy
假设排除**。只有 `GX9U`（UPDATE 区）111 words 不同，字符串 `SMFD4Q50`→`SDSM128`，
含 `Info/Artist/User1..4`，更像 SD 卡/用户元数据，不是 policy。当前 dump 存档在
`out/eep_dump/20261211/`。下一步先确认 12:18/13:40 是否同一张 128 GB TF+卡套，并用另一张卡/
FAT32 复测；**不要写 GX9U/EEPROM**。

**当前未决（恢复时再做）**：用户已确认同一张 128 GB TF+卡套，且没有确定的 Step 2 dump；
工作区/`D:\1Agents`/用户目录均找不到 12-10 的 pre-novax9 `GX9F/A/U.TXT`，项目记录说明实际路径
未执行 Step 2/EEPROM policy 写（项目签名重打包 + policy=1 仅 RAM）。近期插卡没有
“重新插入/卡已满”弹窗，卡套嫌疑下调；`GX9U.reset.TXT` 与当前相差 710 words，reset 是广谱
改动且无菜单设置备份，**暂不做 reset**。先只做重插/清洁卡套；若行为不变，下一步转
auto-boot loader（`0x83F79020` + `acre_tsk` 任务重试 `fs_open(a:\GX9LDR.BIN)`）或继续找
pre-novax9 `GX9U.TXT`。N12 修复的是“Fn2 退出后 AF/AE 呼出”，与初次触发是两件事。
卡套/挂载可靠性仍是叠加变量；照片备份在 `D:\1Agents\LUMIX\_card_backup_2026-12-10`。

**2026-12-11 task-model 测试卡（card-only）**：已构建
`out/card-task-model-2026-12-11/`，`GX9LDR.BIN` **232,492 B / `2292603d…`**；`entry` 只
`acre_tsk`（24 KiB 栈、priority 150），任务里跑原 `entry_after_init`（`cfg_load/gates/SETTLE/
rec_load/install/compose`）。**不刷固件；已写入 SD（F:）**，旧卡根备份
`F:\_pre_task_model_20261211\`。离线：静态 440/0、store 38/0、novahold
3 套通过，GX9S verify PASS。真机判据见 `out/card-task-model-2026-12-11/README.md`。
若插卡/冷启动仍不出菜单、只有拍照写卡才出，说明事件源未解决，下一步才考虑 auto loader。
**2026-12-11 02:45 上机结果**：仍一致，只有第二次开机第一次拍照写卡才出；`gxld=0x38C04`、
`composed=1`、`waited=0`、`stub=48`。task 模型没有改变事件源；下一步转 auto loader/事件源分析。

**历史卡包**：N12+LUT `88bac8f7…` 与安全闸门 `1cda2a30…` 仍保留；上述历史真机结果
不代表当前回滚后已复现。
**完整状态与逐次日志**：[`PROGRESS.md`](PROGRESS.md) ·
[`out/analysis-project-status-2026-12-10.md`](out/analysis-project-status-2026-12-10.md)。

---

## 3. 已验证能力 / 已知限制

### 已验证

- 卡载荷从 SD 卡启动；菜单 11 页、中文界面、改值持久化。
- LUT 页（完整表 `Off` + 15 个 LUT；当前测试卡为 GR-HI 单表）；GR-HI 黑白 LUT 在预览和
  JPEG 文件中均生效。
- 按键隔离（`SWALLOW=3`）；黑屏救回与三键冷启动。
- 代码补丁改用 SMP 广播 + IRQ 锁后，菜单/LUT 行为与旧版一致。

### 已知限制

- **主动呼出**：N12 常驻键钩子（`PERSIST=1`）已上机；Fn2 退出后 AF/AE 半秒长按可呼出，
  可多次复现。限制：`PERSIST` 是测试模式（钩子活过 `entry()`，换卡前拔电池 ≥10 s）；
  重开只重装 SWALLOW，OSDOFF/UIHOOK/LUT 不在重开路径；LUT 靠 `LUTKEEP=1` 常驻。
- **LUT 菜单是单表**：多表实时切换未验证；`nav_lut_set()` 只改索引，重打包发生在安装时。
- **`0x05` vs `0x07`**：纯亮度 LUT 的判据未做；GR-HI 黑白高对比只能作为旁证。
- **`apu1` 不是 still/JPEG 判据**：`apu1=0` 时 JPEG 仍可能带 LUT，以 PC 上的文件为准。
- **navv10 / navv11**：navv10 三卡从未上机；navv11（navv10 + LUT）未开始。
- 触摸后 AF 框、AWAY 日常化、`0x8407D030` 刷写、camset、EEPROM 等仍未验证。
- 单台国行 GX9，不能保证其他区域/批次。

---

## 4. 安全与救回（先读）

- **刷机有黑屏风险。** 本仓库记录过一次真实事故（v6）：黑屏、USB 不枚举、按键无效。
- **唯一可靠救回**：拔电池 ≥ 2 分钟 → 卡根放回滚包 → **先插卡** → 按住
  `PLAYBACK + Q.MENU` → 上电 → 进回放模式 → 更新确认。
- **三键在事故态无效**：键扫描任务没有启动，不要指望三键兜底。
- ⛔ 不要 hook `0x8405056C` 函数入口、`0x841BAFC0`，或盲写 image 槽；旧路径已被真机否决，
  详见 [`out/analysis-route-review-2026-12-09.md`](out/analysis-route-review-2026-12-09.md)。
- 卡载荷只改 RAM；异常时拔卡/拔电池。`LUTKEEP=1`、AWAY 钩子需要**拔电池 ≥10 秒**才清除。

---

## 5. 快速开始（只读，不碰相机）

```bash
# 自备官方 1.5 包放到 firmware/GX9__V15.bin
# SHA-256: c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801

# 解包 + 逐组件校验
python tools/fw15_extract.py

# 地址表复验（离线）
python gx9_analyze.py verify

# 造包链自检（需要 .nova-src/）
python tools/gx9_build.py selftest

# LUT 打包器的 Cb/Cr 回归
python -I tools/test_novaluts_cbcr.py
```

> `usb/` 下的脚本会连接相机并可能写 RAM；不熟悉时只跑上面的离线命令。

### 5.1 构建卡载荷（迭代默认 `FAST=1`）

载荷源码在兄弟工作树 `D:\1Agents\LUMIX\gx9-nova-menu`（`port/gx9/navv4/`）。
**日常迭代默认用 `FAST=1`**，不要每次跑全量：

```powershell
$env:FAST=1
$env:PY="py"
$env:NOVA_CJK_FONT="D:/1Agents/LUMIX/gx9-nova-menu/port/gx9/cjk/fonts/NotoSansSC-VF.ttf"
sh D:/1Agents/LUMIX/gx9-nova-menu/port/gx9/navv4/build_navv4_local.sh
```

```bash
# Git Bash 等价写法
FAST=1 PY=py NOVA_CJK_FONT="D:/1Agents/LUMIX/gx9-nova-menu/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" \
  sh D:/1Agents/LUMIX/gx9-nova-menu/port/gx9/navv4/build_navv4_local.sh
```

- `FAST=1` 跳过 `test_navv4_edit.py`、`test_navv4_pages.py`、`test_navv5_pages.py` 和 OSDOFF
  四个单线程 Unicorn 套件，保留静态检查、`test_navv4_store.py` 与 novahold 回归；
  实测 **约 32 秒**（全量约 10 分钟），产物与全量**逐字节一致**。
- **出卡前**去掉 `FAST=1` 跑一次全量——这是唯一需要全量的情况。
- **必须显式 `PY=py`**：本机没有 `python`，否则镜像 size-word/封尾步骤会失败，
  `out/GX9LDR_NAVV4.BIN` 可能还是上一次的旧文件（hash 看起来“对”，其实没重建）。
- 截图里的一行式（`env:FAST=1; env:PY="py"; ...`）是同一组变量；在 PowerShell 中
  `$env:` 的 `$` 不能省。

---

## 6. 卡载荷怎么用

卡根最少放：

```
GX9LDR.BIN
NOVALANG.BIN
NOVAHOLD.CFG
```

LUT 卡再加 `NOVALUTS.BIN` + `NOVAUI.CFG`（`LUT_IDX`）。

- **P/取景插卡**，等 3–10 秒接管显示；`←/→` 翻页、`↑/↓` 选行、`MENU/SET` 编辑/确认、
  `Fn2` 或 `AF/AE LOCK` 退出。
- N12+LUT 组合卡包：`out/card-n12-lut-2026-12-10/`（`88bac8f7…`，菜单 + 常驻键钩子 +
  GR-HI 单表；测试模式）。当前 SD 上不是它，而是 novax9 测试固件 `GX9__V15.bin`
  `be9bc7f3…`（尚未上机；见 §2）。已知正常备份：`out/card-root-backup-2026-12-10/n12-pre/`
  （`1cda2a30…`）。
- 实验卡（AWAY 呼出、多表等）在 `out/card-*`，不要日常使用；AWAY 卡会清相机 OSD 信息。

---

## 7. 关键地址速查

| 项 | 地址 |
|---|---|
| `program` 加载 | `0x83E80000`（9,895,936 B） |
| `postboot1` 加载 | `0x847F0000`（4,456,448 B） |
| 交换漏斗 `SWAP_SITE` | `0x8480A442`（调用者 `0x847F420A`） |
| 卡加载回调点 | `0x8407D030`（原指令 `bl 0x8407C8EE`） |
| blob 落点 | `0x84758000`（608 KiB） |
| 按键掩码字 | `0x062191A8`（`+0x00` 合并键掩码） |
| 按键扫描调用点 | `0x041B5C12`（`bl 0x041B58A6`）；N12 常驻键 relay `0x04758030` |
| `fs_open/read/write/close` | `0x84209A2C` / `0x84209BEA` / `0x84209C28` / `0x84209BC0` |
| 缓存原语 | clean+inv `0x84326778`；clean `0x8432688C` |

> 每条地址的原始字节与判据见 [`GX9-地址表-v0.md`](docs/analysis/GX9-地址表-v0.md)。

---

## 8. 仓库结构

```
README.md / PROGRESS.md              入口与事实进度
docs/                                分类文档
  README.md                          文档分类导航
  INDEX.md                           全仓库 Markdown 地图与维护规则
  rescue/                            救砖 / 救回
  flash/                             刷机
  analysis/                          总纲 / 地址表 / 方案
  status/                            交接 / 当前状态
out/                                 分析、日志、卡包（大部分本地）
tools/                               造包 / 验签 / 审计 / 反汇编
port/                                自制载荷源码
usb/                                 service mode 工具（慎用）
archive/                             历史归档
.nova-src/                           上游 NOVA（本地，不入库）
```

---

## 9. 文档索引

**核心**

- [GX9-总纲.md](docs/analysis/GX9-总纲.md) · [GX9-地址表-v0.md](docs/analysis/GX9-地址表-v0.md) ·
  [GX9-刷机路径与更正.md](docs/flash/GX9-刷机路径与更正.md) ·
  [GX9-变砖诊断与挽回评估.md](docs/rescue/GX9-变砖诊断与挽回评估.md) ·
  [GX9-交接文档-当前状态.md](docs/status/GX9-交接文档-当前状态.md)
- [PROGRESS.md](PROGRESS.md) · [docs/README.md](docs/README.md) · [docs/INDEX.md](docs/INDEX.md) · [out/README.md](out/README.md)

**最近分析与证据**

- [项目状态汇总（2026-12-10）](out/analysis-project-status-2026-12-10.md)
- [菜单恢复 + LUT 页闭环](out/analysis-menu-lut-success-2026-12-09.md)
- [LUT 变蓝根因（Cb/Cr 轴）](out/analysis-lut-cbcr-swap-2026-12-09.md)
- [SMP 跨核 I-cache 修复](out/analysis-smp-fix-2026-12-09.md)
- [主动呼出调研与 AWAY 复盘](out/analysis-away-summon-2026-12-09.md)
- [navv10 三卡 / 合并 / navv11 移植](out/analysis-navv10-integration-2026-12-09.md)
- [LUT 路线复查](out/analysis-route-review-2026-12-09.md)
- 菜单补丁集：[patches/gx9-nova-menu/README.md](patches/gx9-nova-menu/README.md)

**外部**

- [frxncyyy/nova](https://github.com/frxncyyy/nova)（GX80 NOVA）
- [angelevil-code/gx9-nova-menu](https://github.com/angelevil-code/gx9-nova-menu)（GX9 菜单源码/构建）
- [Muyky/gx9-film-test](https://github.com/Muyky/gx9-film-test)（GX9 纯 RAM 实现对照）
- [hoangphi01/novax9](https://github.com/hoangphi01/novax9)（GX9 独立预发布：EEPROM policy + 固件 + 326 表 LUT 包；[只读调研](out/analysis-novax9-2026-12-10.md)，未安装）

---

## 10. 上游与许可证

- **NOVA**：<https://github.com/frxncyyy/nova>
  许可证：**MIT + Commons Clause License Condition v1.0**（禁止销售）。
  `.nova-src/` 是本地上游克隆，**不纳入本仓库**。
- 本仓库原创代码与文档：**MIT**（见 [LICENSE](LICENSE)）。
- 派生自 NOVA 的文件（如 `port/gx9_lut.h`）保留上游许可与出处（见 [NOTICE](NOTICE)）。
- 本仓库**不包含**官方固件、厂商密钥、签名包、EEPROM 数据。

---

## 11. 免责声明

本项目仅用于**固件研究、互操作性与个人备份**。刷机可能损坏设备、失去保修，甚至导致相机
无法恢复。作者不对任何直接或间接损失负责。

在动手之前，请确认你能接受最坏结果，并准备好回滚路径。如果你只是想给 GX9 增加功能，
请优先使用官方固件与官方更新流程。
