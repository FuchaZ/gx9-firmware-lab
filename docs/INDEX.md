# 文档索引与维护规则（2026-12-10）

> 本文件是**全仓库 Markdown 的地图**。根目录只放现行/核心文档；
> 会话产物在 `archive/sessions/`，协作信件在 `archive/collab/`（本地保留、不入库），
> 分析产物在 `out/`（见 [out/README.md](../out/README.md)）。

---

## 0. 第一次读什么

| 顺序 | 文档 | 为什么 |
|---|---|---|
| 1 | [README.md](../README.md) | 项目是什么、当前能做什么、快速开始 |
| 2 | [PROGRESS.md](../PROGRESS.md) | 只记事实的当前进度与待办 |
| 3 | [GX9-交接文档-当前状态.md](../GX9-交接文档-当前状态.md) | 接手工作要看的历史 + 现状 |
| 4 | [GX9-地址表-v0.md](../GX9-地址表-v0.md) | 所有地址的字节级证据 |
| 5 | [out/analysis-route-review-2026-12-09.md](../out/analysis-route-review-2026-12-09.md) | 2026-12-09 的路线复查：LUT 下一步怎么走 |

> 刷机前必读：[GX9-刷机路径与更正.md](../GX9-刷机路径与更正.md)；
> 事故与救回：[GX9-变砖诊断与挽回评估.md](../GX9-变砖诊断与挽回评估.md)。

---

## 1. 状态图例

| 标记 | 含义 | 维护规则 |
|---|---|---|
| **现行** | 当前结论/操作以它为准 | 有新事实就更新；更新后同步 README/PROGRESS |
| **参考** | 仍然有用，但不是第一入口 | 只补“已过时”指针，不重写原文 |
| **历史** | 过程记录/已被取代 | 顶部加状态横幅；原文不删，避免丢证据 |
| **本地** | `.gitignore` 排除，不入公开仓库 | 不放隐私/密钥；公开前另存脱敏版 |

---

## 2. 根目录文档

| 文档 | 角色 | 状态 | 备注 |
|---|---|---|---|
| [README.md](../README.md) | 项目入口：现状、快速开始、文档地图 | **现行** | 每次状态变化先改这里 |
| [PROGRESS.md](../PROGRESS.md) | 事实版进度与待办（推断不写入） | **现行** | 新事实进 §1，新待办进 §3/§4 |
| [GX9-总纲.md](../GX9-总纲.md) | 全局判断、目标、路线 | **现行**（含历史更正） | §4.3 LUT 段已加 2026-12-09 复查指针 |
| [GX9-地址表-v0.md](../GX9-地址表-v0.md) | 地址 + 原始字节 + 可信度 | **现行参考** | 每条都可复验；改动需附字节 |
| [GX9-交接文档-当前状态.md](../GX9-交接文档-当前状态.md) | 交接：现状、卡包、风险 | **现行** | 顶部有 2026-12-10 当前状态块（N12 已通过、组合卡待上机） |
| [GX9-刷机路径与更正.md](../GX9-刷机路径与更正.md) | 刷机入口、版本、回滚、恢复 | **现行** | 刷机前必读 |
| [GX9-造包链验证报告.md](../GX9-造包链验证报告.md) | 造包/验签链验证记录 | **参考** | 工具仍在用；以 `gx9_analyze verify` 为准 |
| [GX9-变砖诊断与挽回评估.md](../GX9-变砖诊断与挽回评估.md) | v6 事故全过程与救回 | **历史（必读）** | 事故态识别与救回步骤仍有效 |
| [GX9-刷机成功记录-2026-12-08.md](../GX9-刷机成功记录-2026-12-08.md) | 中文菜单真机成功里程碑 | **历史** | `policy=1` 操作顺序仍有效 |
| [GX9-SD卡hook方案-交付说明.md](../GX9-SD卡hook方案-交付说明.md) | 早期 SD hook 方案与 250 B 改造 | **历史** | 现行卡载荷路线见 README §2（当前状态）/ §6（卡用法） |
| [patches/gx9-nova-menu/README.md](../patches/gx9-nova-menu/README.md) | 上游菜单补丁集（8 个补丁） | **现行** | 构建/应用顺序以它为准 |

---

## 3. 分析产物 `out/`

