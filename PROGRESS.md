# GX9 × NOVA 进度与待办

> 2026-12-09 晚 · 当前分支 `main` · 相机正常工作
> 本文是顶层进度快照；细节见 `README.md` §2、`GX9-交接文档-当前状态.md` §2、
> `out/analysis-luminol-s5-lut.md` 与 `GX9-地址表-v0.md`。

---

## 0. 一句话

**菜单、输入隔离、刷机/救回已经跑通；LUT 实时应用从“已停止”重新打开——已找到 AVIO 输出层的
apply 路径，现在卡在“AVIO 的 8 槽状态表 `0x86357f08` 里哪个槽是激活的”，只差一次真机只读探针。**

---

## 1. 当前状态

| 项 | 状态 | 证据 |
|---|---|---|
| 相机 | ✅ 正常工作 | 多次真机飞行 |
| flash | `GX9_auto_stage1_3key.bin`（项目公钥 + 三键入口恢复官方） | README §2 |
| 刷写 / 回滚 | ✅ 回放模式可用 | 已验证两次 |
| 黑屏救回 | ✅ `PLAYBACK + Q.MENU` + 插卡 | 真机 |
| 三键冷启动 | ✅ 国行组合 `Playback + AF/AE LOCK + ↑` | 真机 |
| 卡载荷 | ✅ 三键 / auto / 热插卡 | 真机 |
| NOVA 菜单 | ✅ **11 页 / 47 行 / 432 值**，翻页、编辑、持久化、中文 | `navv6-LUT` 真机 |
| 按键隔离 | ✅ `SWALLOW=3`：`kswinst=3`，矩阵键串键消失 | 2026-12-09 真机 |
| 触摸隔离 | ✅ **本次 `kswst=0`**：触摸构造器 patch 也成功 | 2026-12-09 晚真机 |
| LUT 页 | ✅ `Off` + 15 个 LUT，可选、可存 `NOVAUI.CFG` | 真机 |
| LUT 图像应用 | 🟡 **路径已定位，待真机确认激活槽** | 见 §2 |
| 相机设置写入 | 🟡 3 个 setter 候选，全部 `verified=0`，未接线 | `nav_camset.c` |
| Photo Style / tone | 🟡 地址齐（表 `0x844CB6B4`、tone `0x844CAEFE`、重算位 `+0xFBC bit6`），未接线 | 地址表 |
| 视频增强 / S9 菜单 / Webcam | 🔴 未开始 | — |

---

## 2. LUT 实时应用：当前结论

### 2.1 之前的失败（已停止，不要再试）

| 做法 | 结果 |
|---|---|
| hook builder `0x841BAFC0` | `lutcalls=0`，菜单期间不触发 |
| 从 swap hook 每帧直写 kind=1 槽 | 菜单没起来（写槽可能致命） |
| hook `0x8405056C` 函数入口（C / 纯汇编） | 读卡后关机 / 读卡中死机 |

**教训**：不要 hook 函数入口，不要在没有确认目标槽之前盲写。GX80 的 `ip_tramp` 挂的是
**单一调用点** `0xe6842`，不是 `0xf7024` 的函数入口。

### 2.2 新发现：AVIO 输出层的 apply 路径

```
0x83F6FA42 / 0x83F6FB14        AVIO 输出任务（通道 0x23 / 0x22）
  -> 0x8403D77A(chan, ?, avio)
     -> 0x8403D2A6
        -> 0x8403D600           读 avio+0x13c / +0x140
           -> 0x8403E0B4 / 0x8403E042
              -> 0x8403EE68(channel, idx, aux, 1)
                 -> table[idx] @ 0x86357f08（8 x u32）
                    == 0 -> 0x8403EEA0 轻量路径，**不应用 LUT**
                    != 0 -> 0x8405056C(channel, idx) -> 0x8403E990(image+0x14E4)
                            -> 0x84040D00 / 0x84040D0C（AVIO 控制）
                            -> 0x8403E87E -> 0x84040D18 -> 0x84046828
                               -> 全局 LUT 表 0x85EEE9FC
```

关键结构：

| 项 | 值 |
|---|---|
| AVIO 结构 | `0x86357328` |
| `+0x13c` | **idx**（传给 `0x8405056C` 的第二个参数） |
| `+0x140` | aux（第二个字段） |
| 槽状态表 | `0x86357f08`，**8 × u32** |
| 伴随状态表 | `0x86357f28`，**8 × u16** |
| LUT apply | `0x8403E990(image+0x14E4)` |
| 全局 LUT 表 | `0x85EEE9FC` |

**结论**：LUT 不是“等 builder 每帧跑”，而是 **AVIO 输出路径每次输出时应用**。builder 只负责
在 event 0x304 更新 image。只要写对 AVIO 认可的槽，LUT 就会在下一帧生效。

### 2.3 真机探针结果（2026-12-09 晚）

```
avid=0  avaux=0  avimg=0x0739D888  avmode=0xFF5FFCE1  avsig=0x96964D0F/0xD2ECF33B
kswreq=3  kswinst=3  kswst=0
```

- `avid=0`：AVIO 当前选的 idx 是 0。
- `avimg=0x0739D888`：`0x8405056C(1, 0)` 的返回值，kind=1 基址。
- `avmode=0xFF5FFCE1`：**非法 mode**（合法 0..0x4D）。说明该槽的 LUT section 未初始化，
  或者 `0x8403EE68` 因 `table[0]==0` 走了轻量路径，根本没读这个 section。
