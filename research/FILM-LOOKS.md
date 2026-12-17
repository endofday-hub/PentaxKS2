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
| `SLOT` | 프리셋 이름→행렬 idx 매핑 | (descriptor 표) | - | **✅ 아래 표 (이름까지)** (빌더 0x40889930) |
| descriptor 표 | CI type→행렬 (FUN_4022A734) | 0x40324ED8 | - | **0x40d48840** (stride 0x40, 14슬롯) ✅ |
| `GENERATOR` | 톤커브 생성 함수 (armlite 실행) | 0x4032C8DC | 0x402320FC | **0x4022d914 ✅** (검증) |
| `REVERSAL` | Reversal 커브 | 0x4032D7BC | - | **0x4022e96c ✅** (검증) |
| `TONE` | 16385엔트리 리맵 커브 | 0x40B90CAC | 0x40B346D4 | **0x4096111c ✅** (검증) |
| `SECT` | 108 섹터 계수 | 0x40B9D358 | - | **0x409e6b04 ✅** (구조검증) |
| `SETS` | RAM 블렌딩 구조 2개 | 0x41056928/0x41056998 | - | 0x41060000/0x41060070 (라이브+포인터표 강화; 필드접근/TAIL 미확정) |
| 커브 families 표 | ROM 커브군 포인터 | - | 0x41208AFC | 0x40d0a154/160 (후보) — **생성 미사용** |
| 감마 gains | - | 0x40B433F0 | 0x40AEC2D4 | **생성 미사용**(어떤 도구도 참조 안 함) |
| `CROSS_TABLES` | 크로스 변형 표 | 0x4100391C | - | ~~0x402276bc~~ **기각(무참조)**; 미확정 |

## K-S2 색-행렬 rodata 영역 지도 (정적 발견)
- **1차 배열 `0x4094f574`**: 13개 Q13 행렬(0~12), 18B stride. look-행렬 후보.
- 배열 앞 `0x4094f562..574`: 바이트 플래그(`0 0 0 1 1 0 1 …`) — 인덱스 표 아님.
- **AdobeRGB 앵커 `0x4094f882`**(모델 불변), 참조처 코드 `0x40224a80`, `0x40301d24`(Adobe 색공간 변환).
- **2차 포인터 표 `0x4094f6c4`**: `{0x4094f894, 8a6, 8b8, 8ca, def×4}` → AdobeRGB 뒤 18B-stride 2차 행렬
  배열(4-quadrant/cross 섹터; kpfilms `SETS`/`QUAD_SECTORS` 대응 추정).
- 1차 배열을 참조하는 코드: `0x40889f34` 함수(리터럴 풀 `0x4088a054`에 `0x4094f56a/56d/6c4`).

## ✅ SLOT 매핑 해독 (2026-12-16, Ghidra) — "가장 큰 미해결" 해결

K-S2 Ghidra 디컴파일로 **CI descriptor 빌더를 찾아 descriptor→행렬 idx 매핑을 추출**(KP FUN_4022A734 대응).
- **빌더 `0x40889930`** `push {r4-r11,lr}` (ARM). `FUN_4089b290`을 14회 호출해 descriptor 14개 조립.
- **등록자 `FUN_4089b290`**: descriptor struct(0x40B/16워드)를 채움 — [0..4]=param2..6, [5..7]·[0x17/1a/1d]=
  3바이트 필드×4(행렬 행 등), [8..0xf]=8워드. 호출 시그니처 `(dest, param2=MAT0베이스, matrix_src, curve_cfg, ...)`.
- **descriptor 테이블 base `0x40d48840`, stride 0x40(64B), 14슬롯.** (리터럴 풀 `0x4088a054`에 dest/cfg 포인터.)
- 빌더에서 `puVar1 = 0x4094f6c4`(= MAT0 base + 0x150). 각 호출의 `matrix_src`가 **전부 MAT0(`0x4094f574`)의
  18바이트 stride 엔트리에 정확히 정렬** → 매핑 확증(랜덤 오프셋이면 18B 경계에 다 맞을 수 없음).

