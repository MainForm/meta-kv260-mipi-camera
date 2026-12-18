# KV260 YOLOv4-tiny 단일 사진 추론

[vai-yolo-example](files/vai-yolo-example.py)은 사진 한 장에서 COCO 80종 객체를
찾아 클래스 이름, 신뢰도, 원본 사진 기준 좌표를 출력한다. 카메라와 RTSP 서버는 사용하지 않는다.

## 보드에서 실행

이미지에 예제가 설치되어 있으면 어느 디렉터리에서든 다음 명령으로 시작할 수 있다.

```sh
sudo vai-yolo-example
```

기본 모델은 KV260 B3136용 YOLOv4-tiny INT8 480×480이고 기본 사진은
`dog_cat.jpg`다. 인자 없이 실행하면 원본 이미지 크기와 모델 입력 크기(가로×세로),
추론 시간, 검출 개수와 객체별 결과가 터미널에 표시된다.

```sh
# 기본 사진에 검출 상자를 그려 저장
sudo vai-yolo-example -o result.jpg

# 기본 모델로 다른 사진 검출
sudo vai-yolo-example photo.jpg --confidence 0.35 -o result.jpg

# 같은 입출력 구조의 다른 모델 사용
sudo vai-yolo-example --model custom.xmodel photo.jpg
sudo vai-yolo-example custom.xmodel photo.jpg
```

`/dev/dpu` 접근 권한이 있으면 `sudo`를 생략할 수 있다. `-o`를 생략하면
터미널에만 출력한다. 출력 경로를 지정하면 해당 파일을 덮어쓴다.
기본 신뢰도는 0.35이고 클래스별 NMS의 IoU 임계값은 0.45다.
`x, y`는 박스의 왼쪽 위 좌표이고 `w, h`는 너비와 높이다. 단위는 픽셀이다.
표시되는 시간은 VART의 실행 요청부터 완료 대기까지이며 전처리와 후처리는 제외한다.

기본 480 모델로 KV260에서 COCO 이미지 32장을 측정했을 때 VART 실행은 평균
24.68 ms, 전처리와 후처리를 포함한 검출은 평균 35.54 ms(28.14 FPS)였다.
카메라 캡처와 영상 인코딩은 측정에서 제외했다. 같은 YOLOv4-tiny 구조의
416 또는 544 모델도 `--model`로 지정할 수 있다.

## 이미지 구성과 기본 데이터 출처

상위 이미지의 `IMAGE_INSTALL`에 `vai-yolo-example`을 추가하면
[레시피](vai-yolo-example_1.0.bb)가 명령과 기본 데이터를 함께 설치한다.
보드에 별도로 파일을 복사하거나 네트워크에서 다운로드할 필요가 없다.
실행 의존성은 Python 3, NumPy, OpenCV, XIR, VART와 `xlnx-dpu`다.
DPU를 포함한 PL 펌웨어와 오버레이는 상위 이미지에서 구성한다.

| 기본 데이터 | 출처 |
|---|---|
| [tiny4.xmodel](files/tiny4.xmodel) | 상위 프로젝트의 `yolo/build4/variants.sh`로 [Darknet YOLOv4-tiny 가중치](https://github.com/AlexeyAB/darknet/releases/download/yolov4/yolov4-tiny.weights)를 양자화하고 B3136용으로 컴파일한 `build/tiny4/compare/480/b3136/tiny4.xmodel` |
| [dog_cat.jpg](files/dog_cat.jpg) | [Pexels 원본 사진 30642736](https://www.pexels.com/ko-kr/photo/30642736/) · [Pexels 라이선스](https://www.pexels.com/ko-kr/license/) |

기본 데이터 경로는 `/usr/share/vai-yolo-example/`이다. Python 예제 코드의 MIT
라이선스와 모델 및 사진의 이용 조건은 구분한다.

## 코드 읽는 순서

1. `detect()`가 XIR로 모델을 읽고 B3136 fingerprint와 단일 DPU 서브그래프를 확인한다.
2. `preprocess()`가 비율을 유지한 채 사진을 480×480에 맞추고 RGB INT8로 양자화한다.
3. `execute_async()`와 `wait()`로 DPU를 실행한다.
4. `decode()`가 15×15, 30×30 출력의 앵커와 클래스 점수를 복원한다.
5. 원본 사진 좌표로 변환하고 클래스별 NMS로 중복 박스를 제거한다.

상위 프로젝트의 `yolo/tiny4.py`와 `yolo/yolo11.py`에서 단일 사진에 필요한
코드를 한 파일로 정리했다. 앵커와 마스크는
[Darknet의 YOLOv4-tiny 설정](https://github.com/AlexeyAB/darknet/blob/master/cfg/yolov4-tiny.cfg)을 따른다.
같은 B3136용이라도 YOLO11n이나 다른 출력 구조를 사용하는 모델에는 별도 디코더가 필요하다.
