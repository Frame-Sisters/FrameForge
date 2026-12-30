# FrameForge

<p align="center">
  <a href="https://github.com/Frame-Sisters/FrameForge/releases/latest/download/FrameForge-Setup.exe"><img src=".github/download-ko.png" width="340" alt="FrameForge 윈도우용 다운로드"></a>
</p>

<p align="center"><b>무료입니다. 위 버튼을 누르면 설치 파일이 바로 내려받아집니다.</b> 버전 1.0.0 · Windows 10(1809 이상) 또는 11, 64비트 · 설치 파일은 약 12MB이고 나머지는 설치하면서 받습니다.</p>

<p align="center"><sub><a href="https://github.com/Frame-Sisters/FrameForge/issues/new/choose">문제 신고</a> · FrameForge 왼쪽 아래 <b>오류 정보 복사</b> 버튼을 누르면 붙여 넣을 내용이 복사됩니다.</sub></p>

> **파란 "Windows의 PC 보호" 창이 뜰 수 있습니다.** 설치 파일에 코드 서명이 없어서입니다. **추가 정보**를 누른 다음 **실행**을 누르세요.

> **스마트 앱 컨트롤이 켜져 있으면 Windows 11이 설치 파일을 막을 수 있습니다.** 코드 서명이 없기 때문이고, 앱 하나만 예외로 둘 수는 없습니다. 설치하려면 PC 전체에서 꺼야 합니다: Windows 보안 > 앱 및 브라우저 컨트롤 > 스마트 앱 컨트롤. 끄면 모든 앱에 대한 보호가 약해지며, 끌지는 직접 정하시면 됩니다. 최근 Windows 업데이트에서는 다시 설치하지 않고도 켤 수 있지만, 안 되는 PC도 있습니다([Microsoft 안내](https://support.microsoft.com/en-us/topic/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003)).

[English](README.md) · **한국어** · [日本語](README.ja.md) · [Español](README.es.md) · [简体中文](README.zh-Hans.md) · [繁體中文](README.zh-Hant.md)

![프레임 시스터즈 세 자매](program/manual/img/sisters.png)

그림 모으기부터 LoRA 승인까지 창 하나에서 하는 윈도우 프로그램입니다. LoRA를 처음 구워 보는 분을 위해 만들었습니다.

1. **모으기** 유튜브, 픽시브, 단부루, 또는 내 폴더
2. **다듬기** 여백 자르기, 긴 그림 나누기
3. **1차 고르기**
4. **태깅**
5. **최종 선별**
6. **굽기** Anima, 일러스트리어스, SDXL, 포니
7. **비교하고 승인** 승인하면 컴피 목록에 뜹니다

함께 들어 있는 것: 캐릭터 순위를 보여 주는 **Frame Search**(설치할 때 뺄 수 있음), 컴피에서 쓰는 그리기 노드 **Frame Brush**.

![작가 목록(첫 화면)](program/manual/img/shot-home.webp)

*작가 목록(첫 화면)*

![6. 굽기의 진행 막대와 시험 그림(예시 화면)](program/manual/img/shot-s6-run.webp)

*6. 굽기의 진행 막대와 시험 그림(예시 화면)*

![7. 비교하고 승인(예시 화면)](program/manual/img/shot-s7.webp)

*7. 비교하고 승인(예시 화면)*

## Frame Search

요즘 많이 그려지는 캐릭터를 순위로 보여 주는 프로그램입니다.

![Frame Search의 순위 화면(예시 화면)](program/manual/img/shot-fs.webp)

- 단부루나 픽시브 순위를 기간별로 보기
- 마음에 드는 캐릭터는 **단부루에서 모으기**를 누르면 FrameForge에 태그가 바로 들어감

설치할 때 뺄 수 있고, 시작 메뉴의 **Frame Search**로 엽니다.

## Frame Brush

컴피(ComfyUI) 안에서 태그를 칸으로 나눠 적고, LoRA를 쌓고, 그림을 뽑는 노드 묶음입니다. 컴피를 쓰는 분은 편하게 써 보세요.

![컴피의 Frame Brush (4in1)](program/manual/img/shot-brush.webp)

- **Brush 프롬프트**: 긍정과 부정 태그를 칸으로 나눠 적기
- **Brush LoRA**: LoRA 여러 개를 강도와 함께 쌓기
- **Brush 그림**: 그리기, 시드와 크기 정하기
- **Brush XY 실험장**: 설정을 바꿔 가며 표로 비교
- **Brush 한글**: 한글로 적은 장면을 영어 문장으로 바꾸기

설치할 때 **ComfyUI용 FrameForge 노드**를 켜고, 컴피를 껐다 켠 뒤, **Frame Brush (4in1)** 템플릿을 열면 됩니다. 코드를 직접 받았다면 `program\ComfyUI-FrameForge` 폴더를 컴피의 `custom_nodes`에 복사해도 됩니다(모델은 따로 받아지지 않습니다).

**Brush 한글**은 번역 모델이 따로 필요합니다(기본 약 5.2GB). 처음 누르면 받을 파일과 넣을 폴더를 알려 줍니다.

## 필요한 사양

- Windows 10(1809 이상) 또는 11, 64비트
- 굽기와 품질 점수에는 NVIDIA 그래픽카드 (시험한 카드는 RTX 5080 16GB, 8GB와 12GB 설정은 있지만 실제 카드로는 시험하지 않았습니다)
- 저장 공간: 본체 약 3.3GB, LoRA 굽기 약 13GB 추가, 품질 점수 약 1.4GB 추가(설치 중에는 8GB쯤 필요), 다른 베이스 모델은 하나에 약 7GB

## 설치

1. `FrameForge-Setup.exe`를 실행합니다. 설치 전에 무엇이 왜 얼마나 깔리는지 보여 줍니다.
2. 필요한 구성(굽기, 품질 점수, 컴피 노드)을 고릅니다. 컴피 노드를 쓰려면 ComfyUI를 먼저 설치해 두세요.
3. 설치가 중간에 끊기면 시작 메뉴의 "FrameForge 설치 다시 하기"를 누릅니다.

설치 파일 없이: `powershell -ExecutionPolicy Bypass -File program\installer\setup.ps1 -Train`

지울 때는 시작 메뉴의 "FrameForge 제거"를 누르세요. 지워도 그림, 학습 자료, LoRA는 폴더에 남습니다.

## 설명서

설치한 폴더의 [`manual/index.html`](program/manual/index.html)을 더블클릭하면 인터넷 없이 열립니다. 설치부터 첫 LoRA까지 순서대로 안내합니다. 위쪽에서 언어를 고릅니다(English, 한국어, 日本語, Español, 简体中文, 繁體中文). 화면 그림도 고른 언어로 바뀝니다. 추천값의 근거와 메모리 설정, 파일 위치가 궁금한 분은 마지막 장 "숙련자용"을 펼쳐 보세요.

## 라이선스

MIT, Copyright (c) 2026 Bissu ([LICENSE](LICENSE)). 내려받는 모델과 도구는 각자의 조건을 따릅니다([THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)). Anima 모델과 그것으로 만든 LoRA는 비상업 용도입니다.

받는 그림의 권리와 각 사이트의 약관, 모델의 라이선스를 지키는 것은 쓰는 사람의 몫입니다.