**슬롯(=CI type enum) → 프리셋 이름 → 행렬 idx 매핑 (✅ 이름까지 해독):**
| slot=CI | 프리셋 이름 | dest VA | 행렬 idx | ≈채도 | curve_cfg | 비고 |
|---|---|---|---|---|---|---|
| 0 | **natural** | 0x40d48840 | k2 | IDENT | a060 | |
| 1 | **bright** | 0x40d48880 | k3 | 1.13 | a060 | |
| 2 | **portrait** | 0x40d488c0 | k4 | 1.03 | a060 | |
| 3 | **landscape** | 0x40d48900 | k5 | 1.19 | a060 | |
| 4 | **vibrant** | 0x40d48940 | k6 | 1.20 | a060 | |
| 5 | **radiant** | 0x40d48980 | k12 | 1.47(강) | a060 | 최고채도 ↔ radiant ✓ |
| 6 | **muted** | 0x40d489c0 | k7 | IDENT | **a07c** | 플랫 커브 ↔ muted ✓ |
| 7 | **bleachBypass** | 0x40d48a00 | k8 | IDENT | a060 | param2=특수행렬(0x4094f586) |
| 8 | **reversal** | 0x40d48a40 | k9 | 0.81 | a060 | REVERSAL 톤커브는 하류 적용 |
| 9 | **monochrome** | 0x40d48a80 | k10 | 1.06 | a060 | 흑백화는 하류 desaturate |
| 10 | **crossProcess** | 0x40d48ac0 | k11 | 0.66 | a060 | cross 변형표 하류 |
| 11 | (내부) | 0x40d48b00 | k2 | IDENT | **a07c** | 비(非)사용자 CI |
| 12 | (내부) | 0x40d48b40 | k2 | IDENT | a060 | param2 특수(0x4094f81c) |
| 13 | (내부) | 0x40d48b80 | k9 | 0.81 | **a09c** | 비사용자 CI |

커브/config 포인터 3종: `a060`=`0x40d06790`(기본), `a07c`=`0x40d067d8`, `a09c`=`0x40d067b4`.

## ✅ 슬롯↔이름 해독 (2026-12-17, Ghidra) — 필름룩 SLOT 트랙 완결

**결론: CI type enum = descriptor 배열 인덱스 = 빌더 등록 순서.** 따라서 위 표가 완전한 슬롯↔이름 매핑.
kpfilms식 룩 패치 시 **프리셋 이름 → MAT0[행렬 idx] (= `0x4094f574 + 18*idx`)** 를 패치:
natural→[2], bright→[3], portrait→[4], landscape→[5], vibrant→[6], radiant→[12], muted→[7],
bleachBypass→[8], reversal→[9], monochrome→[10], crossProcess→[11].

**4중 교차검증(가정 없이 확정):**
1. **CI 이름표 `0x40d0cbb8`** (카메라 자체 WLAN-API 이름 배열, enum 순): 0 natural · 1 bright · 2 portrait ·
   3 landscape · 4 vibrant · 5 radiant · 6 muted · 7 bleachBypass · 8 reversal · 9 monochrome ·
   10 crossProcess (11종, Flat 없음). 참조코드 `0x403ae0ec`. (KP enum과 **다름**: KP는 muted@5/radiant@8/mono@11.)
2. **descriptor 14개 = 연속 배열** `0x40d48840` stride 0x40 (빌더 리터럴 풀 `0x4088a064`~ 확인) →
   슬롯 번호 = 배열 인덱스.
3. **CI 서비스 `FUN_40224e94`가 base(0x40d48840)를 상태구조 `state[0x1e]`에 캐시** →
   하류에서 `descr = state[0x1e] + ci_type*0x40` 로 인덱싱 (리터럴-로드 지점에 `+ci*0x40`이 없던 이유).
   ∴ ci_type == 배열 인덱스 == 슬롯. (중간 remap 표 없음.)
