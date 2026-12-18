SUMMARY = "Single-image YOLOv4-tiny 480x480 inference on the KV260 B3136 DPU"
# MIT covers the Python script only. Bundle external model and photo separately
# from the source license; see README.md for their origins.
LICENSE = "MIT & CLOSED"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

COMPATIBLE_MACHINE = "^zynqmp-kv260-sdt-full$"
SRC_URI = "file://vai-yolo-example.py file://tiny4.xmodel file://dog_cat.jpg"
S = "${WORKDIR}"

RDEPENDS:${PN} = "python3-core python3-numpy python3-opencv xir vart xlnx-dpu"

FILES:${PN} += "${datadir}/${BPN}"

do_install() {
    install -Dm0755 ${S}/vai-yolo-example.py ${D}${bindir}/vai-yolo-example
    install -d ${D}${datadir}/${BPN}
    install -m0644 ${S}/tiny4.xmodel ${S}/dog_cat.jpg ${D}${datadir}/${BPN}/
    sed -i "s|@DATADIR@|${datadir}/${BPN}|g" ${D}${bindir}/vai-yolo-example
}
