SUMMARY = "Vitis AI 3.5 Vivado runtime and Python DPU runner"
require recipes-vai/include/python.inc

# Vivado loads the PL via fpgautil. Use the DNNDK controller and /dev/dpu.
DEPENDS += "json-c xir target-factory"
SRC_URI += "file://kv260-dpu-check"
EXTRA_OECMAKE += "-DIS_EDGE=ON -DENABLE_DPU_RUNNER=ON \
    -DENABLE_CPU_RUNNER=OFF -DENABLE_SIM_RUNNER=OFF \
    -DCMAKE_DISABLE_FIND_PACKAGE_XRT=ON -DCMAKE_EXPORT_COMPILE_COMMANDS=ON"
CXXFLAGS:append = " -Wno-error=maybe-uninitialized -Wno-error=array-bounds"

# VART loads runner plugins by unversioned name.
FILES_SOLIBSDEV = ""
FILES:${PN} += "${libdir}/*.so"
INSANE_SKIP:${PN} += "dev-so"
RDEPENDS:${PN} += "xir target-factory python3-fcntl"

# VART also has a fallback XRT finder. Detect accidental XRT linkage early.
do_configure:append() {
    if grep -q 'dpu_control_xrt.cpp' ${B}/compile_commands.json || \
       ! grep -q 'dpu_controller_dnndk.cpp' ${B}/compile_commands.json; then
        bbfatal "Expected the standalone Vivado /dev/dpu backend"
    fi
}

do_install:append() {
    # Upstream installs the XRT firmware path for all edge platforms.
    rm -f ${D}${sysconfdir}/vart.conf
    install -Dm0755 ${WORKDIR}/kv260-dpu-check ${D}${bindir}/kv260-dpu-check
}
