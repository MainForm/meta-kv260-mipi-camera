# Keep the PCAM sensor driver configuration separate from the PL firmware.
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI:append:zynqmp-kv260-sdt-full = " \
    file://arducam_imx219.cfg \
"
