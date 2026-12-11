# Repository Guidelines

## 首要铁律：绝对禁止破坏 KMI

- **不得破坏目标 ROM（LineageOS 24 `pdx234_defconfig`，`5.15.211-gdb39b3851f98`）的 KMI / `MODVERSIONS` 符号 ABI**。
- 禁止修改、删除或重定义现有内核公开头文件（如 `include/linux/sched.h`、`fs.h`、`mount.h`、`cred.h`、`mm_types.h`、`lz4.h` 等）中的结构体布局或 `EXPORT_SYMBOL*` 函数签名，以免改变 `Module.symvers` 中已有符号的 CRC 或导致原有导出符号缺失。
- 任何新增算法或功能（如 `lz4kd`、`lz4_110`、新 crypto 实现等）必须独立隔离实现并仅追加新符号，禁止直接覆盖破坏内核既有公共接口（例如必须保留 `lib/lz4/` 与 `include/linux/lz4.h` 原样）。
- 启用新 `CONFIG_*` 选项或合入补丁后，必须运行 `scripts/check-kmi.py` 核对 `Module.symvers`：相对于基线（`configs/kmi-baseline-pdx234.symvers.gz`），既有非新增符号的 CRC 必须 100% 一致，且不得移除任何原有导出符号。
- 注意区分基线：LineageOS 24 `pdx234_defconfig` 原生禁用了 `CONFIG_DEBUG_FS`、`CONFIG_PAGE_OWNER` 等选项，其自身基线 CRC 与上游 ACK `abi_gki_aarch64.xml` 不同；因此 KMI 一致性应以同版 `pdx234_defconfig` 基线为准，编外挂 `.ko` 也必须基于本仓库 `work/kernel/out` 而非标准 ACK `ddk-min`。

## 补丁与配置工作流

- 禁止直接修改 `work/kernel/` 中的源码来沉淀改动；内核补丁须通过 `scripts/update-patches.py` 在 `work/patch-edit/` 隔离工作区编辑并导出至 `patches/`。
- `pdx234_defconfig` 的 SHA256 在 `configs/sources.env` 中锁定，配置增减统一在 `scripts/prepare-kernel.sh` 中通过 `scripts/config` 维护，并在 `scripts/build-kernel.sh` 中校验关键项。
- 涉及 `patches/selinux-app-zygote-oracle-hide.patch` 时，须保持 `kernel/selinux/app_zygote_filter.c` 与补丁同步。
