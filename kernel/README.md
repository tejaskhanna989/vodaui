# Kernel

This directory contains VodaUI kernel configuration fragments, patch placeholders, and scripts.

## Evidence base
- Sony GPL kernel reference: Linux `2.6.22.19-alp` (DSC-W290/T90 group).
- SoC: CXD4115 (`CONFIG_ARCH_CXD4115=y`, ARM11 MPCore ARMv6K).

## Contents
- `config/dsc-t90.config.fragment` — tracked config fragment for validation.
- `patches/` — VodaUI patches (to be added when target boot path is validated).
- `scripts/` — config/build helper scripts.

No kernel is flashed to device. No bootable image is claimed from this repository state.
