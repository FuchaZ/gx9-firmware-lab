# out · 分析产物索引

> 本目录是**分析记录**，不是操作手册。现行状态见 [README.md](../README.md) 与 [PROGRESS.md](../PROGRESS.md)。
> 大体积产物（`fw15/`、`packages/`、`card-*/`、`mem/*.bin`、`eep_dump/`）不入库，见 `.gitignore`。

## 状态图例

| 标记 | 含义 |
|---|---|
| **现行** | 当前结论仍以它为准 |
| **参考** | 仍有证据价值，但不是第一入口 |
| **历史** | 当时的过程记录，结论可能已被取代 |

## 优先读

> **2026-12-11 傍晚状态：hookmsg 事故已关闭，相机已恢复到开发基线**
> （卡加载点固件 `0x0154` + `88bac8f7` 载荷 + w300 中文；菜单呼出/隐藏与 LUT 均正常）。
>
> - 完整复盘（时间线/根因/恢复决策树）：[`../docs/rescue/POSTMORTEM-2026-12-11.md`](../docs/rescue/POSTMORTEM-2026-12-11.md)
> - 从官方恢复基线：[`../docs/flash/RESTORE-DEV-ENV.md`](../docs/flash/RESTORE-DEV-ENV.md)
> - 事故期间“需编程器”的结论已作废；“触发要拍照写卡”是 `0x8407D030` 落点行为，不是失败。
> - 下面标注“待上机”的 `card-*` 现在可以按各自 README 上机。

