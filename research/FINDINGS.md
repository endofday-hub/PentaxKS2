# KPx → Pentax K-S2 이식 분석

대상: Pentax K-S2, 펌웨어 **v1.20** (`fwdc225b.bin`, 18,880,016 B).
원본: [t6n55-bot/KPx](https://github.com/t6n55-bot/KPx) (KP 1.31 전용), 기반 프로젝트
[sinu0/pentax-kp-fw](https://github.com/sinu0/pentax-kp-fw), [hcarvalhoalves/pentax-rom](https://github.com/hcarvalhoalves/pentax-rom).

## 요약 판정: **이식 가능**. 단, "파일 교체"가 아니라 "K-S2용 리버스 엔지니어링"이 필요.
Ricoh가 KP(PRIME IV)와 K-S2(PRIME MII)에서 같은 Milbeaut/REALOS 코드베이스를 재사용 →
언락 메커니즘은 **사실상 동일**, 룩 생성은 **방법 재사용**, 하지만 로더/런처 바이너리는 **주소 재매핑 필요**.

## 펌웨어 구조
- 업데이트 파일 컨테이너 + LZ77 압축이 KP와 동일 → KPx의 `kpsets.decompress()` 그대로 동작.
- 메인(DC/GUI 이미징 코어) 이미지: **16 MiB**, RAM **0x40000000–0x41000000**. (`research/ks2_main.bin`)
  - 파일 오프셋 == RAM − 0x40000000.
- 헤더 0x00: `"PENTAX K-S2"`, 0x1fff00 부근 식별 블록 존재.

## 언락(개발자 모드) — 두 요소 모두 복원·확정

### 1. 트리거 파일명 = `00077860.551`
- 생성식 `C:\%08ld.%03ld` (파일오프셋 0x60cc78). 인자는 식별 블록의 두 워드:
  - `*0x401fff14` = **77860** (모델 ID, `%08ld` → `00077860`)
  - `*0x401fff10` = **551** (프로젝트, `%03ld` → `551`)
  - 두 값은 raw 업데이트 파일 헤더 0x1c(77860)/0x18(551)와 일치 → 교차검증됨.
- KP 대조: `*0x412fff14`=78380, `*0x412fff10`=581 → `00078380.581` (KPx 실증값과 일치).
- 파일 내용은 모드셋 토큰. K-S2에 토큰 전부 존재(파일오프셋 0x60c120~):
  `SCRIPT_EN_MODE EN/DIS`, `DEBUG_MODE EN/DIS`, `CFDOOR_OPEN`, `WRITE_CF_VNDR`,
  `USR_DAT_CLEAR`, `INFORMATION`, `OPEN_DEBUG_MENU`, `SW_DEBUG_MENU` … → KPx `.581` 내용 그대로 사용.

### 2. DEVELOP.MOD 키 = KP와 **바이트 동일**
- 검증 함수 **`0x4077fcc4`** (KP `FUN_408ce7bc`의 K-S2 대응):
  ```
  push {r4,r5,r6,lr}
  ldr  r1, =0x408c61bc      ; KeyA
  add  r0, r0, #4           ; 파일 10바이트
  mov  r2, #0xa             ; len=10
  blx  0x4020f4d0           ; memcmp → 일치 시 r0=1
  ...
  ldr  r1, =0x408c61c6      ; KeyB
  mov  r2, #0xa
  blx  0x4020f4d0           ; 일치 시 r0=2
  strb r0, [r4, #0xe]       ; 결과 obj+0xe  (KP와 동일 오프셋)
  ```
- Key A @ `0x408c61bc`: `07 01 2c 1f 10 03 1e 16 05 2d`  ← KP Key A와 동일
- Key B @ `0x408c61c6`: `07 1a 02 0a 19 18 1b 1c 05 11`  ← KP Key B와 동일
- → KPx의 기존 `DEVELOP.MOD`(Key A) 그대로 통과.

### 생성 산출물
- `research/ks2-unlock-once/`  : `00077860.551`(EN 토큰) + `DEVELOP.MOD`(Key A)
- `research/ks2-undo-unlock/`  : `00077860.551`(DIS 토큰) + `DEVELOP.MOD`
- 부팅 절차(카드 도어 연 채 콜드 배터리 삽입)는 KP와 동일할 것으로 추정(미검증).

## 필름 룩 — 방법 재사용 가능
- Custom Image 색 행렬 테이블 발견: RAM **0x4094f574**, 엔트리 18바이트 간격,
  Q2.13 3×3(각 행 합=8192), 13 슬롯(일부 단위행렬) → KP `MAT0` 구조와 동일 형식.
- K-S2 Custom Image는 11종(KP의 Flat 없음) → preset→슬롯 매핑 재작성 필요.
- `tools/*.py`(kpfilms/kpsets/kplut) 추출 파이프라인은 주소만 K-S2용으로 바꾸면 재사용 가능.

## 아직 필요한 작업 (큰 덩어리)
1. **로더/런처 재포팅** — `LOADER.BIN`, `AGENT.KPH`, `MENU.KPH`, `PATCHER.KPH`는 KP 1.31
   주소에 컴파일된 ARM 코드(OSD 그리기, 키 입력, JPEG 파이프라인 후킹, 런타임 행렬 위치).
   K-S2 주소로 전부 재매핑 = 사실상 sinu0/pentax-kp-fw 로더의 K-S2 재포팅.
2. **디버그 셸 명령 주소** — `startup.ttl`의 `SYS_rcftb` 로드 대상, `kphb_l2`(KP 0x403124a0),
   `kphb_go`(0x48f00000) 등 K-S2 값 확인.
3. **TEST MODE/PATCHER 모드** — KP 전용 패치 주소 대부분 폐기 후 재탐색.
4. **부팅 트릭 실기 검증** — K-S2에서 도어-오픈 콜드부트 진입 경로 확인.

## 위험
- 언락은 디버그 플래그를 **카메라 내부 NAND(CAMERA_MODE)에 저장**. undo로 해제 가능하나 영구적 상태 변경.
- 로더는 RAM 전용이나, 잘못된 주소 호출 시 KP에서도 멈춤(배터리 분리) 사례 있음. 미검증 기종은 위험 더 큼.

## 재현 도구 (`research/tools/`)
- `scan.py` 문자열/스트림, `mats.py` 색행렬 탐색, `findkey.py` 키 포인터쌍, `keyfn.py`/키 검증함수
  디스어셈블, `base.py`/`fmtref.py` RAM 베이스·포맷참조. KPx 원본 `tools/*.py` 동봉.
