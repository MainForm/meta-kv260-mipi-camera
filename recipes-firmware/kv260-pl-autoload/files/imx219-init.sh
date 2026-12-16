#!/bin/sh
# KV260 J9, arducam_imx219_test. Run after PL load, with streaming stopped.
set -eu
case ${1:-640} in
    640) w=640 h=480 ;;
    1080|1080p30) w=1920 h=1080 vblank=628 exposure=1704 gain=200 ;;
    1080p15) w=1920 h=1080 vblank=2336 exposure=3408 gain=180 ;;
    *) echo "Usage: $0 [640|1080|1080p30|1080p15] [frame.nv12]" >&2; exit 2 ;;
esac
fail() { echo "$*" >&2; exit 1; }

# Match both ends of this pipeline even if the device numbers change.
found=no
for media in /dev/media*; do
    graph=$(media-ctl -d "$media" -p 2>/dev/null) || continue
    case "$graph" in *vcap_v_proc_ss_scaler*) ;; *) continue ;; esac
    case "$graph" in *imx219*) found=yes; break ;; esac
done
[ "$found" = yes ] || fail "No IMX219 and vcap_v_proc_ss_scaler on the same media device. Check PL loading and media-ctl -p."
entity() {
    name=$(printf '%s\n' "$graph" | awk -v prefix="$1" '
        /entity [0-9]+: / {
            sub(/^.*entity [0-9]+: /,""); sub(/ \([0-9]+ pad.*/,"")
            if (index($0,prefix)==1) print
        }')
    case "$name" in ''|*'
'*) fail "Missing or ambiguous $1 on $media. Check PL and media-ctl -p." ;; esac
    printf '%s\n' "$name"
}
capture=$(entity vcap_v_proc_ss_scaler)
sensor=$(entity 'imx219 ')
csi=$(entity 80002000.)
demo=$(entity a0010000.)
# The converter has no MMIO address. Its platform name can include an
# ancestor prefix and be truncated. Follow the actual media links.
subset=$(printf '%s\n' "$graph" | awk -v rx="$csi" -v dem="$demo" '
    /entity [0-9]+: / {
        sub(/^.*entity [0-9]+: /,""); sub(/ \([0-9]+ pad.*/,"")
        current=$0
        next
    }
    /-> "/ && /ENABLED/ {
        split($0, fields, "\"")
        if (current == rx) downstream[fields[2]]=1
        if (fields[2] == dem) upstream[current]=1
    }
    END { for (n in downstream) if (n in upstream) print n }
')
case "$subset" in ''|*'
'*)
    printf '%s\n' "$graph" >&2
    fail "Expected one enabled converter between $csi and $demo on $media." ;;
esac
echo "Converter: $subset"
gamma=$(entity a0030000.)
csc=$(entity a0040000.)
scaler=$(entity a0080000.)
video=$(media-ctl -d "$media" -e "$capture")
subdev=$(media-ctl -d "$media" -e "$sensor")
echo "$media: $sensor ($subdev) -> $video, ${w}x$h NV12"

pad() {
    spec="\"$1\":$2 [fmt:$3/${w}x$h field:none]"
    media-ctl -d "$media" --set-v4l2 "$spec" || fail "Failed setting $spec"
}
pair() { pad "$1" 0 "$2"; pad "$1" 1 "$3"; }
raw=SRGGB10_1X10
rgb=RBG888_1X24
pad "$sensor" 0 "$raw"
pair "$csi" "$raw" "$raw"
pair "$subset" "$raw" SRGGB8_1X8
pair "$demo" SRGGB8_1X8 "$rgb"
pair "$gamma" "$rgb" "$rgb"
# CSC converts RGB to YUV444. Scaler subsamples to YUV420.
pair "$csc" "$rgb" VUY8_1X24
pair "$scaler" VUY8_1X24 VYYUYY8_1X24
v4l2-ctl -d "$video" --set-fmt-video="width=$w,height=$h,pixelformat=NV12"
if [ "$w" = 1920 ]; then
    # Set frame length first so the sensor updates its exposure limit.
    lut=$(media-ctl -d "$media" -e "$gamma")
    matrix=$(media-ctl -d "$media" -e "$csc")
    v4l2-ctl -d "$subdev" -c "vertical_blanking=$vblank"
    v4l2-ctl -d "$subdev" -c "exposure=$exposure,analogue_gain=$gain,digital_gain=256"
    v4l2-ctl -d "$lut" -c red_gamma_correction_1_0_1_10=5,green_gamma_correction_1_0_1_1=6,blue_gamma_correction_1_0_1_10=5
    v4l2-ctl -d "$matrix" -c csc_brightness=80,csc_contrast=47,csc_red_gain=49,csc_green_gain=54,csc_blue_gain=49
fi
fmt=$(v4l2-ctl -d "$video" --get-fmt-video)
echo "$fmt"
case "$fmt" in *"$w/$h"*NV12*) ;; *) fail "Unexpected capture format" ;; esac
out=${2:-/dev/null}
if [ "$out" != /dev/null ] && [ -e "$out" ]; then fail "$out already exists"; fi
timeout 12 v4l2-ctl -d "$video" --stream-poll --stream-mmap=4 \
    --stream-skip=5 --stream-count=1 --stream-to="$out" --verbose
if [ "$out" != /dev/null ]; then
    [ -s "$out" ] || fail "Empty capture"
    wc -c "$out"
fi
