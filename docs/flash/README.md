# flash · 刷机

> 刷机前先读路径与风险；真机成功/失败记录都在这里。

| 文档 | 内容 | 状态 |
|---|---|---|
| [RESTORE-DEV-ENV.md](RESTORE-DEV-ENV.md) | **从官方固件恢复到开发基线**：选包、写项目公钥、刷入、8 项只读核对、放卡载荷 | **现行（可复现）** |
| [GX9-刷机路径与更正.md](GX9-刷机路径与更正.md) | 两条更新路径（回放 / 三键）、版本机制、三键门 bit5/bit2、回滚 | **现行（刷机必读）** |
| [GX9-刷机成功记录-2026-12-08.md](GX9-刷机成功记录-2026-12-08.md) | 中文菜单真机成功里程碑；`policy=1` + 不重启的操作顺序仍有效 | 历史（顺序仍有效） |
| [GX9-造包链验证报告.md](GX9-造包链验证报告.md) | 造包 / 验签链验证记录 | 参考（以 `gx9_analyze verify` 为准） |

## 相关工具与产物

- 造包 / 验签：`tools/gx9_build.py`（`selftest` / `verify`）
- 刷机流程：[`../rescue/SERVICE-MODE-FLASH-PROCEDURE.md`](../rescue/SERVICE-MODE-FLASH-PROCEDURE.md)
- 包产物：`out/packages/`（不入库）
