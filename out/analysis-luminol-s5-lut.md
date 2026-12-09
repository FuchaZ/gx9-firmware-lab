# Luminol（S5）实时 LUT 实现与 GX9 可借鉴点

> 2026-12-09 · 只读研究 · 对象：<https://github.com/LumiMod/Luminol>（DC-S5/S5D V2.90）
> 本地克隆在会话 scratch；本文只记录结论、地址与可复现的下一步，不包含上游代码。

---

## 0. 一句话

S5 的实时 LUT **不是**“每帧 CPU 烘焙像素”，而是 **AVIO 输出/监看层的 9³ 硬件 LUT**：
CPU 只在**参数变更时**改一个 slot 指针 + 置 dirty，硬件每帧自己查表。
它 hook 的是 `lv_lut_update_all` 内的**三个单一 BL 调用点**，**从不替换函数入口**。
这两点正好对应 GX9 12-09 失败的两个根因：hook 错了层（builder/取 image），也 hook 错了粒度（函数入口）。

---

## 1. S5 的 Live View 硬件 LUT

### 1.1 数据结构

| 项 | 值 |
|---|---|
| LUT 格式 | 9³ = 729 节点 × 4 B，6-bit RGB，`{0xBEEF, 1}` 头 + 八分体乱序 |
| 单槽大小 | 2,944 B（1472 × u16；`+0x04` 起 1458 × u16 节点 + 24 B pad） |
| 槽位指针表 | `0x08A9D47C`，`uint32_t[8]`，自定义 LUT 用 **Slot 1..4** |
| 应用函数 | `0x066AE6BC` `lv_lut_apply(slot, lcd_en, hdmi_en)` |
| 更新入口 | `0x066AE6EC` `lv_lut_update_all`，内含 3 个 BL |
| 触发链 | 改 ISO/快门/光圈/WB/风格/模式拨盘 → `0x0645CED6 → 0x0645A9B2` 覆写 `0x08CC576A/B/C` → `0x064526BA → 0x066AE6EC` |
| 脏标志 | `0x08A9D471`（force dirty，LCD/HDMI）、`0x08AA0CB6/B9`（LCD/HDMI dirty） |
| 显示模式 | `0x08AA0CA7`（`2` = Playback/Auto Review） |
| 抑制态 | `0x08AA45B5`（`!=0` 时 `0x066B40B6` 跳过 AVIO View Assist 推送） |

### 1.2 三个 hook 点（都是 BL，不是函数入口）

| 调用点 | 原目标 | 作用 |
|---|---|---|
| `0x066AE702` | `BL 0x066A2034` | HLG 门控：启用自定义 LUT 时绕过 HLG |
| `0x066AE7C4` | `BL 0x066A07F4` | V-Log 门控：启用时走自定义入口 |
| `0x066AE7DC` | `BL 0x066AE6BC` | **唯一 `lv_lut_apply` 调用点**：改 Slot 1 指针 + 置 dirty + 调原 apply |

上游注释明确写着：**严禁 `hook_inline(0x066A07F4)`**，否则会污染 Playback/测光/ISO 路径。

### 1.3 状态机要点

- **Live View**（`disp_mode != 2`）：把 Slot 1 指向自己的 0xBEEF 表，置 force dirty，调 `lv_lut_apply(1,1,1)`。
- **Playback / Auto Review**（`disp_mode == 2`）：**恢复原厂 Slot 1**；若启用了直出烘焙，把 apply 参数压成 `(0,0,0)`，避免回放双层 LUT 和 AVIO 3D-LUT 抖动。
- **抑制态**（`suppress != 0`）：不立刻推送，记 `pending_dirty` / `pending_disable`，等抑制解除再推；绝不把 `0x08A9D471` 卡在 1。
- **关闭**：绝不预先清零 `LCD_VA_TYPE`/`HDMI_VA_TYPE`，否则 `avio_plane_log_change` 提前返回，LUT 关不掉。

---

## 2. S5 的 SOOC JPEG LUT（另一条路）

- 17³（4,913 节点）或 33³（35,937 节点）**Direct-YCbCr** 表，CPU/NEON 在 CDU 硬件 JPEG 编码器的像素缓冲上逐像素四面体插值。
- Hook 的是 CDU 编码器调用点 `0x06890D38` / `0x0677A6E6`，配合 Still DAG 串行化、Pass-2 去重、行指纹。
- 这条路的代价是“每张照片 CPU 烘焙”，不是实时取景；GX9 要做的是 **Live View 硬件 LUT**，不是这条路。

---

## 3. GX9 固件里的对应物（本轮反汇编）

| GX9 地址 | 作用 | 与 S5 的关系 |
|---|---|---|
| `0x8405056C(kind, idx)` | 取 image 指针；kind=0 → `0x0738D028`（8 槽），kind=1 → `0x0739D888`（164 槽），stride `0x210C` | 类似 S5 的“槽表”，但 GX9 一个槽是一整张 image，不是纯 LUT 表 |
| `0x841BA9EC` | IP builder：`memcpy(image, template, 0x210C)` → section init `0x8403EBBE` → 尾部 `0x840DAD78` | 类似 S5 的 `lv_lut_update_all`（构建/更新） |
| `0x841BAFC0` | builder 的唯一 BL 调用点（event 0x304） | 不是每帧；12-09 已证明菜单期间 `lutcalls=0` |
| `0x840DAD78(mode, buffer)` | 构造 `{mode, 0x40, 0x30, buffer}` → `0x840FE1BA` → `0x841D5538` | **读回** `0x7c022000` 的 IP 寄存器到 buffer，并置 `0x7c024600` 控制位；不是 apply |
| `0x841D5538` | `ldrh [0x7c022000] → strh [buffer]`，48×64 个 u16；写 `0x7c024600` 的 `0x200/0x400/0x800` 通道位 | 证明 GX9 的 IP 寄存器有 `0x7c02xxxx` MMIO 映射 |
| `0x841C7E80` | 按 style/字段设置 LUT section 的 unit/flags/mode（含 `mode=7`） | 配置 section，不是硬件 apply |
| `0x8403F7C2` | tone 曲线百分比调整（`sdiv`/`strh`） | 与 LUT apply 无关 |
| `0x8403E882` | 检查 unit/mode==7，比较并拷贝 8 字节签名 | 签名管理，可能是“是否重载”的判定 |
| `0x7c022000` / `0x7c024600` | IP/AVIO 寄存器区 | 全镜像有 499 处 `0x7c02xxxx` 字面量引用；`0x840411xx`、`0x8403D9C0` 等是 AVIO 路径候选 |