4. **KP 대비 +2 행렬 오프셋**: enum 위치가 KP와 동일한 natural/bright/portrait/landscape/vibrant(CI 0~4)의
   K-S2 행렬 idx가 KP SLOT(0,1,2,3,4)의 정확히 **+2** (k2,k3,k4,k5,k6) — K-S2 MAT0 앞에 2개 추가 행렬이
   있어 전체가 +2 시프트. 우연 불가.
의미 정합: radiant=최고채도(1.47), muted=플랫커브(a07c).

재현: `scratchpad/`의 `citable.py`(이름표 덤프), `dumppool.py`(dest 배열), `findlit.py`(descr base 참조),
Ghidra `FindName.java`(빌더/등록자), `FindRdr2.java`(CI 서비스 `FUN_40224e94` base 캐시 확인).
K-S2 Ghidra 프로젝트 `~/ghidra_setup/proj/ks2`.

## ✅ TONE 리맵 커브 확정 + CI-develop 파이프라인 지도 (2026-12-17, Ghidra)

**`TONE = 0x4096111c` 검증 완료.** 16385엔트리(0x4001) u16 리맵 LUT, 기본값=14비트 항등 램프(0..16384).
사용처 확증: `FUN_4022d880`(tone-apply)이 `*(ushort*)(TONE + px*2)`로 픽셀값을 리맵(param_5≠0일 때).
참조 코드 `0x4022d884`(LDR r7), 리터럴 풀 슬롯 `0x4022e304`. (KP 0x40B90CAC / K-1II 0x40B346D4 대응.)

**CI-develop 파이프라인 진입점 지도** (SECT/SETS/GENERATOR/REVERSAL 추적의 실마리):
- `FUN_4022df74` — ISP 커브 버퍼 초기화(0x100/0x400 엔트리 복사), `FUN_4022d880`·`FUN_4022d914` 호출.
- `FUN_4022d880` — **tone-apply**: TONE(0x4096111c) LUT + 동반표 `0x40961054`(≈50/100엔트리)로 8비트화.
- `FUN_4022d914` — **섹터/컬러 처리**: 3×3 계수블록 `0x408fffc4`(9 i32), 커브 `0x4095c452`(u16 단조) 등.
- **리터럴 풀 `0x4022e2f8`~`0x4022e32c`**: 이 파이프라인이 쓰는 커브/표 포인터 군집 —
  `0x4096111c`(TONE), `0x40961054`, `0x408fffa4/c4/e8`·`0x4090000c/24`(3×3 계수 군집), `0x4095c390/452`(단조 커브),
  `0x40d491a0`·`0x40d0a154`(RAM 워크버퍼 추정). `who_loads.py`로 각 슬롯 로더 PC 확인.

**남은 커브 구조 — 함수레벨 추적 필요(정적 구조 스캔으로는 모호):**
- `GENERATOR`/`REVERSAL`(ARM 함수, armlite 실행 대상): CI 파라미터→256엔트리 톤커브 생성 함수.
  KP 0x4032C8DC/0x4032D7BC(0x4023xxxx/0x4032xxxx 코드역). K-S2는 CI 파라미터 처리 경로를 추적해 식별해야 함
  (armlite 호출규약: `gen(r0=0, r1=out256, r2=params{<IiiiiBxxxI: mode,s1,s2,...,0x2000})`).
- `SECT`(108 i32 섹터계수): `FUN_4022d914`의 3×3 계수군이 후보지만 `0x408fffa4` 인접역이 ASCII 문자열과 혼재 →
  108연속 i32 경계를 코드루프로 확정해야 함.
- `SETS`(RAM 블렌딩 2개, KP 0x41056928/998): 0x41xxxxxx = 이미지 밖 RAM → 초기화 코드에서만 K-S2 주소 확인 가능.
- `CROSS_TABLES`(크로스 포인터표): 미착수.

