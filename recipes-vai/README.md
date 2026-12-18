# KV260용 Vitis AI 3.5 런타임과 Vivado DPU 드라이버

`recipes-vai/`는 Vivado에서 직접 연결한 DPU를 Linux 애플리케이션에서 사용하기 위한
레시피 여섯 개를 관리한다. 사용자 공간의 Vitis AI 라이브러리 네 개,
커널 공간의 DPU 드라이버 한 개, 단일 사진 객체 검출 예제 한 개로 구성된다.

검증 환경은 EDF 2026.1, Yocto Scarthgap, Linux 6.18.10,
`zynqmp-kv260-sdt-full`, DPUCZDX8G 4.1 B3136 1코어다.
이미지 패키지 선택과 FPGA 펌웨어는 [이미지와 하드웨어 연동](#이미지와-하드웨어-연동)에서 설명한다.

## 레시피 소개

| 레시피 | 소개 | 원본 소스 |
|---|---|---|
| [unilog](unilog/unilog_3.5.bb) | Vitis AI 라이브러리의 로그와 오류 처리를 담당한다. 다른 레시피에서 사용하는 CMake 도우미도 제공한다. | [Vitis-AI · unilog][unilog-src] |
| [target-factory](target-factory/target-factory_3.5.bb) | DPU 이름이나 fingerprint에 해당하는 하드웨어 특성을 조회한다. 실제 장치의 fingerprint는 드라이버에서 읽는다. | [Vitis-AI · target_factory][target-src] |
| [xir](xir/xir_3.5.bb) | Xilinx Intermediate Representation. 컴파일된 `.xmodel`을 읽고 서브그래프, 입출력 텐서, 형상과 양자화 속성을 조회한다. | [Vitis-AI · xir][xir-src] |
| [vart](vart/vart_3.5.bb) | Vitis AI Runtime. XIR로 선택한 DPU 서브그래프의 Runner를 생성하고 버퍼 관리, 실행 요청과 완료 대기를 처리한다. | [Vitis-AI · vart][vart-src] |
| [xlnx-dpu](xlnx-dpu/xlnx-dpu_1.0.bb) | Vivado의 DPUCZDX8G IP를 제어하는 외부 Linux 커널 모듈이다. VART가 `/dev/dpu`를 통해 장치 정보 조회, DMA 버퍼 관리와 DPU 실행을 요청할 수 있게 한다. | [linux-xlnx · 드라이버][dpu-c], [헤더][dpu-h] |
| [vai-yolo-example](example/vai-yolo-example_1.0.bb) | 기본 제공하는 YOLOv4-tiny 480 모델과 사진으로 DPU 추론을 수행한다. [예제 사용법](example/README.md)을 참고한다. | [프로젝트 Python 예제](example/files/vai-yolo-example.py) |

XIR과 VART는 Python 바인딩을 포함한다. `import xir, vart`는 바인딩 로딩만
확인하므로 장치 등록과 실제 추론은 별도로 검사한다.

## YOLOv4-tiny 예제 실행 결과

KV260에서 다음 명령을 실행하면 기본 사진 [dog_cat.jpg](example/files/dog_cat.jpg)를
480×480 RGB INT8 입력으로 변환해 B3136 DPU에서 추론한다. 검출 결과는 터미널에
표시되고, 검출 상자를 그린 사진은 현재 디렉터리의 `result.jpg`에 저장된다.

```sh
sudo vai-yolo-example -o result.jpg
```

기본 설정(신뢰도 0.35, 클래스별 NMS IoU 0.45)으로 보드에서 사람, 고양이, 개를
각각 하나씩 검출했다. 아래 좌표는 원본 사진(3403×2202 픽셀) 기준이다.
`x`, `y`는 상자의 왼쪽 위 좌표이고 `w`, `h`는 너비와 높이다.

```text
Detections: 3
person 0.92  x=2372 y=0 w=957 h=1812
cat 0.80  x=1825 y=961 w=574 h=958
dog 0.62  x=633 y=0 w=957 h=1838
```

![KV260에서 YOLOv4-tiny 480으로 검출한 왼쪽의 개, 가운데 고양이, 오른쪽 사람](example/dog_cat_480_result.jpg)

### KV260에서 측정한 처리 시간

예제의 `Inference time`은 VART의 실행 요청부터 완료 대기까지 걸린 시간이다.
같은 모델로 COCO 이미지 32장을 처리했을 때 이 구간은 평균 **24.68 ms**였다.
전처리와 후처리를 포함한 검출은 평균 **35.54 ms(28.14 FPS)**였다.
카메라 캡처와 영상 인코딩은 측정에서 제외했다.

다른 사진이나 모델로 실행하는 방법은 [예제 사용법](example/README.md)을 참고한다.

## 소스 출처와 프로젝트 변경 사항

### Vitis AI 런타임

네 라이브러리의 원본은 AMD의 [Xilinx/Vitis-AI][vai-src] 저장소에서 가져온다.
[runtime.inc](include/runtime.inc)의 `VAI_REV`는 `b7953a2a9f60e23efdfced5c186328dd1449665c`로
고정했다. BitBake가 이 커밋의 아카이브를 내려받아 SHA-256으로 검증하고
`src/vai_runtime/` 아래에서 각 레시피의 소스를 선택한다. 레시피 이름의
하이픈을 밑줄로 바꾸므로 `target-factory`의 소스 디렉터리는 `target_factory`다.

레시피는 AMD [meta-vitis의 기존 recipes-vai][old-recipes]가 사용한 소스 리비전을
따른다. AMD는 [XIR 컴파일 실패로 관련 레시피를 비활성화][skip-xir]한 뒤
[유지보수가 중단된 레시피를 삭제][remove-vai]했다. 이 레이어에서는 EDF 2026.1의
GCC, Protobuf 및 Python 크로스 빌드 환경에 맞게 설정을 조정했다.
[unilog 패치][patch-src]는 기존 meta-vitis에서 그대로 가져왔다.
[kv260-dpu-check](vart/files/kv260-dpu-check)는 이 프로젝트에서 작성한 진단 도구다.

GitHub 아카이브를 사용하므로 BitBake가 `src-uri-bad` 경고를 출력할 수 있다.
장기 재빌드용으로 `build/downloads/Vitis-AI-*.tar.gz`를 보관한다.

### Vivado DPU 커널 드라이버

AMD [Xilinx/linux-xlnx의 드라이버 삭제 커밋][remove-dpu] 직전 리비전
`2853fcaf4d503fdb04f6d120638d1c01187f1861`의 `drivers/misc/`에서
[원본 C 코드][dpu-c]와 [원본 헤더][dpu-h]를 가져와 [xlnx-dpu/files/](xlnx-dpu/files/)에 보관한다.
빌드 시 레시피의 `file://` 경로로 이 파일들을 사용한다.

- [xlnx_dpu.c](xlnx-dpu/files/xlnx_dpu.c)는 Linux 6.18에 맞춰
  `linux/device.h`를 포함하고, 두 곳의 `iommu_present(xdpu->dev->bus)`를
  `device_iommu_mapped(xdpu->dev)`로 바꿨다. 해당 장치의 DMA 주소 변환 여부를 확인한다.
- [xlnx_dpu.h](xlnx-dpu/files/xlnx_dpu.h)는 원본과 동일하다.
- [Makefile](xlnx-dpu/files/Makefile)과 [모듈 레시피](xlnx-dpu/xlnx-dpu_1.0.bb)는
  이 프로젝트에서 외부 모듈 빌드, 정리, 설치와 자동 로드를 위해 추가했다.

## BitBake가 읽는 순서와 의존성

[레이어 설정](../conf/layer.conf)의 `recipes-*/*/*.bb` 패턴이 여섯 레시피를
찾는다. 아래 라이브러리 레시피의 화살표는 왼쪽 파일이 오른쪽 파일을 `require`한다는 의미다.
`.inc` 파일은 여러 레시피가 공유하는 설정이며 별도 패키지를 만들지 않는다.

```text
unilog_3.5.bb          ────────────────→ include/runtime.inc
target-factory_3.5.bb  ────────────────→ include/runtime.inc
xir_3.5.bb             ─→ include/python.inc ─→ include/runtime.inc
vart_3.5.bb            ─→ include/python.inc ─→ include/runtime.inc
```

| 파일 | 변경 시 영향 범위 |
|---|---|
| [runtime.inc](include/runtime.inc) | 사용자 공간 레시피 네 개에 공통 소스 리비전, SHA-256, CMake 공유 라이브러리 빌드와 테스트 비활성화 설정을 적용한다. Git 정보가 없는 아카이브에 버전을 기록하고 Protobuf 4의 Abseil 링크 의존성을 보완한다. |
| [python.inc](include/python.inc) | XIR과 VART에 Python 크로스 빌드 환경, pybind11, 타깃 설치 경로, NumPy 의존성과 GCC 13용 `cstdint` 포함 설정을 적용한다. |
| [unilog의 CMake 패치](unilog/files/0001-fix-python-path-for-petalinux.patch) | 크로스 빌드 중 Python 인터프리터를 실행해 설치 경로를 추정하는 코드를 끈다. XIR과 VART는 `python.inc`가 전달하는 타깃 Python 경로를 사용한다. |
| [kv260-dpu-check](vart/files/kv260-dpu-check) | `vart`에 포함되는 장치 진단 도구다. B3136 1코어와 특정 fingerprint를 검사하므로 하드웨어 구성이 바뀌면 기대값을 재검토한다. |

### 다른 레이어에서 공통 설정 사용

`meta-kv260`을 `BBLAYERS`에 등록하면 [layer.conf](../conf/layer.conf)가 레이어 루트를
`BBPATH`에 추가한다. 다른 레이어의 레시피에서도 다음과 같이 포함할 수 있다.

```bitbake
require recipes-vai/include/runtime.inc
```

Python 바인딩이 필요한 경우 `require recipes-vai/include/python.inc`만 사용한다.
이 파일이 내부에서 `runtime.inc`를 포함한다. 두 설정 모두 Vitis AI 소스와 빌드 방식을
지정하고 레시피 이름에서 소스 경로를 계산하므로, VART를 사용하는 앱은 보통
`RDEPENDS:${PN} += "vart"`로 실행 의존성만 선언하면 된다.

### 레시피의 빌드 의존성

`DEPENDS`는 컴파일에 필요한 도구, 헤더, 라이브러리를 레시피별 sysroot에
준비한다. 아래 표는 이 디렉터리에서 명시한 항목을 공통 설정까지 합친 것이다.

| 레시피 | 명시한 `DEPENDS` |
|---|---|
| `unilog` | `glog`, `boost` |
| `target-factory` | `unilog`, `protobuf-native`, `protobuf` |
| `xir` | `unilog`, `protobuf-native`, `protobuf`, `python3-pybind11`, `boost` |
| `vart` | `unilog`, `protobuf-native`, `protobuf`, `python3-pybind11`, `json-c`, `xir`, `target-factory` |

`protobuf-native`는 빌드 호스트에서 사용하는 도구를 제공하고 `protobuf`는
ARM64 타깃용 라이브러리를 제공한다. `unilog` 준비 후 `xir`과
`target-factory`는 서로 독립적으로 빌드할 수 있다.

[xlnx-dpu](xlnx-dpu/xlnx-dpu_1.0.bb)는 공통 `.inc`를 사용하지 않는다.
`inherit module`로 Yocto의 커널 빌드 환경을 사용하며,
`COMPATIBLE_MACHINE`으로 빌드 대상을 `zynqmp-kv260-sdt-full`로 제한한다.
`KERNEL_MODULE_AUTOLOAD`는 부팅 시 `xlnx_dpu`를 로드하도록 설정한다.

[vai-yolo-example](example/README.md)은 기존 런타임을 사용하는 Python 애플리케이션이다.
공통 `.inc`를 포함하지 않고 `RDEPENDS`로 VART, XIR, DPU 드라이버와 Python 실행 환경을 요청한다.
예제는 이미지에서 `vai-yolo-example`을 선택할 때 설치된다.

### 이미지에 설치되는 경로

`RDEPENDS`는 패키지 설치 시 함께 필요한 패키지를 지정한다. Yocto는
공유 라이브러리 링크 정보에서도 런타임 의존성을 자동으로 생성한다.

- `vart`는 `xir`, `target-factory`, 진단 도구용 `python3-fcntl`을 명시한다.
- `xir`과 `vart`는 `python.inc`에서 `python3-core`, `python3-numpy`를 추가한다.
- `unilog`는 공유 라이브러리 의존성으로 설치된다. 기존 빌드의
  `pkgdata`에서 `vart`와 `target-factory`가 모두 `unilog`를 요구하는 것을 확인했다.

이미지에서 `vart`를 선택하면 나머지 세 런타임 패키지도 설치된다.
**`xlnx-dpu`는 이미지에서 별도로 선택한다.** 같은 디렉터리에 있어도
`vart`의 빌드 및 런타임 의존성에는 커널 모듈이 포함되지 않는다.
`bitbake vart`만 실행하면 패키지를 빌드하며 이미 만들어진 SD 카드나
실행 중인 보드의 파일은 바뀌지 않는다.

## Vivado용 VART 설정

기존 Fixed XSA에는 Vivado에서 직접 연결한 DPU가 들어 있다.
[AMD의 Vitis AI 3.5 통합 가이드](https://xilinx.github.io/Vitis-AI/3.5/html/docs/workflow-system-integration.html)에
따라 VART는 DNNDK 컨트롤러와 `/dev/dpu`를 사용한다.

```text
Python 애플리케이션
  ├─ xir.Graph.deserialize() → .xmodel에서 DPU 서브그래프 선택
  └─ vart.Runner.create_runner() → execute_async() → wait()
       └─ DPU Runner → DNNDK 컨트롤러 → /dev/dpu → xlnx_dpu → DPUCZDX8G
```

| `vart_3.5.bb` 설정 | 실제 영향 |
|---|---|
| `IS_EDGE=ON`, `ENABLE_DPU_RUNNER=ON` | 임베디드 타깃용 DPU Runner를 빌드한다. |
| `ENABLE_CPU_RUNNER=OFF`, `ENABLE_SIM_RUNNER=OFF` | 일반 CPU Runner와 시뮬레이션 Runner를 끈다. 혼합 그래프의 CPU 연산은 애플리케이션에서 처리해야 한다. |
| `CMAKE_DISABLE_FIND_PACKAGE_XRT=ON` | 이 VART 빌드에서 XRT 패키지 탐색을 끈다. 다른 레시피나 시스템 전체의 XRT 설정에는 영향을 주지 않는다. |
| `do_configure:append` | `compile_commands.json`에서 `dpu_controller_dnndk.cpp`가 빠졌거나 `dpu_control_xrt.cpp`가 선택되면 빌드를 중단한다. |
| `FILES_SOLIBSDEV`, `FILES`, `INSANE_SKIP` | VART가 이름으로 로드하는 버전 없는 `.so`를 런타임 패키지에 포함하고 해당 패키지의 `dev-so` QA 검사만 예외 처리한다. |
| `do_install:append` | 패키지 준비 디렉터리에서 XRT 펌웨어 경로가 든 `vart.conf`를 제거하고 진단 도구를 설치한다. |

현재 빌드에는 `libvart-xrt-device-handle.so`도 생성된다. 이 파일의 이름만으로
XRT 사용 여부를 판단하기 어렵다. 기존 산출물의 ELF 의존성에는 XRT가 없고
컴파일 목록에는 DNNDK 컨트롤러가 선택되어 있다.

## 이미지와 하드웨어 연동

패키지를 이미지에 넣고 DPU 장치를 등록하려면 다음 구성도 필요하다. 이 파일들은 `recipes-vai/` 밖에 있다.

| 경로 | 역할과 누락 시 영향 |
|---|---|
| [kv260-image.bb](../recipes-core/images/kv260-image.bb) | `IMAGE_INSTALL`에 `vart`, `xlnx-dpu`, `packagegroup-vitis-aiml`, `python3-numpy`를 추가한다. 레시피 등록만으로는 이미지에 자동 설치되지 않는다. |
| [kv260-pl-firmware](../recipes-firmware/kv260-pl-firmware/) | DPU를 포함한 bitstream과 PL 오버레이를 패키징한다. [imx219-user.dtsi](../recipes-firmware/kv260-pl-firmware/files/imx219-user.dtsi)에서 DPU를 활성화한다. SPI 110은 DPU가 사용하며 같은 인터럽트를 쓰는 ZOCL 노드는 제외한다. |
| [kv260-pl-autoload](../recipes-firmware/kv260-pl-autoload/) | 부팅 시 `fpgautil`로 펌웨어와 오버레이를 적용한다. 드라이버와 DPU 장치가 연결되면 `/dev/dpu`가 생성된다. |

EDF 2026.1의 `meta-vitis/recipes-core/packagegroups/packagegroup-vitis-aiml.bb`는
기반 라이브러리와 개발 도구를 제공한다. 해당 그룹에 위 여섯 패키지는 포함되지 않는다.
예제 패키지는 `tiny4.xmodel`과 `dog_cat.jpg`를 포함한다. 모델 변환 도구와 RTSP 서비스는 별도로 관리한다.

### XCLBIN 방식으로 전환할 때

현재 레시피는 Vivado용 백엔드를 강제한다. 별도 브랜치에서 XRT를 적용할 때는
`vart_3.5.bb`의 XRT 의존성, CMake 옵션, 컨트롤러 검사, `vart.conf` 설치를 함께
검토한다. 하드웨어와 일치하는 `.xclbin`, XRT와 ZOCL, 이미지 패키지, 장치 트리,
PL 로딩 절차도 함께 검증한다. `kv260-dpu-check`는 `/dev/dpu` 전용이다.
두 드라이버가 같은 DPU 자원을 동시에 관리하지 않도록 한다.

[vai-src]: https://github.com/Xilinx/Vitis-AI/tree/b7953a2a9f60e23efdfced5c186328dd1449665c/src/vai_runtime
[old-recipes]: https://github.com/Xilinx/meta-vitis/tree/cbc3e841b652c37343b04f5fe83bf3c93c2e0b02/recipes-vai
[skip-xir]: https://github.com/Xilinx/meta-vitis/commit/cbc3e841b652c37343b04f5fe83bf3c93c2e0b02
[remove-vai]: https://github.com/Xilinx/meta-vitis/commit/b9a82874918d17efcca49ed90c5c901818cab9de
[patch-src]: https://github.com/Xilinx/meta-vitis/blob/cbc3e841b652c37343b04f5fe83bf3c93c2e0b02/recipes-vai/unilog/files/0001-fix-python-path-for-petalinux.patch
[remove-dpu]: https://github.com/Xilinx/linux-xlnx/commit/c8e20af31a6db4e1a83bc302152b47eedd277de7
[dpu-c]: https://github.com/Xilinx/linux-xlnx/blob/2853fcaf4d503fdb04f6d120638d1c01187f1861/drivers/misc/xlnx_dpu.c
[dpu-h]: https://github.com/Xilinx/linux-xlnx/blob/2853fcaf4d503fdb04f6d120638d1c01187f1861/drivers/misc/xlnx_dpu.h
[unilog-src]: https://github.com/Xilinx/Vitis-AI/tree/b7953a2a9f60e23efdfced5c186328dd1449665c/src/vai_runtime/unilog
[target-src]: https://github.com/Xilinx/Vitis-AI/tree/b7953a2a9f60e23efdfced5c186328dd1449665c/src/vai_runtime/target_factory
[xir-src]: https://github.com/Xilinx/Vitis-AI/tree/b7953a2a9f60e23efdfced5c186328dd1449665c/src/vai_runtime/xir
[vart-src]: https://github.com/Xilinx/Vitis-AI/tree/b7953a2a9f60e23efdfced5c186328dd1449665c/src/vai_runtime/vart
