SUMMARY = "Vitis AI graph representation and Python bindings"
require recipes-vai/include/python.inc
DEPENDS += "boost"
EXTRA_OECMAKE += "-DIS_DISTRIBUTION=ON"
CXXFLAGS:append = " -Wno-error=maybe-uninitialized"
