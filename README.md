# meta-kv260 | KV260에서 IMX219로 촬영하기

AMD EDF용 Yocto 레이어입니다. KV260의 **J9** 커넥터에 연결한 Arducam IMX219에서 영상을 받아 NV12로 저장합니다. Vivado 기본 IP와 Linux의 기존 V4L2 드라이버를 사용하며, 별도의 HLS IP나 카메라 커널 소스 패치가 필요하지 않습니다.

이미지를 준비했다면 아래 촬영 절차부터 시작하세요. 직접 이미지를 만들 때는 [이미지 빌드](#build)를 참고하세요.

## 1. 부팅 후 첫 사진 촬영

보드 전원을 끄고 IMX219를 J9에 연결한 뒤 부팅합니다. 다음 명령은 KV260 터미널에서 실행합니다.

```sh
systemctl status kv260-pl-autoload --no-pager
cat /sys/class/fpga_manager/fpga0/state
command -v imx219-init.sh
```

서비스가 `active (exited)`, FPGA가 `operating`이고 스크립트 경로가 `/usr/bin/imx219-init.sh`이면 촬영을 시작합니다. 부팅 서비스는 PL과 오버레이를 로드합니다. 센서와 영상 처리 IP는 아래 명령으로 설정합니다.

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

## 2. PC에서 PNG로 변환

FFmpeg와 OpenSSH가 설치된 Windows PC의 PowerShell에서 실행합니다. 보드 IP와 계정은 실제 환경에 맞게 변경하세요.

```powershell
scp amd-edf@192.168.0.17:~/photo.nv12 .
(Get-Item .\photo.nv12).Length
```

NV12 파일에는 해상도나 행 간격(stride) 정보가 없습니다. 테스트 보드에서는 한 줄에 3840바이트가 할당됐습니다. **1080p 한 프레임이 6,220,800바이트**라면 각 줄의 오른쪽 패딩을 잘라냅니다.

```powershell
ffmpeg -f rawvideo -pixel_format nv12 -video_size 3840x1080 -i photo.nv12 -vf "crop=1920:1080:0:0" -frames:v 1 photo.png
Start-Process .\photo.png
```

패딩 없이 **3,110,400바이트**라면 아래 명령을 사용합니다.

```powershell
ffmpeg -f rawvideo -pixel_format nv12 -video_size 1920x1080 -i photo.nv12 -frames:v 1 photo.png
```

640×480에서 2,764,800바이트가 저장되면 입력 크기를 `3840x480`, 필터를 `crop=640:480:0:0`으로 바꿉니다.

## 3. 프레임 속도 확인 및 추가 촬영

초기화 로그의 화살표 뒤에 표시된 캡처 장치를 사용하세요. 아래 예시는 `/dev/video0`입니다. 프리셋 이름은 목표 속도를 나타내며 실제 속도는 연속 캡처 로그에서 확인합니다.

```sh
video=/dev/video0
v4l2-ctl -d "$video" --stream-mmap=4 --stream-count=150 --stream-to=/dev/null
```

같은 설정으로 한 장 더 촬영하려면 다음 명령을 실행합니다.

```sh
v4l2-ctl -d "$video" --stream-mmap=4 --stream-skip=10 --stream-count=1 --stream-to=next.nv12
```

## 4. 영상 처리 경로와 프리셋

```text
IMX219 → MIPI CSI-2 RX (2 lanes, RAW10)
       → AXIS Subset Converter (TDATA[9:2] → RAW8)
       → Demosaic → Gamma LUT (RBG888_1X24)
       → VPSS CSC (YUV444) → VPSS Scaler (YUV420)
       → Frame Buffer Write → DDR (NV12)
```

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

## 5. 문제 해결

```sh
journalctl -b -u kv260-pl-autoload --no-pager
ls -l /dev/media* /dev/video* /dev/v4l-subdev*
media-ctl -d /dev/media0 -p
```

- **PL 로드 실패** — 서비스 로그와 아래 펌웨어 파일 두 개를 확인합니다. 이미 동작 중인 PL에 오버레이를 중복 적용하지 마세요.
- **센서나 변환기를 찾지 못함** — 실제 미디어 장치 번호를 확인하고 IMX219부터 캡처까지 8개 엔티티와 7개 활성 링크를 확인합니다. 변환기 이름은 `axi:axis_subsetaxis_subset_conv`처럼 잘릴 수 있습니다.
- **파일이 비어 있음** — 캡처 로그에서 `STREAMON` 이후 `cap dqbuf`와 `bytesused`를 확인합니다. 테스트 보드에서는 `Number of planes: 0` 표시에도 프레임이 수신됐습니다.

<a id="build"></a>
## 6. 이미지 빌드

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

## 7. 선택 사항 — GStreamer로 네트워크 전송

아래는 NV12 입력에 맞춘 송수신 예시입니다. 먼저 테스트 패턴으로 네트워크를 확인하세요.

### Windows PC에서 수신 시작 (PowerShell)

수신 PC에는 GStreamer와 JPEG/RTP 및 화면 출력 플러그인이 설치되어 있어야 하며, `gst-launch-1.0`이 PATH에 등록되어 있어야 합니다. Windows 방화벽에서 GStreamer의 수신 접근(UDP 5000)을 허용하세요.

PowerShell에서 아래 한 줄 명령을 먼저 실행합니다.

```powershell
gst-launch-1.0 -v udpsrc port=5000 caps="application/x-rtp,media=video,encoding-name=JPEG,clock-rate=90000,payload=26" ! rtpjitterbuffer latency=100 ! rtpjpegdepay ! jpegdec ! videoconvert ! autovideosink sync=false
```

### KV260에서 카메라 영상 송신

아래 명령은 KV260의 Linux 셸에서 실행합니다. 수신 PC의 IP는 `192.168.0.12`, UDP 포트는 `5000`을 사용합니다. 다른 PC에서 수신한다면 `host` 값을 변경하세요.

```bash
imx219-init.sh 640
sudo gst-launch-1.0 -v v4l2src device=/dev/video0 io-mode=mmap ! 'video/x-raw,format=NV12,width=640,height=480' ! videoconvert ! 'video/x-raw,format=I420' ! jpegenc quality=75 ! rtpjpegpay pt=26 mtu=1400 ! udpsink host=192.168.0.12 port=5000 sync=false async=false
```

송신과 수신은 각 터미널에서 `Ctrl+C`로 종료합니다. 재부팅 후에는 해상도 및 캡처 포맷 설정부터 다시 실행하세요.

### 카메라 없이 네트워크 송수신 확인

카메라 대신 테스트 패턴을 송신하려면 KV260에서 다음을 실행합니다. Windows PC의 수신 명령은 동일합니다.

```bash
gst-launch-1.0 -v videotestsrc is-live=true ! 'video/x-raw,format=I420,width=640,height=480,framerate=30/1' ! jpegenc quality=75 ! rtpjpegpay pt=26 mtu=1400 ! udpsink host=192.168.0.12 port=5000 sync=false async=false
```
