# K-S2 필름 룩 포팅 (kpfilms/kpcurves → K-S2)

목표: KPx의 `tools/kpfilms.py`·`kpcurves.py`를 K-S2 fw 1.20에 맞춰 Custom Image 프리셋에
필름 룩을 입히는 카드 파일(LOOK.BIN, FILMS/Pnn.LK·Pnn.TN, STOCK.*, FILMS.TXT)을 생성.

## ✅ 검증된 성과: Custom Image look-행렬 클러스터 위치 확정

kpfilms가 패치하는 **MAT0**(look 행렬 배열)의 K-S2 주소를 **모델 불변 앵커로 바이트 단위 검증**:
- **K-S2 MAT0 = `0x4094f574`**, 엔트리 13개(0~12), 18바이트 간격, Q2.13 3×3(각 행 합 8192).
- 검증: sRGB→AdobeRGB 변환 행렬 `5857 2334 0 / 0 8192 0 / 0 335 7856`(모델 불변, KP `0x40B7690A`)이
  K-S2 `0x4094f882`(클러스터 바로 뒤)에 **같은 바이트로 존재** → KP rodata 레이아웃과 정확히 대응.
- KP Flat 행렬(`0x40B7668E`)은 K-S2에 없음 → K-S2에 Flat 프리셋 없음과 일치(교차검증).

### 디코드된 13개 행렬 (채도 특성)
| idx | 대각합/8192/3 (≈채도) | | idx | ≈채도 |
|---|---|---|---|---|
| 0 | 1.46 (강) | | 7 | IDENTITY |
| 1 | IDENTITY | | 8 | IDENTITY |
| 2 | IDENTITY | | 9 | 0.81 (저채도) |
| 3 | 1.13 | | 10 | 1.06 |
| 4 | 1.03 | | 11 | 0.66 (최저채도) |
| 5 | 1.19 | | 12 | 1.47 (강) |
| 6 | 1.20 | | | |

## ⏳ 남은 구조 (각각 K-S2 주소 재배치 필요; KP/K-1II 참조주소는 pentax-rom ARCHITECTURE.md)
| kpfilms/kpcurves 심볼 | 역할 | KP 주소 | K-1II 주소 | K-S2 |
|---|---|---|---|---|
| `MAT0` | look 행렬 배열 | 0x40B76622 | - | **0x4094f574 ✅** |
| (AdobeRGB 행렬) | 앵커 | 0x40B7690A | - | 0x4094f882 ✅ |
| `SLOT` | 프리셋→행렬 idx 매핑 | (descriptor 표) | - | ⏳ descriptor 표 필요 |
| descriptor 표 | CI type→행렬 (FUN_4022A734) | 0x40324ED8 | - | ⏳ |
| `GENERATOR` | 톤커브 생성 함수 (armlite 실행) | 0x4032C8DC | 0x402320FC | ⏳ |
| `REVERSAL` | Reversal 커브 | 0x4032D7BC | - | ⏳ |
| `TONE` | 16385엔트리 리맵 커브 | 0x40B90CAC | 0x40B346D4 | ⏳(앵커 재시도) |
| `SECT` | 108 섹터 계수 | 0x40B9D358 | - | ⏳ |
| `SETS` | RAM 블렌딩 구조 2개 | 0x41056928/0x41056998 | - | ⏳ |
| 커브 families 표 | ROM 커브군 포인터 | - | 0x41208AFC | ⏳ |
| 감마 gains | - | 0x40B433F0 | 0x40AEC2D4 | ⏳ |
| `CROSS_TABLES` | 크로스 변형 표 | 0x4100391C | - | ⏳ |

## K-S2 색-행렬 rodata 영역 지도 (정적 발견)
- **1차 배열 `0x4094f574`**: 13개 Q13 행렬(0~12), 18B stride. look-행렬 후보.
- 배열 앞 `0x4094f562..574`: 바이트 플래그(`0 0 0 1 1 0 1 …`) — 인덱스 표 아님.
- **AdobeRGB 앵커 `0x4094f882`**(모델 불변), 참조처 코드 `0x40224a80`, `0x40301d24`(Adobe 색공간 변환).
- **2차 포인터 표 `0x4094f6c4`**: `{0x4094f894, 8a6, 8b8, 8ca, def×4}` → AdobeRGB 뒤 18B-stride 2차 행렬
  배열(4-quadrant/cross 섹터; kpfilms `SETS`/`QUAD_SECTORS` 대응 추정).
- 1차 배열을 참조하는 코드: `0x40889f34` 함수(리터럴 풀 `0x4088a054`에 `0x4094f56a/56d/6c4`).

## ⛔ SLOT 매핑이 정적 분석의 벽 (가장 큰 미해결)
프리셋→행렬 인덱스 매핑을 정적으로 확정 불가:
- KP는 CI type→행렬 descriptor를 **런타임 .bss에 생성** → 이미지에 정적 표 없음.
- 1차 배열 idx 0 채도 1.46 ≠ KP "idx0=Natural(중립)" → 순서 가정 불가, 코드서 유도 필요.
- KP look 행렬 바이트값이 문서에 없어 대조 매칭도 불가.
- **해결책**: CI type descriptor 빌더(KP FUN_4022A734) 디스어셈블 추적 필요 →
  K-S2 Ghidra 디컴파일 있어야 현실적(pentax-rom은 K-1II만 보유). 또는 카메라에서
  프리셋별로 찍어 행렬을 역추정.

### (참고) 프리셋 매핑(SLOT) 일반 주의
K-S2 Custom Image는 11종(Flat 없음): Bright, Natural, Portrait, Landscape, Vibrant, Radiant,
Muted, Bleach Bypass, Reversal Film, Monochrome, Cross Processing. kpfilms의 PRESET/SLOT(12종,
Flat 포함)을 K-S2 CI type 순서로 재작성해야 함. descriptor 표에서 CI type→행렬 idx를 읽어 확정.

## ⚠️ 검증 한계
생성한 look 파일이 "맞는지"는 **카메라나 에뮬레이터에서 실제 적용해 봐야** 확인 가능.
행렬·커브 구조는 정적으로 위치·포맷을 특정할 수 있으나, 최종 룩의 정합성 검증은
옵션 1(에뮬레이터 빌드)과 같은 하드웨어/빌드 환경 천장에 걸림.
또한 실제 생성에는 sigma-dp2m-cfw의 `data/filmpack.bin`(필름 데이터)이 필요.

## 재현
`research/tools/mats.py`로 행렬 스캔, 아래로 앵커 검증:
행렬 `5857 2334 0 ...`를 `<9h`로 검색 → `0x4094f882` 확인.