재현: `scan_tone.py`(TONE 단조스캔), `check_tone.py`(검증), `find_toneldr.py`/`who_loads.py`(로더 PC),
Ghidra `FindDev.java`/`FindDev2.java`(FUN_4022df74/d880/d914 디컴파일).

## ✅ GENERATOR / REVERSAL 톤커브 함수 확정 (2026-12-17, armlite 오라클 + 디스패치)

kpcurves가 armlite로 실행하는 **순수계산 ARM 톤커브 함수 2개의 K-S2 주소를 확정**:
- **GENERATOR = `0x4022d914`** (KP 0x4032C8DC) — 슬라이더(s1,s2)→256엔트리 u16 커브. 두 슬라이더에 모두 반응
  (Bright=(0,1)이 Natural=(0,0)과 달라짐 → 확증).
- **REVERSAL = `0x4022e96c`** (KP 0x4032D7BC) — Reversal Film 전용 커브.

**검증 2중:**
1. **armlite 오라클**: `gen(r0=0, r1=out256, r2=params{<IiiiiBxxxI:0,s1,s2,0,0,0,0x2000})`로 실행 →
   둘 다 유효한 단조상승 톤커브(0..16384) 생성. (ARM 전용 인터프리터라 Thumb/비함수는 즉시 예외 → 오탐 없음.)
   neutral(0,0): GENERATOR=[0,8616,11612,13403,14612,15532,16285,→16384], REVERSAL=[0,8983,12599,14347,...](더 대비 강함).
2. **디스패치 `FUN_4022eb04`**: `if (current_CI[+0x44] == 6) → FUN_4022e96c(REVERSAL) else → FUN_4022d914(GENERATOR)`.
   kpcurves 구조와 정확히 일치(REVERSAL_ID=6만 특수, 나머지는 GENERATOR; CROSS_ID=9는 함수 아닌 CROSS_TABLES로 처리).
   GENERATOR 호출처: `0x4022e0dc`(FUN_4022df74 내), `0x4022ec04`(디스패치). REVERSAL 호출처: `0x4022ec68`.

**⚠️ 두 개의 CI enum 주의(포트 시 중요):**
- **WLAN-API 이름표 enum**(0x40d0cbb8, 위 SLOT 표): reversal@8, muted@6, radiant@5. descriptor 배열(행렬) 인덱스.
- **develop/커브 enum**(current_CI[+0x44], KP식): **reversal=6**, cross=9, mono=11 — kpcurves PRESET와 동일.
  → **커브 측 포팅은 kpcurves의 KP preset id를 그대로 사용**(reversal=6, cross=9). 행렬 측은 이름표 enum(위 SLOT 표).
  둘은 별개 번호체계지만 **이름으로 짝지으면** 포트에 문제 없음. (SLOT 표의 채도 정합 radiant=k12최고/muted=플랫커브가
  행렬 배열=이름표 enum 가설을 지지.)

재현: `hunt_gen.py`(armlite 브루트포스 오라클, 0x40220000~0x40380000 ARM 프롤로그 5000개 중 2개 적중),
`test_gen.py`(슬라이더 반응), `find_gencaller.py`(호출처), Ghidra `FindDisp.java`(디스패치 FUN_4022eb04).

## ✅ SECT 확정 + SETS/CROSS_TABLES 후보 (2026-12-17)

**SECT = `0x409e6b04` 확정(구조 검증).** 108 i32 = 12행×9(3×3 Q13 행렬):
- row0 = BT.601 **YCbCr 변환행렬** `(77,150,29 / -43,-85,128 / 128,-107,-21)` (RGB→Y/Cb/Cr ×256).
- row1~10 = **색상(hue) 섹터 회전행렬** Q13(8192): sin값 1408→704→352→0→-352..(±9.9°~0°), row5·row10=항등.
- 참조 코드 `0x402373b8`/`0x402373bc`(hue-섹터 적용). (KP 0x40B9D358 대응.) kpfilms `<108i>` 읽기와 일치.

