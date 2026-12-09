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

## 2. 当前状态（2026-12-09）

| 项 | 状态 |
|---|---|
| 相机 | ✅ 正常工作 |
| flash 里的固件 | `GX9_auto_stage1_3key.bin`（项目公钥 + 三键入口恢复官方） |
| 刷写能力 | ✅ 回放模式可用；项目签名包可刷、可回滚 |
| 信任链 | 只认项目签名；官方签名包会被拒 |
| 三键路径 | ✅ 真冷启动可用（真机实测）；待机唤醒不触发 |
| 黑屏救回 | ✅ `PLAYBACK + Q.MENU` + 插卡（真机验证） |
| 新卡加载点 `0x8407D030` | ⚠️ 离线包已造 + 审计通过，**真机未刷** |
| NOVA 移植（卡载荷） | ✅ **十一页真机跑通**（含 LUT 页）；按键+触摸隔离 ✅ 真机；✅ **Flight 2A 已飞**：apply 入口 269 次，dispatcher + kind=0 mode=0；✅ **Flight 2B 已飞**：写入路径工作；✅ **Flight 2B2 已飞**：**预览 + JPEG 均出 LUT**（`PANA4258.JPG` 文件实测蓝色，`apsel=3`、`apwrite=489`、`apwmode=7`）；`PANA4260.JPG`（F2B3 REFUSE 后）原色；🟡 **Flight 2B3 首飞 REFUSE**（CFG 注释截断 + 回放插卡），未测到作者规则；🟡 **Flight 2B3b 短 CFG 已写 F:（同 payload `9f20d762…`），待飞**；`LUTKEEP=1` 需拔电池 10s 清除；🟡 **UI 任务钩子原型卡已备（221,524 B `1ef0177f…`），未真机**（见 §2.1 / `out/analysis-route-review-2026-12-09.md`）|

### 2.1 NOVA 菜单（卡载荷路线，2026-12-09）

