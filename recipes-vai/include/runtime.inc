LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

# Same source revision as meta-vitis 3.5 before b9a8287.
VAI_REV = "b7953a2a9f60e23efdfced5c186328dd1449665c"
SRC_URI = "https://codeload.github.com/Xilinx/Vitis-AI/tar.gz/${VAI_REV};downloadfilename=Vitis-AI-${VAI_REV}.tar.gz"
SRC_URI[sha256sum] = "e35ca28085a38db06724de4c292c4887827d65611d6933c1e09157784347eb44"
S = "${WORKDIR}/Vitis-AI-${VAI_REV}/src/vai_runtime/${@d.getVar('BPN').replace('-', '_')}"

inherit cmake
EXTRA_OECMAKE += "-DBUILD_SHARED_LIBS=ON -DBUILD_TEST=OFF"
AUTO_LIBNAME_PKGS = ""

# Archive builds have no .git directory. Embed the pinned revision.
do_configure:prepend() {
    for f in ${S}/src/CMakeLists.txt ${S}/src/xir/CMakeLists.txt ${S}/cmake/VitisVersion.cmake; do
        if [ -f "$f" ]; then
            sed -i 's/COMMAND git rev-parse --abbrev-ref HEAD/COMMAND cmake -E echo v3.5/;s/COMMAND git rev-parse HEAD/COMMAND cmake -E echo ${VAI_REV}/' "$f"
        fi
    done
}

# CMake's FindProtobuf omits the Abseil dependencies of protobuf 4.
do_configure:prepend() {
    if grep -q '^find_package(Protobuf REQUIRED)' ${S}/CMakeLists.txt; then
        sed -i '/^find_package(Protobuf REQUIRED)/a find_package(absl CONFIG REQUIRED)\nset_property(TARGET protobuf::libprotobuf APPEND PROPERTY INTERFACE_LINK_LIBRARIES absl::log absl::check absl::strings)' ${S}/CMakeLists.txt
    fi
}