**SETS ≈ `0x41060000` / `0x41060070` (후보, RAM 확인 필요).** 0x41xxxxxx = 이미지 밖 RAM(정적 바이트 없음).
CI 코드(0x4024exxx~0x40252xxx)가 0x41060000~0x41062xxx RAM 구조군을 참조 — 그중 **0x70 간격** 두 구조가
KP SETS(0x41056928/998, 간격 0x70)와 일치. 단, S+4[16워드]/S+0x44[5워드]/S+0x60[tail] 접근패턴은 코드가
산재 참조라 정적 확정 못함 → **에뮬레이터/런타임 확인 필요**(RAM 주소의 본질적 한계).

**CROSS_TABLES = `0x402276bc` (후보).** 비(非)감마 리맵커브 4개를 가리키는 연속 포인터 배열
(`0x4095b390/0x40960054/0x4095a390/0x4095f054`, max 41634/44975/30326/30326) — kpcurves의 `table(n)=
CROSS_TABLES+4*n`(CROSS_RGB=(1,0,2)) 포인터배열 구조와 일치. 단 배열 base 참조 코드를 못 찾아 미확정.
대안 후보: `0x40d0a160`(22포인터, 고데이터역, KP 0x4100391C와 유사 위치, struct `0x40d0a154`가 참조).

재현: `scan_three.py`(SETS RAM리터럴·SECT·CROSS스캔), `dump_sect.py`(SECT 108 i32 구조), `find_cross.py`.

## ✅ 에뮬레이터 검증 (2026-12-17, QEMU + QMP + 커스텀 mem 트레이스 플러그인)

부팅되는 K-S2 QEMU(옵션1)로 SETS/CROSS_TABLES 후보를 라이브 검증. 방법: `sric=ok` 훅으로
StartupMode=Normal 부팅 → CameraController 행(hang) 지점에서 **QMP `pmemsave`**로 RAM 스냅샷,
그리고 **커스텀 TCG 플러그인 `libsetswatch.so`**(데이터 주소 범위 필터 → 접근 PC 로깅)로
0x41060000 영역 접근을 추적.

**확정된 사실:**
1. **Identity 매핑 검증**: phys 0x40000000 16바이트 == `ks2_main.bin[0:16]` (`44009fe5 100f0cee...`).
   ∴ 정적 VA == 라이브 주소 1:1. 지금까지의 모든 주소 분석 전제가 유효.
2. **KP SETS 주소 0x41056928 = 전부 0** → K-S2는 KP 주소를 **재사용 안 함**(가설 제거).
3. **0x41060000 = 라이브로 초기화되는 실제 소유 구조(0x100 B)**. 부팅 중 writer 식별:
   `0x40212bf4`·`0x400000c8`(0x100 전체 64워드 벌크 기록), `0x405bcf28/f30/f40`(**16바이트 레코드 단위**
   구조적 기록, 16레코드×16B). 스냅샷엔 config 워드(+0x40 `06000002 00020002`, +0x60 `0x400 0x400 0x02d4`),
   바이트 테이블(+0x70~), 0xff 버퍼(4KB), 행렬계수(0x41062900 `031a ffde ffd7`=794/-34/-41), 게인(`0x0100`=Q8 1.0).

**⚠️ 에뮬레이터 천장(정직한 결론):**
- **SETS 정확 매핑은 이 에뮬레이터로 확정 불가.** kpfilms SETS 접근(S+4[16워드]/S+0x44[5워드]/S+0x60[tail])은
  **develop(현상) 파이프라인**에서만 실행되는데, 에뮬레이터는 그 전(카메라 init: `mwusb_initialize` 실패/AF
  `M100 is not connected`)에서 멈춰 현상에 도달 못 함. 트레이스에 잡힌 read는 off 0x40/0x70 각 1회뿐(kpfilms식
  16워드/5워드 스윕 아님). 또한 writer가 "16B 레코드 배열"로 쓰므로 **"0x70 간격 동일구조 2개" 가설은 약화**.
  → 0x41060000은 실존 RAM 구조지만 SETS 정체는 미증명. 확정하려면 (a) 하드웨어 모델링으로 현상 도달(큰 작업,
  옵션1의 기존 천장) 또는 (b) 라이브 RAM 스냅샷 + 함수단위 에뮬레이션(develop 함수 직접 호출)이 필요.