**两条线分工**：本仓库是「刷机 / 逆向 / 救回」线；NOVA 菜单的源码与构建在
[`angelevil-code/gx9-nova-menu`](https://github.com/angelevil-code/gx9-nova-menu)。

| 版本 | 页 / 行 / 值 | 状态 |
|---|---|---|
| `NOVAHOLD_ZH` 196,404 B `7a5a43b3…` | 1 / 4 / 76 | ✅ 真机（单页「界面」） |
| `NOVANAV-EDIT` 199,236 B `104b0b9a…` | 1 / 4 / 76 | ✅ 真机（单页编辑） |
| `NAVV3` 204,448 B `d8b45b77…` | 4 / 17 / 76 | ✅ **真机四页跑通**（界面/图像质量/曝光/对焦） |
| `NAVV4` 207,472 B `ee57f176…` | 6 / 28 / 121 | ✅ 离线基线（作者记录） |
| `NAVV5` 211,692 B `e4cef720…` | 12 / 61 / 473 | ✅ **真机十二页跑通**（2026-12-09，`SWALLOW=0`）：翻页 19 次到页 9、编辑 7 次、`verdict=HOOKED-THEN-RELEASED why=0` |
| `NAVV5-trim` 211,564 B `2eacb316…` | 10 / 46 / 416 | ✅ **真机**：十页 + 按键/触摸双站点隔离（`kswinst=3 kswst=0`）；触摸后 AF 框行为待复验 |
| `navv6-LUT` 2081a145… / 217,800 B `086a1c62…` | 11 / 47 / 432 | ✅ **LUT 页真机**（`Off` + 15 个 LUT，可选可存）；✅ **Flight 2A 已飞**（219,852 B `3349ca0a…`）：dispatcher 路径、kind=0 mode=0；✅ **Flight 2B 已飞**（222,464 B `80352f11…`）：写入路径工作；✅ **Flight 2B2 已飞**（222,512 B `76bc4bfe…`）：**预览 + JPEG 均出 LUT**（`PANA4258.JPG` 文件蓝色，`apsel=3`、`apwrite=489`、`apwmode=7`）；`PANA4260.JPG`（F2B3 REFUSE 后）原色；🟡 **F2B3 首飞 REFUSE**（`cfg=23` 截断 + `why=0x16` 回放插卡，`lutapply=0`）；🟡 **F2B3b 短 CFG 已写 F:**（同 payload `9f20d762…`），待拍 JPEG（见下）|
| `navv6-UI` 221,524 B `1ef0177f…` | 11 / 47 / 432 | 🟡 **UI 任务钩子原型**（`UIHOOK=1 / UITEST=1`）；六套门禁 0 失败，卡包 `out/card-ui-proto/`，**未真机** |

> **LUT 应用为什么没成（2026-12-09 五次真机飞行取证）**
>
> | 事实 | 证据 |
> |---|---|
> | IP builder 在菜单期间从不运行 | `lutcalls=0`（12 s、37 s 两次飞行）|
> | 直写 kind=1 槽会让菜单起不来 | `LUT=1` + `LUTKEEP=1` 那次飞行没走到 `log_final()`；只读探针能读到值，说明地址可读，但写入致命或目标槽不对 |
> | 只读探针在前 8 槽没找到合法 mode | `lutrb=0xFF57ECE1`，`lutfind=0xFFFFFFFF`；kind=1 共 **164 槽**，只扫了前 8 槽 |
> | `lutst=-2` 是 BL 段地址错误（已修）| `0x041BAFC0 → 0x84758000` 差 2.15 GB；改用同段 `0x04758000` |
>
> **触发路径差异（已确认）**：GX80 的 `ip_tramp` hook 的是**单一调用点** `0xe6842` 的
> `bl 0xf7024`（取 image 指针，每次取都改 → 每帧生效）；GX9 移植时 hook 的是 **builder**
> `0x841BA9EC`（只在 event 0x304 跑）。地址表把 `0x841BAFC0` 标成"GX80 的 0xe6842"
> 是错的：`0xe6842` 是 `bl 0xf7024`，而 `0x841BAFC0` 是 `bl 0x841BA9EC`。
> **注意**：GX9 的 `0x8405056C` 是"取 image"的**函数**，GX80 的对应物是它的**调用点**
> `0xe6842`，不是函数入口。hook 函数入口会覆盖 **28 处**调用者（含早期初始化路径），
> 这是 v6 和 12-09 lookup 尝试的风险来源。
> 寄存器布局本身同构（`out/analysis-lut-section.md` 逐字段验证），差异在触发频率/调用点。
>
> **⚠️ 2026-12-09 历史：旧的 builder/lookup 路径已被真机否决，不要再试（AVIO 新路径见下）。**
>
> 三次真机尝试，证据逐次收紧：
>
> | # | 做法 | 结果 |
> |---|---|---|
> | 1 | hook IP builder（`0x841BAFC0`，原以为是 GX80 的对应物）| `lutcalls=0`，菜单期间从不触发 |
> | 2a | 从 swap hook 每帧直写 kind=1 槽 `0x0739D888` | **菜单没起来**（未走到 `log_final`）；写槽可能致命 |
> | 2b | 改为只读探针（先扫前 8 槽）| `lutrb=0xFF57ECE1`、`lutfind=0xFFFFFFFF`；地址可读，但前 8 槽无合法 mode（kind=1 共 164 槽）|
> | 3a | hook 取 image 函数 `0x8405056C`，trampoline 调 C 统计 | **读卡结束后相机自己关机** |
> | 3b | 同上，trampoline 改纯汇编计数（不调 C；仍有 16 B `push/pop` + 一个静态计数）| **读卡过程中死机**（拔电池恢复）|
>
> 3a/3b 的分层实验排除了"C 统计函数"这个变量：3b 不调用 C，仍然死机。**入口替换是主要嫌疑**
> （该函数被多任务、很可能还有中断上下文共用）。但 3b 仍有 16 B 栈使用和一个静态变量写，
> 也仍经过 `0x84758000` 的 12 字节 relay；这两条没有排除。中继桩的 **8 字节**转发桩在
> 正常 P 模式完整启动后已被证明可写（`GX9-刷机路径与更正.md` §6），但 **12 字节 relay 的
> 运行时可写性**仍只做过写入回读，没有验证执行时不被覆盖。
>
> **结论：三类做法都失败，停止投入。** 失败原因尚未完全隔离（入口替换、16 B 栈、
> 静态写、relay 覆盖都还在候选里），但"停止在真机上继续试"是当时的工程决定。
> LUT 页保留（能看到、能选、能存卡），但**不作用于画面**。
> 寄存器布局与 GX80 同构，不需要厂商级资料才能继续查；只是当前取证手段（卡载荷 hook）
> 不足以安全地碰这条路径。**不要再对 `0x8405056C`、`0x841BAFC0` 或 image 槽做任何写入/挂钩。**
>
> **🟡 2026-12-09 晚事实更新：AVIO 路径已定位，但写入尚未生效。**
>
> 反汇编确认的 AVIO 路径：
>
> ```
> 0x83F6FA42 / 0x83F6FB14        AVIO 输出任务（通道 0x23 / 0x22）
>   -> 0x8403D77A -> 0x8403D2A6 -> 0x8403D600
>      -> 0x8403E042 -> 0x8403EE68(channel, idx, aux, 1)
>         -> table[idx] @ 0x86357f08（8 x u32）
>            == 0 -> 0x8403EEA0（不调用 0x8403E990）
>            != 0 -> 0x8405056C(channel, idx) -> 0x8403E990(image+0x14E4)
>                    -> 0x8403E87E -> 0x84040D18 -> 0x84046828
>                    -> 0x85EEE9FC
> ```
>
> 真机 `AVPROBE=1`：`avtab` 8 槽全 1、`avtab2=0E/07..0D`、`avid=0`；
> kind=0 槽 0（`0x0738D028`）unit=0 / section mode=0 / 签名非零；
> kind=1 槽 0（`0x0739D888`）unit=`0x3776FB70` / section mode=`0xFF5FFCE1`；
> 全局表 `0x85EEE9FC` 全 0。
>
> `LUTWRITE=1` 写 kind=0 槽 0：`lw=1`、`lwmode=7`，但写入后 `lwavg` 仍全 0、
> `lwavm1`/`lwd1u` 未变；手动白平衡下退出菜单看取景，**没有 LUT**。
>
> `LUTWRITE=2`（退出后复制 kind=0 模板到 kind=1 + 写 LUT section）已于 2026-12-09 16:45
> 在旧卡（`086a1c62…`）上执行：`lw2=1`、`lw2mode=0x7`、`lw2avg` 全 0（立刻读），显示稳定。
> 该读数不能区分“没被消费”和“还没到下一帧 apply”；判 live 路径要靠 Flight 0 只读卡。
> 详见 [`PROGRESS.md`](PROGRESS.md) §1.5/§4。
>
> **仍然不要** hook `0x8405056C` 函数入口、`0x841BAFC0`，或盲写 image 槽。
>
> **✅ 2026-12-09 复查（以此为准；旧段保留为历史）**
>
> 完整推导与飞行计划见 [`out/analysis-route-review-2026-12-09.md`](out/analysis-route-review-2026-12-09.md)。
> 三条关键修正：
>
> 1. **apply 只有两个调用点**：`0x8403F31E bl 0x8403E990`（`avio+0x138 != 0xFF`）
>    与 `0x8403F7B6 b.w 0x8403E990`（`avio+0x138 == 0xFF`）。只钩这两条 4 字节分支，
>    不碰 `0x8405056C`、不碰 builder。
> 2. **真正的激活门是 `avio+0x138`**：`0x8403E042` 先读它；`== 0xFF` 时走
>    `0x8403F71E` 的固定图像路径（LCD `0x06359748` / HDMI `0x0635B854`），
>    该路径每次用 `0x8403F5BC` 把 flags/value/mode 清零，所以**一次性写槽活不过一帧**。
>    `0x06357F08[idx]` 不是 AVIO 的门：`0x8403EE6C movs r5,r0` + `bne` 表示 channel≠0
>    时直接跳过它。
> 3. **stride 是 `0x210C`，不是 `0x20CC`**：`0x843×4 = 0x210C`，section 写到 `0x2104`
>    仍在槽内（还差 8 字节）。旧口误已在本仓库地址表 §2.2 勘误。
>
> 另外：`flags` 必须是 **0x07**（nova 在 GX80 实测：`0x05` 只出色度，`0x07` 才是完整
> 3D LUT，取景和 JPEG 都生效）。`LUTWRITE=2` 如果上机，先确认 `avio+0x138`；
> 若为 0xFF，它写 kind=1 槽 0 就是写错对象。**新的正式方案首选 `0x8403E990` 入口钩
> （扇入 2、序言干净，一个 `b.w` 覆盖两条 apply 路径）+ 预打包表 + serial 递增 +
> `AWAY=1` 常驻**；双单点钩保留为 fallback。不再把"写槽"当正式方案。
>
> **✅ Flight 0 卡已写入（2026-12-09 16:5x）**：`out/card-lut-flight0/`，载荷 **218,780 B `5ec62ebd…`**、
> 语言包 55,200 B `2a48a366…`；CFG `AVPROBE=1/LUT=0/LUTWRITE=0`。只读 `avio+0x138`、
> `0x29C` 源指针、两条备用图像的 mode/签名与 shadow。卡上旧包/旧日志备份在
> `out/card-avprobe-backup-086a1c62/`；插卡步骤见卡内 `README.md`/`怎么用.txt`。
>
> **🟡 Flight 0 已飞（2026-12-09 16:51）**：载荷正确（`gxld=0x3569C`）、`intact=29/29`、
> 显示/输入稳定；但 `when=final` 的 AVIO 快照已被清零（`av138/avsrc/avalt*/avshadow` 全 0），
> **不能判 live 路径**。kind=1 slot 0 仍保留旧 `LUTWRITE=2` 的 section（`avm1=7`、自定义签名）。
> 日志：`out/hwlogs/20261209/FLIGHT0-5ec62ebd.NOVAHOLD.LOG`。
>
> **✅ Flight 2A 已飞（2026-12-09 17:53）**：`out/card-lut-flight2a/`，
> 载荷 **219,852 B / `3349ca0a…`**；CFG `LUTAPPLY=1 / LUT=0 / LUTWRITE=0 / AVPROBE=0`。
> 结果：`apst=0`、`apcalls=269`、`apbl=0/apbw=0/apoth=269`、`aplr=0x0403F323`、
> `apsec=0x0738E50C`、`apunit=0`、`apmode=0`、`apsig=0x8527C1F7/0xF35FFF5E`；
> 菜单稳定（`intact=36/36`、`held_ms=13525`）。`aplr` 证明实际走 **dispatcher**
> （0x04 alias + Thumb 位），`apoth` 是探针只比较 service/even 常量的分类 bug；
> `apsec` 是 **kind=0** slot 0，不是 kind=1。日志：
> `out/hwlogs/20261209/FLIGHT2A-3349ca0a.NOVAHOLD.LOG`。
>
> **✅ Flight 2B 已飞（2026-12-09 18:47）**：`out/card-lut-flight2b/`，
> 载荷 **222,464 B / `80352f11491b7b74d907eb9b12570e6d65d4a26576ad631df876ab9df20bcf4b`**；
> CFG `LUTAPPLY=2 / LUT=0 / LUTWRITE=0 / AVPROBE=0 / SWALLOW=3`，`NOVAUI.CFG` 带 `LUT_IDX=3`，
> `NOVALUTS.BIN` 必须在卡上。结果：`apst=0`、`apcalls=171`、`apbl=171`、`apbw=0`、
> `apwrite=171`、`apwmode=7`、`apwflags=7`、`apsel=1`、`apsec=0x0739AB54`（kind=0 slot 6）、
> `apwsig=0x00CD204F/0x554D63A9` 与 `apsh0=0x00CD204E` 在 byte0 不同。
> **写入路径工作**；但 `apsel=1` 说明 prepare 时 store 选择为 0，强制了 table 1，不是 `LUT_IDX=3`；
> `apwrite=apcalls` 说明固件每次 apply 前把 mode 重置为 0，**hook 必须保持安装**；
> 菜单本身冻结显示，**取景是否真的出图待确认**。日志：
> `out/hwlogs/20261209/FLIGHT2B-80352f11.NOVAHOLD.LOG`；旧 Flight 2A 日志保留在卡上。
>
> **✅ Flight 2B2 已飞：预览 LUT 生效（2026-12-09 19:08）**：`out/card-lut-flight2b2/`，
> 载荷 **222,512 B / `76bc4bfe81fe00cb0886c9afffa733877b14768bf87f1ff79effd37fc79edf9b`**；
> `LUTAPPLY=2 / LUTKEEP=1 / LUTSEL=3 / LUT=0 / LUTWRITE=0 / AVPROBE=0 / SWALLOW=3`。
> 结果：**预览画面出 LUT**（GL200，木头橙红→蓝），`apst=0`、`apcalls=489`、`apbl=489`、
> `apwrite=489`、`apwmode=7`、`apwflags=7`、`apsel=3`、`apsec=0x0739CC60`（slot 7）。
> **JPEG 也烧录了**：`PANA4258.JPG` 在电脑上直接看是蓝色（中心约 `(50,131,197)`、底部
> `(41,100,145)`）；`PANA4260.JPG`（F2B3 REFUSE 后）是原色。之前“JPEG 未生效”是看错 4260，已撤回。
> **`LUTKEEP=1` 会保留 apply 钩子：拔卡、关机重启都不清除，必须拔电池约 10 秒才恢复**；
> 这是测试卡，不能当日常卡。日志：
> `out/hwlogs/20261209/FLIGHT2B2-76bc4bfe.NOVAHOLD.LOG`。
>
> **🟡 Flight 2B3 首飞 REFUSE（2026-12-09 19:30）；F2B3b 短 CFG 待飞**：
> `out/card-lut-flight2b3b/`，payload 同 **222,448 B / `9f20d762…`**。
> F2B3 日志：`when=install verdict=REFUSE why=0x16 cfg=23`、`lutapply=0`、`apcalls=0`、`apwrite=0`
> ——CFG 注释太长，末尾 `LUTAPPLY=2`/`LUTSEL=3` 被 1024 B 解析器截掉；且在**回放模式**插卡，
> front buffer 像素守卫拒绝。**这次没有测到作者规则。**
> 回放里照片变蓝是**相机显示层 LUT**，不是 JPEG 文件：抽 `PANA4260.JPG`，木头像素约
> `(103,59,32)` 橙色。旧 `LUTKEEP=1` 钩子/ section 留在 RAM，关机/待机不清，**拔电池约 10 秒**。
> F2B3b 用**无注释短 CFG**（280 B，25 key）；飞法：**先拔电池 10 s → 回到 P/取景（不要回放）→
> 插卡 → 菜单起来 → 拍 JPEG → 退出 → 拔电池 10 s → 把 JPEG 拷到电脑看文件**。
> 判据 `cfg=25 / lutapply=2 / apst=0 / apwrite=apcalls / apwflags=5 / apsel=3 / apu0>0`，
> 拍 JPEG 后 `apu1>0`；PC 上 JPEG 仍橙色则 apply 只在显示层，需找 still/JPEG 编码路径。
>
> **🟡 UI 原型卡已构建（2026-12-09 晚，未上机）**：`out/card-ui-proto/`，
> 载荷 **221,524 B / `1ef0177f36ebcfd4bc9e9206d165936c763f51540723aec75b16c830461a3573`**，
> CFG `UIHOOK=1 / UITEST=1 / SWALLOW=3 / LUT=0 / LUTAPPLY=0`。它把 UI 任务的
> `bl msg_recv(0xC1,sp,-1)`（`0x03F6D5B4`）换成 `bl nv_ui_recv`（第三 relay `0x04758020`），
> 并用 `msg_snd 0x0421ACF4` 发固件自己的空闲 tick 唤醒阻塞的 UI 任务；日志判
> `uist=0 / uirecv>0 / uiself=1`。六套门禁 0 失败。**F: 目前是 Flight 2B3b 短 CFG 卡，本包未写入。**

> `NAVV5` = navv4 + 新增 6 页 + `SWALLOW=0..3` 输入隔离 + `cp_patch` 代码写入原语。
> **`NAVV5-trim`** 在此基础上按 GX9 原生菜单（`out/gx9_allmenu.xml`，menu model 2.0）裁剪：
> 删 Exposure / Focus 两页（GX9 原生就有）、Image Quality 只剩 Texture、Overlays 去掉 Frame guide、
> Looks 去掉 Cinelike D/V 与 L.Monochrome D 两个开关（GX9 Photo Style 原生值）。
> 改动以补丁集形式保存在 [`patches/gx9-nova-menu/`](patches/gx9-nova-menu/README.md)（基线 `18e93af`）。

**怎么用**：卡根放 `GX9LDR.BIN` + `NOVALANG.BIN` + `NOVAHOLD.CFG`；取景时热插卡（或开机前插卡），
3–10 秒接管显示；`←/→` 翻页、`↑/↓` 选行、`MENU/SET` 编辑/确认、`Fn2` 或 `AF/AE LOCK` 退出。
菜单默认只保持 60 秒（`HOLD=60000`，上限不可再高）；退出后要拔插一次才会再次触发。
`AWAY=1` 可改为常驻（到期隐藏、按 `AWAYKEY` 唤起，`AWAYMAX` 兜底退出）；默认 `AWAY=0` 行为逐字节不变，**未真机**。

**已知限制（重要）**：
1. **串键 / 串触摸**：默认 `SWALLOW=0`，相机仍消费按键与触摸（↓ 可能打开自拍/驱动模式、点屏会改对焦区域）。
   `SWALLOW=1/2/3` 可在菜单期间静音按键发布者 `0x041B4EE4` / 触摸构造 `0x041F8A8A`（两处原地 4 字节补丁，
   失败关闭、写后回读）。**真机（2026-12-09）**：`SWALLOW=3` 下按键 patch 成功、矩阵键串键消失
   （`kswinst=1`、`kswq=1`、`kswl=0`）；触摸构造器 patch 已能应用（2026-12-09 晚 `kswst=0`），
   但“点屏后 AF 框是否还移动”待独立复验；完整触摸 tramp（P-1）前置 `cp_patch` 已就绪但未接入。
   边界：只静音“矩阵键/触摸 → 相机 GUI”的事件发布（`msg 0xE8001` / `0xE8410`），
   **不涉及电源拨杆、快门释放、镜头/存储/USB**——电源开关走独立电源管理域（`0x841FE7AC`/`0x841FE82A`，`0xFF0B001C` bit30/31），
   不读 `0x062191A8`、不调用 `0x041B4EE4`；菜单退出或 60 秒超时即写回原字节。
2. **值写相机仍未接通，但 `p_ui_call` 底座已有原型**：上游 NOVA 的正解是 `natmenu` 的
   **level-2 commit + UI 任务队列**（`nm_set` → `p_ui_call` → 固件自己的 `l2_handler` → 读回），
   不是直接写设置块。GX9 的 `p_ui_call` 已在 `navv6` UI 原型里实现（`native_gx9.c`，
   `UIHOOK=1`，站点 `0x03F6D5B4`，第三 relay `0x04758020`，装钩后用固件空闲 tick 唤醒 UI 任务）；
   **离线构建通过，未真机**。旧 `plat_gx9.c` 的 `-1` 桩只在 `PLAT_GX9_ALLOW_UNPORTED` 下编译。
   下一步是 N2：把已知 setter 包成 `gx9_nm_set`；详见
   [`out/analysis-native-menu-upstream-2026-12-09.md`](out/analysis-native-menu-upstream-2026-12-09.md)
   与 [`out/analysis-gx9-ui-task-p_ui_call-2026-12-09.md`](out/analysis-gx9-ui-task-p_ui_call-2026-12-09.md)。
   3 轮单字段流程（Metering `0x0F070` → Focus Mode `0x0F1D0` → Picture Quality `0x0F067`，含往返确认）
   见 [`archive/sessions/out-dispatch-camset-2.md`](archive/sessions/out-dispatch-camset-2.md)；`nav_cs_write()` 在 diff 定案前不会写。
3. 相机页（Image Quality / Video / Overlays）的「值」目前只改显示，不写相机设置。
4. `NAVV5-trim` 已真机（十页；按键/触摸 patch 均应用，`kswst=0`）；触摸后 AF 框行为待复验；`AWAY=1` 仍未真机。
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
| 四核 icache 一致性 | `0x843269A0` 只失效本核，**最大未解风险** |
| `KEY_SITE` | ✅ `0x062191A8`（真机实测，UP/DOWN/SET/BACK/AFAE） |
| `touch_hook` / `29:59` / `SRC_SITE0/1` | 未定位；`29:59` 在 `NAVV4` 只是 Video 页的显示模型，未接真实录像限制 |
| 串键 / 串触摸隔离 | 按键 ✅ 真机（`kswinst=3`）；触摸 patch ✅ 应用（`kswst=0`），AF 框行为待复验（见 §2.1） |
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
| [`out/analysis-route-review-2026-12-09.md`](out/analysis-route-review-2026-12-09.md) | **LUT 路线复查：两个 apply 调用点、`avio+0x138`、飞行计划** |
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
