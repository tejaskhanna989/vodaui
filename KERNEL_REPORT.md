# Kernel Report

## Base
- Sony GPL reference: Linux 2.6.22.19-alp (DSC-W290/T90 group). Evidence: `evidence/sony_gpl_dsc_w290_kernel_config`.
- SoC: CXD4115 (`CONFIG_ARCH_CXD4115=y`), ARM11 MPCore (`CONFIG_CPU_ARM11MP=y`, `CONFIG_ARM_V6K=y`).

## VodaUI status
- Config fragment tracked: `kernel/config/dsc-t90.config.fragment`.
- Full bootable VodaUI kernel build: **blocked/not claimed** (needs verified toolchain, target DTS/board support, drivers, boot path).
- No kernel flashed to device.