**CROSS_TABLES 정적 재검(병행):**
- **후보 0x402276bc 기각**: 32비트 리터럴 참조도, ARM/Thumb MOVW+MOVT 조립도 이미지 전체에 **전무** → 포인터로
  로드되는 곳이 없음 = 참조되는 배열 base 아님(우연히 인접한 커브 포인터 4개였음).
- **CI-develop 마스터 리터럴 풀 0x4022e2f8~0x4022e32c** 확인(develop 파이프라인이 쓰는 모든 구조):
  `0x40aee354, 0x40d491a0, 0x1869f(=99999), 0x4096111c(TONE), 0x40961054(TONE동반), 0x408fffc4(3x3),
  0x4095c452(커브), 0x408fffe8, 0x4090000c, 0x40d0a154, 0x40900024, 0x4095c390, 0x408fffa4, 0x40b169ec`.
  여기 4-커브 cross 테이블 없음 → CROSS_TABLES는 cross 전용 분기에 있고 **여전히 미확정**(현상 천장 동일).
- **뜻밖의 수확 — 커브 families 표 = `0x40d0a154`(헤더)/`0x40d0a160`(뱅크)**. 풀 슬롯 0x4022e31c가 로드.
  헤더[+0/4/8]=서브뱅크 포인터(0x40d0a160/174/188), 이후 **22개 톤커브 포인터**(0x4095c454·ca54·d054…,
  전부 단조상승 커브: bank0=[0,676,1475,2370,…]). K-1II `0x41208AFC` 대응 항목.

재현: `ks2-snap.sh`/`ks2-mon.sh`(QMP pmemsave 스냅샷), `mon_dump.py`(덤프+분석), `setswatch.c`(mem범위
트레이스 플러그인, `ninja`/gcc 빌드), `ks2-trace.sh`+`trace_sum.py`(접근 PC 집계). WSL `~/ks2port/`.

**추가 정적 증거 — SETS 후보 강화(포인터표 스캔):** 이미지에서 0x4106xxxx를 포인터로 로드하는 리터럴 67개를
스캔한 결과, CI 함수 `0x4024eb8c`(와 `0x40027ca0`)가 **base 시퀀스** `0x41060000, 0x41060040, 0x41060070,
0x41060130, 0x41060150, 0x41061120, 0x410620f0…`를 순차 로드. **0x41060000·0x41060070이 정확히 0x70 간격**
두 base로 함께 로드됨 → KP SETS(0x41056928/998, 간격 0x70)와 일치해 **"0x70 2구조" 가설을 (약화가 아니라)
강화**. 단 kpfilms식 필드접근(S+4/+0x44/+0x60)과 TAIL 포인터(KP 0x40B9D650대)는 포인터를 받는 별개 develop
함수에 있어, −noanalysis 상태의 프롤로그 역탐색으론 함수 복원 실패 → **완전 확정은 전체 재분석+데이터플로우
또는 하드웨어 현상 도달 필요**(여전히 천장). 생성기는 SETS를 gate 처리해 이 공백 없이 동작.

**"남은 구조" 정리:** 감마 gains·커브 families 표는 **어떤 생성 도구(kpfilms/kpsets/kplut/kpcurves)도 참조하지
않음** → 룩 생성에 불필요(참조용 항목). CROSS_TABLES도 핵심 세트 미사용. 따라서 생성에 필요하면서 미확정인
구조는 없음(SETS는 선택적 블렌딩이라 gate). 재현: `scratchpad/`의 포인터표 스캔, `FindSets3.java`.

## ✅ 생성 파이프라인 (2026-12-17) — `ks2curves.py` + `ks2films.py`