| 文档 | 内容 | 状态 |
|---|---|---|
| [analysis-novax9-2026-12-10.md](analysis-novax9-2026-12-10.md) | **novax9 v0.1.0 外部项目调研 + 一次未成功的上机尝试**：EEPROM policy + 1.6 固件安装链、官方 1.5 固件 diff、loader `0x847E0000`、326 表 NLUT 兼容性与转包、§14 实机记录 | **现行（含未成功上机尝试）** |
| [analysis-nova-menu-roadmap-2026-12-10.md](analysis-nova-menu-roadmap-2026-12-10.md) | **NOVA 菜单推进路线（三方核查）**：当前卡/源码分支、上游 key_after、navv10 设置线、下一步 P0–P2 | **现行（只读核查；P0-1 N12 已上机，见 §10）** |
| [analysis-native-menu-upstream-2026-12-09.md](analysis-native-menu-upstream-2026-12-09.md) | **上游 natmenu 的 level-2 commit + UI 任务队列**：值写相机的正解与 GX9 缺口 | **现行** |
| [analysis-gx9-ui-task-p_ui_call-2026-12-09.md](analysis-gx9-ui-task-p_ui_call-2026-12-09.md) | **GX9 UI 任务收消息点 `0x03F6D5B4`**：`msg_recv(0xC1,sp,-1)` 与 `p_ui_call` 方案 | **现行** |
| [analysis-route-review-2026-12-09.md](analysis-route-review-2026-12-09.md) | **2026-12-09 路线复查**：LUT 两个 apply 调用点、`avio+0x138`、三次飞行计划 | **现行** |
| [analysis-lut-section.md](analysis-lut-section.md) | LUT section 字段布局逐项实测 | **现行参考** |
| [analysis-ldrhook-p0.md](analysis-ldrhook-p0.md) | 新卡加载点 `0x8407D030` 离线包与审计 | **现行参考** |
| [analysis-native-loader.md](analysis-native-loader.md) | 最小原生插件 loader（A 方向原型） | **现行参考** |
| [analysis-swap-probe-plan.md](analysis-swap-probe-plan.md) | 显示冻结范围探针设计与风险 | **现行参考** |
| [analysis-upstream-nova-nonlut-2026-12-10.md](analysis-upstream-nova-nonlut-2026-12-10.md) | **上游 NOVA 除 LUT 外的可移植功能调研**：视频规格/评级/容器后处理/设置通道；含证据等级与 P0–P3 | **现行（只读调研）** |
| [analysis-10bit-gx9-2026-12-10.md](analysis-10bit-gx9-2026-12-10.md) | **GX9 内录 10bit 现状**：`postboot5` 有 102 个 10bit 档位定义但运行时全 `enable=no`；推翻“硬件不存在” | **现行（只读；取代主报告 10bit 结论）** |
| [lut-static-report-2026-12-10.md](lut-static-report-2026-12-10.md) | **LUT 静态收口早报**：flags、727/729 轴序、零写探针、多表、调用点钩；实际解决了什么 | **现行（LUTFLAGS=0x07 已上机；0x05 对照/多表/LUT3D_HOOK 未上机）** |
| [lut3d-hook-report-2026-12-10.md](lut3d-hook-report-2026-12-10.md) | 子会话的 `LUT3D_HOOK` 调用点钩报告：95/95 hook、39/39 pack、接线与未证边界 | **现行（静态）** |
| [card-safety-gates-2026-12-10/README.md](card-safety-gates-2026-12-10/README.md) | **安全闸门卡**：FUSE/SAFE/IDGATE + GX9S 自校验的本地 v8 卡包 | **现行（2026-12-10 已上机通过）** |
| [analysis-nova-trigger-after-novax9-2026-12-11.md](analysis-nova-trigger-after-novax9-2026-12-11.md) | **触发变化排查（修正版）**：12-08 热插卡 5 秒成功路径、`0x8407D030` + 152 B stub；ROM BACKUP 实测已排除 EEPROM policy，只有 `GX9U` 卡/用户元数据差异待查；reset 暂不做 | **现行（policy 已排除；卡套嫌疑下降；auto loader/旧 dump 待选）** |
| [INCIDENT-2026-12-11-hookmsg-boot-loop.md](../docs/rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md) | **事故记录（未解决）**：hookmsg 固件把读卡 hook 提前到 `0x8407CF9A`（媒体任务循环第一轮），文件系统未就绪 → 插卡即崩并循环重启；**拔卡可用**。已试 8 种软件手段全部失败（gate patch / 软关机 / 三键 / PLAYBACK+Q.MENU / 改字面量 / 改 status），根因是 `0x9c` 只写 D-cache 而媒体任务启动会刷新它。需编程器整体重刷 flash | **现行（必读）** |
| [RESCUE-PLAN-2026-12-11.md](../docs/rescue/RESCUE-PLAN-2026-12-11.md) | **拯救方案（2026-12-11）**：按成功率/风险排序的 A–G 七套方案。首选 **三键 ↓ + 官方包改名 `MC282.upd`**（2026-12-08 同条件读包走通；当前 flash 公钥已回官方，`0x510` 跳过版本比较）；备选全零签名高版本包、uncached 幂等门、service mode 插卡诊断、送修 | **现行（事故后必读）** |
| [SERVICE-MODE-FLASH-PROCEDURE.md](../docs/rescue/SERVICE-MODE-FLASH-PROCEDURE.md) | **唯一真机验证过能刷入的流程**：service mode 写「项目公钥」（+ `policy=1`）→ **不关机直接拔线** → 插卡进回放按「是」。含 12-08 两次/12-11 一次实测、时间窗口、故障对照 | **现行（刷机必读）** |
| [analysis-hookmsg-2026-12-11.md](analysis-hookmsg-2026-12-11.md) | **hookmsg 包（已上机，失败）**：把读卡前移到 `0x8407CF9A`（媒体循环每轮取消息前）+ `status[0x14]` 幂等门；顺带修掉 `gx9_loader_blob.py` 的 2 B/4 B 占位 bug。**`v154_signed` 已刷入相机，结果插卡必崩**，见 [INCIDENT](../docs/rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md) | **历史（已上机；方案失败）** |
| [analysis-novax9-menu-mount-2026-12-11.md](analysis-novax9-menu-mount-2026-12-11.md) | **novax9 菜单挂载逆向**：v0.1.0/v0.1.3 的 4 个 hook（key `0x041B5C12`、LUT `0x0403F31E`、显示 `0x041D82C8`/`0x041D8348`）；无 swap funnel、无任务；0.1.1–0.1.3 release 线索 | **现行（只读逆向）** |
| [card-trigger-hotplug-2026-12-11/README.md](card-trigger-hotplug-2026-12-11/README.md) | **触发隔离测试卡**：同一 N12 载荷，A/B/C 三组 CFG 分离 `SETTLE`、三闸门、`PERSIST` | **待上机** |
| [card-1cda2a30-baseline-2026-12-11/README.md](card-1cda2a30-baseline-2026-12-11/README.md) | **1cda2a30 基线卡**：12:18 原 5 件套 + 原 CFG，用于换卡/FAT32 复测“插卡即出菜单” | **待上机** |
| [analysis-task-model-2026-12-11.md](analysis-task-model-2026-12-11.md) | **card-only task 模型实验**：entry 只 `acre_tsk`、24 KiB 栈、任务里跑 `entry_after_init`；静态 440/0、store 38/0、novahold 通过；产物 `2292603d…`；**上机仍只在拍照写卡触发** | **现行（已上机；事件源未解决）** |
| [card-task-model-2026-12-11/README.md](card-task-model-2026-12-11/README.md) | **task-model 测试卡**：GX9LDR 232,492 B / `2292603d…`；task-test CFG（gates/LUT/PERSIST 全关）；A/B/C 触发测试 | **已写 F:；待上机** |
| [task-model-2026-12-11/](task-model-2026-12-11/) | task 模型源码副本、check 脚本、build-info（复现用） | **参考** |
| [analysis-nova-menu-cjk-2026-12-11.md](analysis-nova-menu-cjk-2026-12-11.md) | **中文菜单缺笔根因**：`NotoSansSC-VF.ttf` 的 `fvar` 默认 `wght=100`，不是编码/字形索引；343/343 字形复核、w300 回归测试与真机判据 | **现行（离线；w300 待上机看观感）** |
| [font-w300/README.md](font-w300/README.md) | **w300 语言包交付**：`NOVALANG.BIN` 61,540 B / `2a81ba20…`，载荷仍 `88bac8f7…`；对照图、补丁 0009/0010 | **现行（待上机看显示）** |
| [card-n12-lut-cjk-2026-12-11/README.md](card-n12-lut-cjk-2026-12-11/README.md) | **N12+LUT+w300 卡包**：只换语言包，载荷不变；可直接拷卡验证中文显示 | **待上机** |

