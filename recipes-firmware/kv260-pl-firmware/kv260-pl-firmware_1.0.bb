SUMMARY = "KV260 PL bitstream and device tree overlay"
DESCRIPTION = "Package the SDT bitstream and generated PL overlay for runtime loading."
LICENSE = "CLOSED"

inherit dfx_user_dts

COMPATIBLE_MACHINE = "^zynqmp-kv260-sdt-full$"

# Read the original bitstream and gen-machine.sh output without duplicating them.
FILESEXTRAPATHS:prepend := "${THISDIR}/../../hw/sdt:${THISDIR}/../../conf/dts/${KV260_MACHINE_NAME}/pl-overlay-full:"

def kv260_find_bitstream(d):
    import glob
    import os
    
    sdt_dir = os.path.join(d.getVar('KV260_LAYER_DIR'), 'hw', 'sdt')
    # Reparse when files are added, removed or renamed in the SDT directory.
    bb.parse.mark_dependency(d, sdt_dir)
    bitstreams = sorted(os.path.basename(path)
                        for path in glob.glob(os.path.join(sdt_dir, '*.bit'))
                        if os.path.isfile(path))
    if len(bitstreams) != 1:
        raise bb.parse.SkipRecipe(
            'Expected exactly one .bit file in %s; found: %s. '
            'Keep one .bit file or set KV260_BITSTREAM to its filename in local.conf.'
            % (sdt_dir, ', '.join(bitstreams) or '(none)'))
    return bitstreams[0]

# Override with a filename from hw/sdt when multiple bitstreams are present.
KV260_BITSTREAM ?= "${@kv260_find_bitstream(d)}"

SRC_URI = " \
    file://${KV260_BITSTREAM} \
    file://pl.dtso \
"

DT_FILES = "pl.dtso"

# S is WORKDIR in dfx_user_dts, so unpack does not clear old source files.
# Remove previous bitstreams before unpacking the one selected by SRC_URI.
python do_unpack:prepend() {
    import glob
    import os

    for path in glob.glob(os.path.join(d.getVar('S'), '*.bit')):
        if os.path.isfile(path) or os.path.islink(path):
            os.unlink(path)
}

# Additional DTSI files to include after the generated PL nodes.
KV260_PL_EXTRA_DTSI = "imx219-user.dtsi"

# Fetch the files listed above.
SRC_URI:append = "${@''.join(' file://' + name for name in (d.getVar('KV260_PL_EXTRA_DTSI') or '').split())}"

# Include them in the build copy of pl.dtso.
python do_configure:append() {
    files = (d.getVar('KV260_PL_EXTRA_DTSI') or '').split()
    if not files:
        return

    path = os.path.join(d.getVar('S'), 'pl.dtso')
    with open(path, 'r') as f:
        content = f.read()

    with open(path, 'a') as f:
        for name in dict.fromkeys(files):
            include = '#include "%s"' % name
            if include not in content:
                f.write('\n' + include + '\n')
}