KPx `kpcurves.py`/`kpfilms.py`를 **확정된 K-S2 주소로 포팅**해 룩 카드 파일을 생성. 펌웨어 측 전체 경로 검증 완료.

- **`research/tools/ks2curves.py`**: GENERATOR(0x4022d914)/REVERSAL(0x4022e96c)을 armlite로 실행해
  프리셋별 톤커브 추출. **커브 측은 KP develop-enum id를 그대로 사용**(SLIDERS 동일). 검증: `ks2_main.bin`으로
  11개 프리셋 커브 전부 생성(단조상승; Bright≠Natural, Muted 리프트, Reversal S커브, Bleach 크러시 확인).
  CROSS_TABLES 미확정이지만 **핵심 film 세트는 cross 톤커브를 안 씀**(Cross는 Adobe 3D LUT 경로) → 블로커 아님.
- **`research/tools/ks2films.py`**: MAT0/SECT/TONE 확정주소 + K-S2 SLOT/PRESET로 LOOK.BIN·Pnn.LK·Pnn.TN·
  STOCK.*·FILMS.TXT 생성. **K-S2 SLOT**(develop-id→MAT0 idx, 이름으로 짝): natural→2 bright→3 portrait→4
  landscape→5 vibrant→6 muted→7 reversal→9 bleachBypass→8 radiant→12 cross→11 mono→10 (Flat 없음→제외).
- **검증(filmpack 없이)**: Monochrome 톤테이블(P11.TN 32770B=16385 u16) + STOCK.LK/STOCK.TN + LOOK.BIN +
  FILMS.TXT 생성 성공. **STOCK.LK 첫 워드가 0x409e6b04=77, 150, 29, -43** = 확정 SECT row0(BT.601 YCbCr)과
  바이트 일치 → SECT 주소/KLK1 포맷 정확. Mono 커브는 전형적 흑백 인화(섀도 크러시+하이라이트 롤오프).
- **전체 film 세트 — ✅ 생성·검증 완료(2026-12-18)**: `sigma-dp2m-cfw`(shaunsingh, MIT)의 `data/filmpack.bin`
  (2664536B, magic `D2MP`, 모델무관 — KP 빌드와 동일)만으로 `python3 ks2films.py OUT --pack filmpack.bin
  --main ks2_main.bin` 실행 → **7개 film(P01/02/03/05/06/07/08) + Monochrome(P11)** 생성.
  - **cargo/fp 덤프 불필요 확정**: ks2films는 행렬(`cm`)·톤 LUT를 filmpack recipe 레코드에서 직접 읽음(fp/BF
    프로파일은 build_looks의 별도 kpsets 경로일 뿐). **filmpack.bin 단독으로 충분.**
  - 매핑: Bright→Gold 200, Portrait→Portra 400, Landscape→Velvia 100, Muted→Pro 400H, Reversal→Kodachrome 64,
    BleachBypass→Vision3 500T/2383, Radiant→Ektar 100, Mono→Tri-X 400 인화.
  - 검증 통과: 8개 Pnn.TN 모두 monotone·max≤16383(14bit)·32770B; 8개 Pnn.LK 모두 108 SECT 쓰기 in-range;
    LOOK.BIN 33 matrix 쓰기 전부 MAT0 윈도우 내; STOCK.TN==펌웨어 TONE 바이트일치; STOCK.LK row0=BT.601.
  - 출력물은 `research/ks2-looks/KPHB/`에 durable 보관(**gitignore, 커밋 안 함** — 저작권 파생물).
- **SETS 블렌딩은 gate 처리**: 기본은 matrix+tone+SECT만(SECT 확정). SETS 쓰기는 `--sets BASE1,BASE2`로만
  (후보 0x41060000, **미검증** — 에뮬 천장). TAIL 포인터도 K-S2 미확정이라 `--sets` 없이는 안전하게 생략.
  생성된 룩 파일은 **레포에 커밋 안 함**(상위 정책 동일: 저작권 파생물).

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
