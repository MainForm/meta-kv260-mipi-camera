# meta-kv260 | KV260 IMX219 촬영과 VCU H.264 스트리밍

AMD EDF용 Yocto 레이어입니다. KV260의 **J9** 커넥터에 연결한 Arducam IMX219에서 영상을 NV12로 저장하거나 VCU로 H.264 인코딩해 RTP/UDP로 전송합니다. Vivado 기본 IP와 Linux의 기존 V4L2 드라이버를 사용하며, 별도의 HLS IP나 카메라 커널 소스 패치가 필요하지 않습니다.

## 1. 레이어 구조와 레시피

| 경로 | 역할 |
|---|---|
| `conf/` | 머신 설정과 SDT에서 생성한 PL 오버레이를 관리합니다. |
| `hw/` | Vivado XSA와 비트스트림을 포함한 시스템 디바이스 트리(SDT)를 보관합니다. |
| `recipes-core/` | `kv260-image`에 설치할 패키지를 지정합니다. |
| `recipes-firmware/` | PL 펌웨어와 오버레이를 빌드하고 부팅 서비스와 카메라 초기화 스크립트를 설치합니다. |
| `recipes-kernel/` | IMX219 드라이버용 커널 설정을 제공합니다. |
| `scripts/` | `gen-machine.sh`로 SDT에서 머신 설정을 생성합니다. |

### 레시피별 역할

| 파일 | 역할 |
|---|---|
| [kv260-image.bb](recipes-core/images/kv260-image.bb) | 펌웨어, 부팅 서비스, V4L2 및 GStreamer 도구를 이미지에 포함합니다. |
| [kv260-pl-firmware](recipes-firmware/kv260-pl-firmware/kv260-pl-firmware_1.0.bb) | 비트스트림을 변환하고 생성된 PL 오버레이와 사용자 DTSI를 함께 컴파일합니다. |
| [kv260-pl-autoload](recipes-firmware/kv260-pl-autoload/kv260-pl-autoload_1.0.bb) | systemd 부팅 서비스와 `/usr/bin/imx219-init.sh`를 설치합니다. |
| [arducam_imx219.cfg](recipes-kernel/linux/files/arducam_imx219.cfg) | 커널의 IMX219 드라이버를 활성화합니다. |

부팅 서비스가 읽는 파일은 다음과 같습니다.

```text
/lib/firmware/xilinx/kv260-pl-firmware/
├── kv260-pl-firmware.bin
└── kv260-pl-firmware.dtbo
```

### VCU 하드웨어 및 이미지 설정

현재 설계는 `hw/imx219_with_vcu.xsa`와 `hw/sdt/imx219_with_vcu.bit`를 사용합니다.
[머신 설정](conf/machine/zynqmp-kv260-sdt-full.conf)의 `MACHINE_FEATURES`에 `vcu`가 포함되어 있고
`MACHINE_HWCODECS`는 `libvcu-omxil`로 설정되어 있습니다. GStreamer 플러그인은
[이미지 레시피](recipes-core/images/kv260-image.bb)의 `IMAGE_INSTALL`에 별도로 포함합니다.

## 2. SDT 하드웨어 구성

[pl.dtsi](hw/sdt/pl.dtsi)에 PL 영상 처리 IP와 VCU가 정의되어 있습니다.
[imx219-user.dtsi](recipes-firmware/kv260-pl-firmware/files/imx219-user.dtsi)는 J9의 IMX219 센서와 MIPI 수신부를 연결합니다.

### 카메라에서 DDR까지

```text
IMX219 → MIPI CSI-2 RX (2 lanes, RAW10)
       → AXIS Subset Converter (TDATA[9:2] → RAW8)
       → Demosaic → Gamma LUT (RBG888_1X24)
       → VPSS CSC (YUV444) → VPSS Scaler (YUV420)
       → Frame Buffer Write → DDR (NV12)
```

### DDR에서 VCU까지

`v_frmbuf_wr_0`가 처리한 프레임을 DDR에 기록하면 Linux에서 V4L2 캡처 장치로 읽을 수 있습니다.
VCU(`vcu_0`, 제어 주소 `0xa0100000`)는 별도 IP입니다. GStreamer가 `v4l2src`로
NV12 프레임을 받아 `omxh264enc`를 통해 VCU에 인코딩을 요청합니다.