## 全部分析

| 文档 | 内容 | 日期 | 状态 |
|---|---|---|---|
| [analysis-auto-loader-safety.md](analysis-auto-loader-safety.md) | 10,705 B auto loader 离线安全评估 | 2026-12-06 | 参考 |
| [analysis-auto-trigger.md](analysis-auto-trigger.md) | `0x83F79020` auto 触发方案 | 2026-12-06 | 参考 |
| [analysis-bank35.md](analysis-bank35.md) | `0x35` 读设置区 bank 为什么没实现 | 2026-12-05 | 历史 |
| [analysis-blob-safety.md](analysis-blob-safety.md) | `0x84758000` 运行期安全性 | 2026-12-06 | 参考 |
| [analysis-boot-recovery.md](analysis-boot-recovery.md) | 启动链、变砖风险、开机 hook 点 | 2026-12-06 | 参考 |
| [analysis-collab-crosscheck-2026-12-08.md](analysis-collab-crosscheck-2026-12-08.md) | 与另一路线交叉验证 | 2026-12-08 | 参考 |
| [analysis-cube-loader.md](analysis-cube-loader.md) | 早期读卡版 LUT 载荷 | 2026-12-05 | 历史 |
| [analysis-ecdsa-sigzero-2026-12-08.md](analysis-ecdsa-sigzero-2026-12-08.md) | ECDSA「签名全 0」复核；2026-12-09 更正验签失败链 | 2026-12-08 | **现行（已更正）** |
| [analysis-ff088010.md](analysis-ff088010.md) | `0xFF088010` bit2 外设 | 2026-12-06 | 历史 |
| [analysis-gate-crosscheck.md](analysis-gate-crosscheck.md) | 开机门控交叉验证 | 2026-12-06 | 参考 |
| [analysis-gate-trace-result.md](analysis-gate-trace-result.md) | 三键门 trace 真机结果 | 2026-12-06 | 参考 |
| [analysis-gate-trace.md](analysis-gate-trace.md) | 三键门五值 trace | 2026-12-06 | 参考 |
| [analysis-github-recon-2.md](analysis-github-recon-2.md) | GitHub GX9/Lumix 复查 | 2026-12-07 | 历史快照 |
| [analysis-github-recon.md](analysis-github-recon.md) | GitHub GX9/Lumix 首次侦察 | 2026-12-06 | 历史快照 |
| [analysis-ldrhook-p0.md](analysis-ldrhook-p0.md) | 新卡加载点离线包与审计 | 2026-12-08 | **现行参考** |
| [analysis-luminol-s5-lut.md](analysis-luminol-s5-lut.md) | Luminol S5 实时 LUT 与可借鉴点 | 2026-12-09 | 参考（§5.4 已被复查取代） |
| [analysis-muyky-gx9-film-test-2026-12-09.md](analysis-muyky-gx9-film-test-2026-12-09.md) | Muyky/gx9-film-test 纯 RAM 实现的 3D LUT 写法与本项目对照 | 2026-12-09 | 参考 |
| [analysis-lut-cbcr-swap-2026-12-09.md](analysis-lut-cbcr-swap-2026-12-09.md) | LUT 变蓝根因：`cube2novaluts.py` Cb/Cr 轴写反；修复与真机验证 | 2026-12-09 | **现行（真机验证）** |
| [analysis-novax9-2026-12-10.md](analysis-novax9-2026-12-10.md) | novax9 v0.1.0 调研：安装链、官方 1.5 固件 diff、loader、326 表 NLUT 兼容性；含一次未成功上机尝试 | 2026-12-10 | **现行（含未成功上机尝试）** |
| [analysis-navv10-integration-2026-12-09.md](analysis-navv10-integration-2026-12-09.md) | navv10 能力、三卡测试、f2b 合并与 navv11 移植 | 2026-12-09 | 参考 |
| [analysis-guard-0x16-2026-12-09.md](analysis-guard-0x16-2026-12-09.md) | `why=0x16` 守卫诊断：像素采样计数、缓存 clean+invalidate、重试、alpha 阈值 | 2026-12-09 | **现行（已修复）** |
| [analysis-menu-lut-success-2026-12-09.md](analysis-menu-lut-success-2026-12-09.md) | 菜单恢复 + LUT 页闭环：v4 真机日志、GR-HI 黑白 JPEG、剩余缺口 | 2026-12-09 | **现行** |
| [analysis-away-summon-2026-12-09.md](analysis-away-summon-2026-12-09.md) | 主动呼出调研：上游 NOVA 常驻键钩子、navv10 无呼出、AWAY 失败复盘 | 2026-12-09 | 参考（AWAY 试验已回退） |
| [analysis-smp-fix-2026-12-09.md](analysis-smp-fix-2026-12-09.md) | SMP 跨核 I-cache 修复：五条补丁路径 + IRQ 锁 + 广播；v6 载荷 | 2026-12-09 | **现行（v8 已验证行为不变）** |
| [analysis-project-status-2026-12-10.md](analysis-project-status-2026-12-10.md) | **项目状态汇总（2026-12-10）**：已跑通、v8 已知问题、下一步（凌晨稿；其后闸门/N12 进展见 §9 与 PROGRESS §10–§13） | 2026-12-10 | 参考 |
| [analysis-native-menu-upstream-2026-12-09.md](analysis-native-menu-upstream-2026-12-09.md) | 上游 natmenu：`nm_set`/`p_ui_call`/level-2 commit；GX9 `p_ui_call` 缺口 | 2026-12-09 | **现行** |
| [analysis-gx9-ui-task-p_ui_call-2026-12-09.md](analysis-gx9-ui-task-p_ui_call-2026-12-09.md) | GX9 UI 任务 `0x03F6D5B4` / `msg_recv(0xC1)` / 第三个 relay；**原型已构建（`out/card-ui-proto/`，未真机）** | 2026-12-09 | **现行（原型已构建）** |
| [analysis-lut-section.md](analysis-lut-section.md) | LUT section 字段布局 | 2026-12-06 | **现行参考** |
| [analysis-native-loader.md](analysis-native-loader.md) | 最小原生插件 loader | 2026-12-08 | **现行参考** |
| [analysis-ps-request.md](analysis-ps-request.md) | `settings+0xFBC` 位语义 | 2026-12-06 | 参考 |
| [analysis-rom-backup.md](analysis-rom-backup.md) | ROM BACKUP 工厂菜单复盘 | 2026-12-05 | 历史 |
| [analysis-route-review-2026-12-09.md](analysis-route-review-2026-12-09.md) | LUT 路线复查与飞行计划 | 2026-12-09 | **现行** |
| [analysis-route-split-and-offline-plan.md](analysis-route-split-and-offline-plan.md) | 两条路线对照与离线清单 | 2026-12-08 | 历史 |
| [analysis-second-trace.md](analysis-second-trace.md) | 第二 trace 点设计与离线验证 | 2026-12-06 | 参考 |
| [analysis-swap-probe-plan.md](analysis-swap-probe-plan.md) | 显示冻结范围探针设计 | 2026-12-08 | **现行参考** |
| [analysis-trace-crosscheck.md](analysis-trace-crosscheck.md) | RAM-only trace blob 交叉验证 | 2026-12-06 | 参考 |
| [analysis-ui-sites.md](analysis-ui-sites.md) | NOVA UI 站点再定位 | 2026-12-06 | 参考 |

## 新增分析时

1. 文件名：`analysis-<主题>-YYYY-MM-DD.md`；
2. 首行标题下写一句结论 + 日期 + 是否真机；
3. 在本表追加一行，标状态；
4. 如果推翻旧结论，在旧文档顶部加 `> ⚠️ 已过时：见 <新文档>`。
