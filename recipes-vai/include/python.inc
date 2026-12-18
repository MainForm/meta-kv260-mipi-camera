require recipes-vai/include/runtime.inc
inherit python3targetconfig
DEPENDS += "python3-pybind11 protobuf-native protobuf unilog"
EXTRA_OECMAKE += "-DBUILD_PYTHON=ON -DPYTHON_INSTALL_DIR=${PYTHON_DIR}"
FILES:${PN} += "${PYTHON_SITEPACKAGES_DIR}"
RDEPENDS:${PN} += "python3-core python3-numpy"

# GCC 13 no longer supplies the fixed-width types through indirect includes.
CXXFLAGS:append = " -include cstdint"
