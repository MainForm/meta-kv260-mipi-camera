SUMMARY = "Xilinx DPUCZDX8G Vivado driver for KV260"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://xlnx_dpu.c;beginline=1;endline=11;md5=1301fa16310fa6fd7673c53b73da863b"
COMPATIBLE_MACHINE = "^zynqmp-kv260-sdt-full$"

# drivers/misc/xlnx_dpu.{c,h} from Xilinx/linux-xlnx 2853fcaf4d503fdb04f6d120638d1c01187f1861
# (last revision before removal in c8e20af31a6d).
SRC_URI = "file://Makefile file://xlnx_dpu.c file://xlnx_dpu.h"
S = "${WORKDIR}"

inherit module
KERNEL_MODULE_AUTOLOAD += "xlnx_dpu"