```text
DDR (NV12) → V4L2 → v4l2src → omxh264enc (VCU)
           → h264parse → rtph264pay → udpsink → Windows PC
```

### 카메라 프리셋

[imx219-init.sh](recipes-firmware/kv260-pl-autoload/files/imx219-init.sh)는 두 1080p 모드에서 아래 수동 설정을 적용합니다. 640 모드에서는 포맷만 설정합니다.

| 제어 항목 | 1080p30 | 1080p15 |
|---|---:|---:|
| Vertical blanking | 628 | 2336 |
| Exposure | 1704 | 3408 |
| Analogue gain | 200 | 180 |
| Digital gain | 256 | 256 |
| Gamma LUT (R/G/B) | 5/6/5 | 5/6/5 |
| CSC 밝기 / 대비 | 80/47 | 80/47 |
| CSC gain (R/G/B) | 49/54/49 | 49/54/49 |

<a id="stream"></a>

## 3. GStreamer로 H.264 송수신

KV260의 J9에 연결한 IMX219 영상을 VCU로 인코딩해 Windows PC에서 수신합니다.
보드에서 확인한 설정은 1920×1080 NV12, 30 fps, H.264 CBR 4 Mbps입니다.
**`192.168.0.100`은 예시 주소입니다.** Windows PowerShell에서 `ipconfig`를 실행해
KV260과 연결된 이더넷 또는 Wi-Fi 어댑터의 IPv4 주소를 확인하세요.
KV260 송신 명령의 `host=192.168.0.100`을 **실제 수신 PC 주소로 변경**하세요.
UDP 포트는 송신과 수신 모두 `5000`을 사용합니다.

