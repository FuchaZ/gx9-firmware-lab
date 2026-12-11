# rescue · 救砖与救回

> 相机黑屏、插卡崩、无法开机时的第一入口。先看事故现象，再按方案执行。

| 文档 | 内容 | 状态 |
|---|---|---|
| [INCIDENT-2026-12-11-hookmsg-boot-loop.md](INCIDENT-2026-12-11-hookmsg-boot-loop.md) | hookmsg 事故：插卡必崩；**§10 救回成功**（三键 ↑ + 卡在 program 启动前挂载 + 回放更新；25% 是重启提示） | **已解决** |
| [RESCUE-PLAN-2026-12-11.md](RESCUE-PLAN-2026-12-11.md) | 七套方案矩阵（A–G）：三键、全零签名高版本包、uncached 幂等门、service mode 诊断、送修 | 现行参考（方案 A 已执行成功） |
| [SERVICE-MODE-FLASH-PROCEDURE.md](SERVICE-MODE-FLASH-PROCEDURE.md) | 唯一真机验证过的 service mode 刷机流程（写项目公钥 → 不关机拔线 → 回放按「是」） | **现行（刷机必读）** |
| [GX9-变砖诊断与挽回评估.md](GX9-变砖诊断与挽回评估.md) | v6 黑屏事故全过程；`PLAYBACK + Q.MENU` 救回的唯一有效路径 | 历史（必读） |
| [../../archive/GX9-送修说明.md](../../archive/GX9-送修说明.md) | 送修材料（“公钥已被替换”一条已过时，现状见 INCIDENT §10） | 归档 |

## 救回后的核对

不要只看“能开机/插卡不崩”——按
[INCIDENT §10.2](INCIDENT-2026-12-11-hookmsg-boot-loop.md) 在 service mode 只读核对
`0x8407CF9A` / `0x8407D030` / `0x8407D06A` / `0x84758000` / `0x84759000` /
`0x847E0000` / `0x03E9F000` / `0x83F60000` / 公钥块，全部与官方一致才算修好。
