SUMMARY = "Vitis AI logging library and CMake helpers"
require recipes-vai/include/runtime.inc
DEPENDS += "glog boost"
SRC_URI += "file://0001-fix-python-path-for-petalinux.patch"
