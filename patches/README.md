# patches · 交付给兄弟项目的改动

> 状态：**现行**。本仓库是**本体**；载荷源码在兄弟项目
> （`angelevil-code/gx9-nova-menu`，我们**无写权限**），所以我们的改动以补丁形式交付。

| 目录 | 内容 |
|---|---|
| [`gx9-nova-menu/`](gx9-nova-menu/README.md) | 补丁集 `0001..0016`：基线 `18e93af` → 当前 `882e638`；索引、应用顺序、验证方式都在该目录的 README |

规则（详见 [`gx9-nova-menu/README.md`](gx9-nova-menu/README.md)）：

- 补丁是**普通 diff**（`git apply`），不保存完整源码树；
- 每个补丁都标注基线提交与应用后的产物哈希/门禁数；
- 与兄弟 `main`（navv33→41）**只做特性级互移**，不逐行合并。
