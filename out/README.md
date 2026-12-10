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

| 文档 | 内容 | 状态 |
|---|---|---|
| [analysis-nova-menu-roadmap-2026-12-10.md](analysis-nova-menu-roadmap-2026-12-10.md) | **NOVA 菜单推进路线（三方核查）**：当前卡/源码分支、上游 key_after、navv10 设置线、下一步 P0–P2 | **现行（只读核查）** |
| [analysis-native-menu-upstream-2026-12-09.md](analysis-native-menu-upstream-2026-12-09.md) | **上游 natmenu 的 level-2 commit + UI 任务队列**：值写相机的正解与 GX9 缺口 | **现行** |
| [analysis-gx9-ui-task-p_ui_call-2026-12-09.md](analysis-gx9-ui-task-p_ui_call-2026-12-09.md) | **GX9 UI 任务收消息点 `0x03F6D5B4`**：`msg_recv(0xC1,sp,-1)` 与 `p_ui_call` 方案 | **现行** |
| [analysis-route-review-2026-12-09.md](analysis-route-review-2026-12-09.md) | **2026-12-09 路线复查**：LUT 两个 apply 调用点、`avio+0x138`、三次飞行计划 | **现行** |
| [analysis-lut-section.md](analysis-lut-section.md) | LUT section 字段布局逐项实测 | **现行参考** |
| [analysis-ldrhook-p0.md](analysis-ldrhook-p0.md) | 新卡加载点 `0x8407D030` 离线包与审计 | **现行参考** |
| [analysis-native-loader.md](analysis-native-loader.md) | 最小原生插件 loader（A 方向原型） | **现行参考** |
| [analysis-swap-probe-plan.md](analysis-swap-probe-plan.md) | 显示冻结范围探针设计与风险 | **现行参考** |
| [analysis-upstream-nova-nonlut-2026-12-10.md](analysis-upstream-nova-nonlut-2026-12-10.md) | **上游 NOVA 除 LUT 外的可移植功能调研**：视频规格/评级/容器后处理/设置通道；含证据等级与 P0–P3 | **现行（只读调研）** |
| [analysis-10bit-gx9-2026-12-10.md](analysis-10bit-gx9-2026-12-10.md) | **GX9 内录 10bit 现状**：`postboot5` 有 102 个 10bit 档位定义但运行时全 `enable=no`；推翻“硬件不存在” | **现行（只读；取代主报告 10bit 结论）** |
| [lut-static-report-2026-12-10.md](lut-static-report-2026-12-10.md) | **LUT 静态收口早报**：flags、727/729 轴序、零写探针、多表、调用点钩；实际解决了什么 | **现行（未上机）** |
| [lut3d-hook-report-2026-12-10.md](lut3d-hook-report-2026-12-10.md) | 子会话的 `LUT3D_HOOK` 调用点钩报告：95/95 hook、39/39 pack、接线与未证边界 | **现行（静态）** |
| [card-safety-gates-2026-12-10/README.md](card-safety-gates-2026-12-10/README.md) | **安全闸门卡**：FUSE/SAFE/IDGATE + GX9S 自校验的本地 v8 卡包 | **现行（未上机）** |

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
| [analysis-navv10-integration-2026-12-09.md](analysis-navv10-integration-2026-12-09.md) | navv10 能力、三卡测试、f2b 合并与 navv11 移植 | 2026-12-09 | 参考 |
| [analysis-guard-0x16-2026-12-09.md](analysis-guard-0x16-2026-12-09.md) | `why=0x16` 守卫诊断：像素采样计数、缓存 clean+invalidate、重试、alpha 阈值 | 2026-12-09 | **现行（已修复）** |
| [analysis-menu-lut-success-2026-12-09.md](analysis-menu-lut-success-2026-12-09.md) | 菜单恢复 + LUT 页闭环：v4 真机日志、GR-HI 黑白 JPEG、剩余缺口 | 2026-12-09 | **现行** |
| [analysis-away-summon-2026-12-09.md](analysis-away-summon-2026-12-09.md) | 主动呼出调研：上游 NOVA 常驻键钩子、navv10 无呼出、AWAY 失败复盘 | 2026-12-09 | 参考（AWAY 试验已回退） |
| [analysis-smp-fix-2026-12-09.md](analysis-smp-fix-2026-12-09.md) | SMP 跨核 I-cache 修复：五条补丁路径 + IRQ 锁 + 广播；v6 载荷 | 2026-12-09 | **现行（v8 已验证行为不变）** |
| [analysis-project-status-2026-12-10.md](analysis-project-status-2026-12-10.md) | **项目状态汇总（2026-12-10）**：已跑通、v8 已知问题、下一步 | 2026-12-10 | **现行** |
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