- **总索引**：[out/README.md](../out/README.md)（每份分析的角色、日期、状态）
- **最新、优先读**：
  - [out/analysis-novax9-2026-12-10.md](../out/analysis-novax9-2026-12-10.md) —— **novax9 v0.1.0 外部项目调研 + 一次未成功的上机尝试**：EEPROM policy + 1.6 固件安装链、`program` 7 处/353 B diff、loader `0x847E0000`、326 表 NLUT（group 0–10，需转包）、§14 实机 25% 中断记录
  - [out/analysis-nova-menu-roadmap-2026-12-10.md](../out/analysis-nova-menu-roadmap-2026-12-10.md) —— **NOVA 菜单推进路线（三方核查）**：当前卡与两条源码线、上游 key_after/p_ui_call、navv10 Camera 页、P0–P2 下一步（P0-1 N12 已上机，见 §10）
  - [out/analysis-upstream-nova-nonlut-2026-12-10.md](../out/analysis-upstream-nova-nonlut-2026-12-10.md) —— **上游 NOVA 除 LUT 外的可移植功能调研**（视频规格/评级/容器后处理/设置通道；证据分级 + P0–P3）
  - [out/analysis-10bit-gx9-2026-12-10.md](../out/analysis-10bit-gx9-2026-12-10.md) —— **GX9 内录 10bit 现状**（102 个档位定义存在、运行时 `enable=no`；取代主报告的 10bit 结论）
  - [out/lut-static-report-2026-12-10.md](../out/lut-static-report-2026-12-10.md) —— **LUT 静态收口早报**（flags / 727/729 轴序 / 零写探针 / 多表 / 调用点钩）
  - [out/lut3d-hook-report-2026-12-10.md](../out/lut3d-hook-report-2026-12-10.md) —— **LUT3D_HOOK 子会话报告**（95/95 hook、39/39 pack、接线与未证边界）
  - [out/card-safety-gates-2026-12-10/README.md](../out/card-safety-gates-2026-12-10/README.md) —— **安全闸门卡**（FUSE/SAFE/IDGATE + GX9S；首版被 `0x33` 拒，补 `0x0152/0x0153` 后 **2026-12-10 已上机通过**，LUTFLAGS=0x07 首次真机）
  - [out/analysis-lut-cbcr-swap-2026-12-09.md](../out/analysis-lut-cbcr-swap-2026-12-09.md) —— LUT 变蓝根因（Cb/Cr 轴写反）与修复
  - [out/analysis-project-status-2026-12-10.md](../out/analysis-project-status-2026-12-10.md) —— **项目状态汇总（2026-12-10 凌晨稿）**：菜单/LUT/SMP/AWAY 现状与下一步（其后闸门/N12 进展见 PROGRESS §10–§13）
  - [out/analysis-menu-lut-success-2026-12-09.md](../out/analysis-menu-lut-success-2026-12-09.md) —— 菜单恢复 + LUT 页闭环（alpha 50%、GR-HI 黑白）
  - [out/analysis-navv10-integration-2026-12-09.md](../out/analysis-navv10-integration-2026-12-09.md) —— navv10 三卡测试、合并与 navv11 移植
  - [out/analysis-route-review-2026-12-09.md](../out/analysis-route-review-2026-12-09.md) —— LUT 路线复查
  - [out/analysis-native-menu-upstream-2026-12-09.md](../out/analysis-native-menu-upstream-2026-12-09.md) —— 上游 natmenu / 值写相机正解
  - [out/analysis-gx9-ui-task-p_ui_call-2026-12-09.md](../out/analysis-gx9-ui-task-p_ui_call-2026-12-09.md) —— GX9 UI 任务 `0x03F6D5B4` / `p_ui_call` 方案
  - [out/analysis-lut-section.md](../out/analysis-lut-section.md) —— LUT section 字段布局
  - [out/analysis-ldrhook-p0.md](../out/analysis-ldrhook-p0.md) —— 新卡加载点离线包
  - [out/analysis-native-loader.md](../out/analysis-native-loader.md) —— 最小原生 loader
  - [out/analysis-swap-probe-plan.md](../out/analysis-swap-probe-plan.md) —— 显示冻结探针
- **协作交叉验证**：
  - [out/analysis-collab-crosscheck-2026-12-08.md](../out/analysis-collab-crosscheck-2026-12-08.md)
  - [out/analysis-ecdsa-sigzero-2026-12-08.md](../out/analysis-ecdsa-sigzero-2026-12-08.md)

---

## 4. 归档 `archive/`

- **总说明**：[archive/README.md](../archive/README.md)
- **会话产物**：[archive/sessions/README.md](../archive/sessions/README.md)（11 份派发/交付/夜间总结）
- **协作信件**：[archive/collab/README.md](../archive/collab/README.md)（本地保留、不入库）
- **早期研究**：`archive/GX9-交接文档.md`、`NOVA移植研究.md`、`GX9真实启动链.md`、
  `GX9官方固件包-研究报告.md`、`loader3-实测报告.md`、`深挖-固件全貌.md` 等。
- **送修说明**：[archive/GX9-送修说明.md](../archive/GX9-送修说明.md)（已自救，历史）。

---

## 5. 已知过时/容易误读的内容

> 这些不是“删掉”，而是“别拿旧结论当现行”。遇到时按“替代文档”走。