- `kswinst=3 kswst=0`：按键 + 触摸两个 patch 都成功，屏蔽已恢复。

### 2.4 下一步（只差一次真机）

最新探针（`GX9LDR.BIN` 215,076 B / `b1de6217…`）已加：

```
avtab=0x......../...   # 0x86357f08[0..7]
avtab2=0x..../...      # 0x86357f28[0..7]
```

读回后判读：

- `avtab[1..7]` 有非零：那些是 AVIO 认可的 LUT 槽；把 LUT 写到那个槽。
- `avtab[0..7]` 全 0：当前没有激活槽；需要找谁写 `0x86357f08`（Photo Style / LUT 开关路径），
  或手动置位。

---

## 3. 已完成

- 固件解密 / 重打包 / 项目签名 / 回放刷写 / 救砖。
- 卡载荷（三键、auto、热插卡）+ 显示接管（swap funnel + OSD 合成）。
- NOVA 菜单 11 页 / 47 行 / 432 值，中文、翻页、编辑、持久化。
- 按键隔离（`SWALLOW=3`，`kswinst=3`）；触摸隔离（`kswst=0`）。
- LUT 页 UI（`Off` + 15 个 LUT，可选可存）。
- LUT 的 AVIO apply 路径、AVIO 结构、8 槽状态表已定位。
- Luminol（S5）实时 LUT 机制研究：AVIO 层、单一 BL、slot 表、dirty、Playback/HLG/V-Log guard。

---

## 4. 待做：纯静态分析（不需要相机）

| # | 任务 | 目标 |
|---|---|---|
| S1 | 分析 `0x86357f08`（table）与 `0x86357f28`（table2）的写入者 | 找谁激活 LUT 槽 |
| S2 | 反汇编 `0x8403EEA0` 轻量路径 | 确认 `table[idx]==0` 时到底做了什么 |
| S3 | 反汇编 `0x8403E990` / `0x8403E87E` / `0x84040D18` / `0x84046828` | 确认全局表 `0x85EEE9FC` 的格式与硬件消费方式 |
| S4 | 反汇编 `0x83F6FA42` / `0x83F6FB14` 的 AVIO 任务入口 | 确认 `0x86357328` 的初始化/更新时机 |
| S5 | 对比 GX9 LUT section 与 S5 0xBEEF 表 | 确认节点轴序/签名可复用性 |
| S6 | 把 `AVPROBE` 探针整理成正式补丁 | `patches/gx9-nova-menu/0008-…` |
| S7 | 更新地址表 / 总纲的 LUT 段落 | 加入 AVIO 路径与 8 槽表 |
| S8 | 分析 `table2` 高字节与 `0x86126b28+0x71c` | 确认槽有效位/初始化标志 |

---

## 5. 待做：需要真机

| # | 任务 | 前置 | 风险 |
|---|---|---|---|
| H1 | 读 `avtab[0..7]` / `avtab2[0..7]`，找激活槽 | 最新 BIN 已就绪 | 只读，低 |
| H2 | 读激活槽 image 的 mode/signature | H1 | 只读，低 |
| H3 | 写激活槽的 LUT section（备份 + `dcache_clean` + 读回） | H2 确认 mode 合法 | 中；失败恢复 |
| H4 | 如果 `avtab` 全 0：找/写 `table[idx]`，或让相机进入 LUT 模式 | S1/S2 | 中；先只读 |
| H5 | 验证写 LUT 后取景/拍照画面变化 | H3 | 中 |
| H6 | 触摸隔离复验：点屏不再改对焦区域 | `kswst=0` 已成功 | 低 |
| H7 | `AWAY=1` 常驻真机验证 | 代码已完成 | 低 |
| H8 | camset 3 行候选的单字段真机 diff | S6/地址表 | 中；只读 diff |
| H9 | P-1 touch tramp 的 `install()` 接入 + 真机可写性 | `cp_patch` 已就绪 | 中 |
| H10 | `0x8407D030` 卡加载点真机刷入 | 离线包已审计 | 高；有回滚 |

---

## 6. 关键地址速查

| 用途 | 地址 |
|---|---|
| AVIO 结构 | `0x86357328` |
| AVIO idx / aux | `+0x13c` / `+0x140` |
| 槽状态表 table / table2 | `0x86357f08` / `0x86357f28` |
| AVIO apply 入口 | `0x8403D77A` -> `0x8403EE68` -> `0x8403E990` |
| 取 image | `0x8405056C(kind, idx)`；kind=1 → `0x0739D888 + idx*0x210C` |
| LUT section | `image + 0x14E4`，mode `+8`，签名 `+0xB70` |
| 全局 LUT 表 | `0x85EEE9FC` |
| builder / hook 点 | `0x841BA9EC` / `0x841BAFC0`（**不要再 hook**） |
| 按键 / 触摸 patch | `0x041B4EE4` / `0x041F8A8A`（`SWALLOW=3`） |
| 设置块 | `0x03EAF000`，长 `0x664` |
| PS 重算位 | `settings+0xFBC` bit6 |

---

## 7. 安全边界

- **不要再** hook `0x8405056C` 函数入口、`0x841BAFC0`、或盲写 image 槽。
- 新路径只碰 AVIO 的 `0x86357f08` / `0x85EEE9FC` 之前，先只读；写前备份、写后读回。
- 卡载荷不持久，异常时拔卡重启即可。