이미지가 준비되지 않았다면 [이미지 빌드](#build)를 먼저 진행하세요.

### KV260에서 PL 로드 확인

보드 전원을 끄고 IMX219를 J9에 연결한 뒤 부팅합니다. 다음 명령은 KV260 터미널에서 실행합니다.

```sh
systemctl status kv260-pl-autoload --no-pager
cat /sys/class/fpga_manager/fpga0/state
command -v imx219-init.sh
```

서비스가 `active (exited)`, FPGA가 `operating`이고 스크립트 경로가 `/usr/bin/imx219-init.sh`이면 카메라를 초기화할 수 있습니다. 부팅 서비스는 PL과 오버레이를 로드합니다. 센서와 영상 처리 IP는 아래 명령으로 설정합니다.

### KV260에서 카메라와 인코더 준비

다른 카메라 앱을 종료하세요. 초기화 로그에 표시된 캡처 장치가 `/dev/video0`과 다르면 아래 명령의 장치 경로를 변경하세요.
`imx219-init.sh`는 인자를 생략하면 640×480으로 설정되므로 `1080p30`을 지정합니다.

```bash
imx219-init.sh 1080p30
v4l2-ctl -d /dev/video0 --get-fmt-video
gst-inspect-1.0 omxh264enc
gst-inspect-1.0 h264parse
```

출력에서 1920×1080과 NV12를 확인합니다. 두 GStreamer 요소는 각각
`kv260-image.bb`의 `gstreamer1.0-omx`와 `gstreamer1.0-plugins-bad-videoparsersbad`가 제공합니다.

### Windows PC에서 먼저 수신 시작 (PowerShell)

GStreamer와 `avdec_h264`가 설치된 PC의 PowerShell에서 실행합니다.
필요하면 Windows 방화벽에서 해당 네트워크의 UDP 5000 수신을 허용합니다.

```powershell
gst-launch-1.0 -v `
    udpsrc port=5000 buffer-size=4194304 `
    caps="application/x-rtp,media=video,clock-rate=90000,encoding-name=H264,payload=96" ! `
    rtpjitterbuffer latency=200 ! `
    rtph264depay ! `
    h264parse ! `
    avdec_h264 ! `
    videoconvert ! `
    autovideosink sync=false
```

### KV260에서 실시간 송신

`host`에 수신 PC의 IPv4 주소를 지정합니다. 이 이미지의 Xilinx OMX 인코더에서
`target-bitrate` 단위는 Kbps이므로 `4000`은 4 Mbps입니다.

```bash
gst-launch-1.0 -e \
    v4l2src device=/dev/video0 ! \
    'video/x-raw,format=NV12,width=1920,height=1080,framerate=30/1' ! \
    omxh264enc control-rate=constant target-bitrate=4000 ! \
    h264parse ! \
    rtph264pay config-interval=1 pt=96 mtu=1200 ! \
    udpsink host=192.168.0.100 port=5000 sync=false async=false
```

송수신을 종료하려면 각 터미널에서 Ctrl+C를 누릅니다.

### 화면이 깨질 때 로컬 녹화로 비교

실시간 송신을 종료하고 KV260에서 같은 인코더 설정으로 300프레임을 저장합니다.
30 fps 기준 약 10초이며 기존 파일이 있으면 덮어씁니다.

```bash
gst-launch-1.0 -e \
    v4l2src device=/dev/video0 num-buffers=300 ! \
    'video/x-raw,format=NV12,width=1920,height=1080,framerate=30/1' ! \
    omxh264enc control-rate=constant target-bitrate=4000 ! \
    h264parse ! 'video/x-h264,stream-format=byte-stream' ! \
    filesink location=/tmp/test_4M.h264
```

파일을 PC로 복사해 VLC 등으로 재생합니다. 파일이 깨끗하고 실시간 화면만 깨지면
송수신 포트, 패킷 손실, 수신 버퍼를 먼저 확인합니다. 파일에서도 같은 현상이 보이면
압축 전 NV12 원본과 비교해 카메라 노이즈와 인코딩 손실을 구분합니다.

## 4. 선택 사항 — JPEG로 네트워크 전송

3절의 송수신을 종료하고 양쪽 모두 아래 JPEG 명령으로 전환합니다. 먼저 테스트 패턴으로 네트워크를 확인하세요.

### Windows PC에서 수신 시작 (PowerShell)

수신 PC에는 GStreamer와 JPEG/RTP 및 화면 출력 플러그인이 설치되어 있어야 하며, `gst-launch-1.0`이 PATH에 등록되어 있어야 합니다. Windows 방화벽에서 GStreamer의 수신 접근(UDP 5000)을 허용하세요.

PowerShell에서 아래 한 줄 명령을 먼저 실행합니다.

```powershell
gst-launch-1.0 -v udpsrc port=5000 caps="application/x-rtp,media=video,encoding-name=JPEG,clock-rate=90000,payload=26" ! rtpjitterbuffer latency=100 ! rtpjpegdepay ! jpegdec ! videoconvert ! autovideosink sync=false
```

### KV260에서 카메라 영상 송신

아래 명령은 KV260의 Linux 셸에서 실행합니다. `192.168.0.100`은 예시입니다. 아래 두 송신 명령의 `host`를 PowerShell에서 `ipconfig`로 확인한 수신 PC의 IPv4 주소로 변경하세요.

```bash
imx219-init.sh 640
sudo gst-launch-1.0 -v v4l2src device=/dev/video0 io-mode=mmap ! 'video/x-raw,format=NV12,width=640,height=480' ! videoconvert ! 'video/x-raw,format=I420' ! jpegenc quality=75 ! rtpjpegpay pt=26 mtu=1400 ! udpsink host=192.168.0.100 port=5000 sync=false async=false
```

송신과 수신은 각 터미널에서 `Ctrl+C`로 종료합니다. 재부팅 후에는 해상도 및 캡처 포맷 설정부터 다시 실행하세요.

### 카메라 없이 네트워크 송수신 확인

카메라 대신 테스트 패턴을 송신하려면 KV260에서 다음을 실행합니다. Windows PC의 수신 명령은 동일합니다.

```bash
gst-launch-1.0 -v videotestsrc is-live=true ! 'video/x-raw,format=I420,width=640,height=480,framerate=30/1' ! jpegenc quality=75 ! rtpjpegpay pt=26 mtu=1400 ! udpsink host=192.168.0.100 port=5000 sync=false async=false
```

## 5. NV12 사진 촬영과 프레임 속도 확인

GStreamer 송신을 중지하고 KV260에서 실행합니다.

```sh
imx219-init.sh 1080p30 photo.nv12
```

스크립트가 미디어 그래프에서 장치를 찾고, 각 포트와 센서, Gamma LUT, CSC를 설정합니다. 처음 5프레임을 건너뛰고 한 프레임을 저장한 뒤 스트리밍을 종료합니다. 같은 이름의 파일이 있으면 새 이름을 사용하세요.

| 명령 | 용도 |
|---|---|
| `imx219-init.sh 640` | 640×480 수신 확인. 인자를 생략해도 동일합니다. |
| `imx219-init.sh 1080p30` | 1920×1080, 목표 30 fps. `1080`도 같은 설정입니다. |
| `imx219-init.sh 1080p15 indoor.nv12` | 실내 정지 장면용 15 fps. 긴 노출로 움직이는 물체가 흐려질 수 있습니다. |

파일명을 생략하면 수신한 프레임을 버리고 설정은 유지합니다. 다른 프로그램이 카메라를 사용 중이면 먼저 종료하세요.

### 프레임 속도 확인 및 추가 촬영

초기화 로그의 화살표 뒤에 표시된 캡처 장치를 사용하세요. 아래 예시는 `/dev/video0`입니다. 프리셋 이름은 목표 속도를 나타내며 실제 속도는 연속 캡처 로그에서 확인합니다.

```sh
video=/dev/video0
v4l2-ctl -d "$video" --stream-mmap=4 --stream-count=150 --stream-to=/dev/null
```

같은 설정으로 한 장 더 촬영하려면 다음 명령을 실행합니다.

```sh
v4l2-ctl -d "$video" --stream-mmap=4 --stream-skip=10 --stream-count=1 --stream-to=next.nv12
```

## 6. 문제 해결

```sh
journalctl -b -u kv260-pl-autoload --no-pager
ls -l /dev/media* /dev/video* /dev/v4l-subdev*
media-ctl -d /dev/media0 -p
```

- **PL 로드 실패** — 서비스 로그와 1절의 펌웨어 파일 두 개를 확인합니다. 이미 동작 중인 PL에 오버레이를 중복 적용하지 마세요.
- **센서나 변환기를 찾지 못함** — 실제 미디어 장치 번호를 확인하고 IMX219부터 캡처까지 8개 엔티티와 7개 활성 링크를 확인합니다. 변환기 이름은 `axi:axis_subsetaxis_subset_conv`처럼 잘릴 수 있습니다.
- **파일이 비어 있음** — 캡처 로그에서 `STREAMON` 이후 `cap dqbuf`와 `bytesused`를 확인합니다. 테스트 보드에서는 `Number of planes: 0` 표시에도 프레임이 수신됐습니다.

<a id="build"></a>
## 7. 이미지 빌드

EDF 프로젝트에서 이 레이어를 `sources/meta-kv260`에 두고 빌드 환경을 준비합니다. 프로젝트 루트에서 실행하면 현재 디렉터리가 `build/`로 바뀝니다.

```bash
source ./edf-init-build-env build
```

`conf/bblayers.conf`에 레이어가 등록되어 있는지 확인하고, `conf/local.conf`의 머신을 [kv260-settings.inc](conf/kv260-settings.inc)의 이름과 맞춥니다.

```bitbake
MACHINE = "zynqmp-kv260-sdt-full"
```

기존 SDT와 생성된 설정을 그대로 사용한다면 바로 이미지를 빌드합니다.

```bash
bitbake kv260-image
```

### Vivado 설계를 변경한 경우

1. 새 XSA에서 추출한 SDT 전체를 `hw/sdt/`에 반영합니다. `system-top.dts`와 해당 설계의 `.bit` 파일 하나를 포함합니다.
2. EDF 빌드 환경의 `build/`에서 `../sources/meta-kv260/scripts/gen-machine.sh`를 실행합니다.
3. 생성된 머신 설정과 `conf/dts/zynqmp-kv260-sdt-full/pl-overlay-full/pl.dtso`의 포트 이름을 확인합니다. [imx219-user.dtsi](recipes-firmware/kv260-pl-firmware/files/imx219-user.dtsi)의 참조를 새 설계에 맞춘 후 이미지를 빌드합니다.

생성 스크립트는 `local.conf`를 변경하지 않습니다. 다시 생성하면 수동 변경이 사라지므로 센서 설정은 사용자 DTSI에 유지하세요.