| 位置 | 过时/易误读内容 | 替代 |
|---|---|---|
| `README.md` 旧 LUT 失败表 | 三次 builder/入口 hook 的失败记录 | 已移出 README；原文保留在 `out/analysis-route-review-2026-12-09.md` |
| `GX9-总纲.md` §4.3 | “当前卡在 8 槽表哪个槽激活” | 真正的门是 `avio+0x138`；apply 两个调用点见复查报告 |
| `GX9-总纲.md` §5.2 旧调用链 | `0x841BAFC0 → builder` 作为 LUT hook | 只作历史；不要再用 builder hook |
| `GX9-地址表-v0.md` §2.2 的旧口误 | 曾把 stride 说成 `0x20CC` | 已在该节勘误：`0x843×4 = 0x210C` |
| `GX9-地址表-v0.md` §6.8.4c 的 UI 任务候选 | `0x8419EDEC`/`0x842EC08C` 是旧候选（C/B） | 现行为 `0x03F6D5B4` 的 `bl msg_recv(0xC1,sp,-1)`；见 `out/analysis-gx9-ui-task-p_ui_call-2026-12-09.md` |
| `out/analysis-luminol-s5-lut.md` §5.4 | “下一步读 avio+0x13c/+0x140” | 补读 `avio+0x138`；apply 在 `0x8403F31E` 与 `0x8403F7B6` |
| `out/analysis-route-split-and-offline-plan.md` | 2026-12-08 的“对方/我们”分工 | 2026-12-09 复查已重排 LUT 优先级 |
| `out/analysis-github-recon*.md` | 2026-12-06/07 的上游快照 | 上游状态以实时 GitHub 为准 |
| `out/analysis-cube-loader.md` | 早期读卡版 LUT 载荷 | 现行卡载荷见 README §2 / §6 |
| `nav_camset.h` 的“只能写设置块”说明 | 缺 `p_ui_call` 时的退路，不是正解 | 上游 natmenu 路线见 `out/analysis-native-menu-upstream-2026-12-09.md` |
| `out-dispatch-*.md`（已移入 archive/sessions） | 会话“下一步” | 以 `PROGRESS.md` §3/§4 为准 |

---

## 6. 维护规则（新增/修改文档时照做）

1. **先改事实源，再改入口**：新结论先写 `PROGRESS.md` 或 `out/analysis-*.md`，再同步 `README.md`。
2. **状态横幅**：历史文档顶部统一写
   `> **文档状态：历史（YYYY-MM-DD）**。现行结论见 [README.md](../README.md) / [PROGRESS.md](../PROGRESS.md)。`
3. **不删原文**：被推翻的结论保留，加 `> ⚠️ 已过时：见 <替代文档>`。
4. **移动用 `git mv`**：保留 git 历史；移动后跑链接检查（见下）。
5. **命名**：
   - 现行/核心：`GX9-<主题>.md`
   - 分析：`out/analysis-<主题>-YYYY-MM-DD.md`
   - 会话：`archive/sessions/out-<主题>.md`
   - 协作：`archive/collab/回信-N.md`（本地，不入库）
6. **地址约定**：文档里写运行时地址（`0x84xxxxxx` / `0x86xxxxxx`）；
   镜像内链接地址是运行时减 `0x80000000`（`0x04xxxxxx` / `0x06xxxxxx`）。
   每条新地址尽量附原始字节或复验命令。
7. **不写入推断为事实**：推断标注“推断/未验证”，真机日志单独引用。
8. **链接检查**（本地跑，不依赖网络）：

```bash
python - <<'PY'
import re, os, subprocess
files = subprocess.check_output(['git','ls-files','-z','*.md']).decode().split('\0')
bad = []
for f in filter(None, files):
    txt = open(f, encoding='utf-8', errors='replace').read()
    for l in re.findall(r'\[[^\]]*\]\(([^)]+)\)', txt):
        if l.startswith(('http://','https://','#','mailto:')): continue
        p = l.split('#')[0]
        if p and not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(f), p))):
            bad.append((f, l))
print('\n'.join(f'{f}: {l}' for f, l in bad) or 'all local links OK')
PY
```

---

## 7. 当前维护待办

- [x] `GX9-地址表-v0.md` 的 AVIO 段补“两个 apply 调用点 + `avio+0x138`”的交叉引用（2026-12-09 已加顶部补注与表格行）。
- [x] `README.md` §2 的 LUT/菜单状态块更新（2026-12-09/10 已更新到 F2B2/F2B3b/菜单+LUT/SMP）。
- [x] `out/README.md` 的状态表随每次新分析追加一行（fb3b432 已追加 natmenu / UI 任务两行）。
- [x] 归档文档加状态横幅 / 归档说明（`archive/README.md`、`archive/sessions/README.md`、`archive/collab/README.md`）。