**结论**：GX9 有与 S5 同构的 9³ 729 节点硬件 LUT，也有 AVIO 寄存器层；但 GX9 的 `lv_lut_apply` 对应物**尚未定位**。`0x840DAD78` 是读回，不是 apply。

---

## 4. 可借鉴的六条

### 4.1 只 hook 单一 BL 调用点，不 hook 函数入口

S5 的三个 hook 点全是 `BL`，保留原函数、链式调用。
GX9 的 v6 和 12-09 lookup 尝试都 hook 了 `0x8405056C` 的**函数入口**（25 处调用者，含早期初始化/中断上下文），这是 3a/3b 死机的主要嫌疑。
**下一步应 hook builder 内的 `bl 0x8405056C` 调用点**（`0x841BA9F8` / `0x841BAA04`）或 builder 尾部 `0x841BAAB8`，影响面从 25 处降到 1–2 处。

### 4.2 找 AVIO/监看层的 apply，不要找 IP builder

S5 的实时 LUT 在 AVIO 输出层（`0x066AE6BC`），不在 ISP 主路径。
GX9 的 builder 只负责“构建 image”；真正让硬件使用 LUT 的可能是 AVIO 层的另一个函数（`0x7c02xxxx` MMIO 附近）。
**下一步**：反汇编 `0x840411xx` / `0x8403D9C0` / `0x8403E882` 的调用链，找接受 `(slot, lcd_en, hdmi_en)` 或写 `0x7c024600` 的小函数。

### 4.3 slot 指针表 + dirty 标志

S5 用 `0x08A9D47C[1..4]` 指向 LUT 表，用 `0x08A9D471` + `0x08AA0CB6/B9` 强制推送。
GX9 的 kind=0 8 槽可能就是 AVIO 的 8 个 slot（每槽一整张 image，含 `0x14E4` section）；kind=1 164 槽是 IP 工作池。
**下一步（只读）**：扫 kind=0 的 8 个槽的 `+0x14E4+8` mode 字段，看是否有合法 mode（0..0x4D）；再扫 kind=1 的 164 槽（12-09 只扫了前 8 槽）。

### 4.4 更新时机是“参数变更”，不是每帧

S5 的 `lv_lut_update_all` 由 ISO/快门/光圈/WB/风格/模式拨盘触发；硬件 LUT 持续生效。
GX9 的 event 0x304 可能是类似事件，但用户试过的常规参数都不触发；需要找真正的触发条件（可能是分辨率/输出模式/AVIO 配置）。
**下一步**：追 `msg 0x5B` 的发送方（地址表已定位 4 处 `msg_snd`），看 event 0x304 到底由什么驱动。

### 4.5 Playback / HLG / V-Log guard

S5 在回放时恢复原厂 slot、抑制 AVIO V-Log View Assist；在 HLG/V-Log 风格下走门控。
GX9 如果找到 apply 路径，也必须做同样的 guard，否则回放/自动回看会出现双层 LUT。

### 4.6 hook_bl 的链式/安全实现

Luminol 的 `s5_hook_bl()` 只替换 BL 调用点，保留原函数，支持多插件链式 hook、原子写与回读。
GX9 的 `cp_patch` 应采用同样原则：**只改单一 BL，不替换函数入口；写后回读；失败关闭**。

---

## 5. 下一步实验（只读 / 低风险，按优先级）

1. **只读扫槽**：在现有菜单探针里加 kind=0 的 8 槽 + kind=1 的 164 槽 mode 扫描，日志输出 `lut0..7` / `lutfind`。不改任何相机状态。
2. **只读反汇编**：`0x8403E882` 的调用者、`0x8403EFC0` 的完整函数、`0x840411xx` / `0x8403D9C0` 的 AVIO 路径，找 `lv_lut_apply` 对应物。
3. **单点计数 hook**：如果必须 hook，先 hook `0x841BA9F8` / `0x841BAA04`（builder 内单一 BL），只做纯汇编计数，不调 C、不读卡；确认频率/上下文。
4. **找 event 0x304 的触发条件**：从 `msg 0x5B` 的 4 个发送方反推，或真机只读观察 `msg_recv` 频率。
5. **验证 `0x7c02xxxx` 可读性**：真机只读探针读 `0x7c022000` / `0x7c024600`，确认 MMIO 区可访问、值稳定；不可写之前不要写。

---

## 6. 边界与风险

- S5 的地址、结构、slot 表**不能直接搬到 GX9**；只能借鉴“层/粒度/时机”的方法。
- GX9 的 `0x7c02xxxx` 区可能是 AVIO 硬件寄存器，读错/写错可能冻结相机；先只读。
- 12-09 已证明 `0x8405056C` 函数入口 hook 会死机；**不要再对函数入口做任何写入/挂钩**。
- 本文的 GX9 反汇编结论均来自 `out/fw15/program.bin`（官方 1.5 明文），未接触相机。
