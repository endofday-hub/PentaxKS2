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
- 부팅 절차(카드 도어 연 채 콜드 배터리 삽입)는 KP와 동일 — 에뮬레이터에서 **경로 도달 확인**(아래).

## 에뮬레이터 언락 검증 (2026-12-16, pentax-ks2 QEMU)

`door-open=on` + 카드 루트에 `00077860.551`(SCRIPT_EN_MODE/DEBUG_MODE EN) + `DEVELOP.MOD`(Key A)로 부팅.
증거: `research/ks2-unlock-attempt-console.txt`.

**확인됨:**
- door-open 경로가 **ModeSetOperation 태스크까지 도달**(`[ModeSetO]` 로그) — 언락 서브시스템 진입.
- 언락 두 파일이 카드 루트에 **정확한 8.3 이름으로 존재·인식**됨(파일 없음 셧다운 아님).
- DEVELOP.MOD = 10바이트 Key A, 모드셋 파일명 `00077860.551` = 런타임 파일명과 일치.

**블로커 — 최종 확인 불가:**
- 카메라가 `StartupMode : **DspOnly**`에 갇힘(정상 KP는 `Normal`). 원인: SRIC(SAMBA-Z 손떨림보정 IC)
  부팅 실패 — `SRIC Boot Start` → `BOOT COM ERROR: OutCmd:f5` → `SAMBA-Z BOOT NG` → `SRIC Handshake NG`
  → 스케줄러가 결과코드 `0x11003(NG)` 수신 → DspOnly (EMULATION.md 432/433/1627/1676).
  K-S2의 SRIC 부팅 프로토콜/펌웨어(`A:\KB551s.bin` 추정)가 KP와 달라 io.c의 SRIC 모델이 못 맞춤.
- **DspOnly가 StartProductMode 도어-게이트를 우회**: 정상이면 (파일 통과)→Development Menu / (파일 실패·없음)→
  `TriggerShutDown(3)`+`Good-bye`인데, DspOnly에선 둘 다 안 일어나고 그냥 진행.
  **증명:** 빈 카드 + door-open에서도 셧다운 없음(정상 KP는 셧다운). 즉 `[ModeSetO] File is Invalid`는
  부수적 로그이지 언락 게이트가 아님.

**다음(언락 완료용): SRIC → Normal 강제.** 포크 히스토리의 (제거된) `k1hle` "job 2: SRIC 결과 `0x11002(OK)`
강제" 훅을 K-S2용으로 재구현 — KP 스타트업 리스너 `0x404e0088` 대응 K-S2 주소를 찾아 `0x11002` 주입하면
SRIC 전체 모델링 없이 StartupMode가 Normal이 되어 ProductMode/메뉴/언락 경로가 활성화됨.
대안: K-S2 SRIC 부팅 프로토콜(`OutCmd:f5` 등)을 io.c에 실제 모델링.

### SRIC-바이패스 훅 주소 조사 (2026-12-16) — 디컴파일 필요로 결론
`ks2_main.bin`(decompressed, flat VA=offset+0x40000000)에서 찾은 관련 심볼(디컴파일 출발점):
- 문자열 테이블(image B rodata, **ADR 참조**라 32비트 포인터 xref 없음):
  `StartupMode` 포맷 `0x403fe4c4`~`0x403fe524`, `Normal` `0x403fe51a`, `DspOnly` `0x403fe532`,
  `SRIC Handshake` `0x403fe53c`.
- 코드 영역 문자열: `SRIC Boot` `0x4026b0fc/0x4026b120`, `SAMBA-Z BOOT` `0x4029ab60`,
  `BOOT COM ERROR` `0x40b19aa4/0x40b19ae8`. io.c 대응 서비스: SricBoot `FUN_402672b8`,
  SricHandshake `FUN_402777d8`(KP/K1II 주소; K-S2 대응은 위 문자열 ADR 참조 함수).
- 이벤트 상수 `0x11002`(OK)는 리터럴 풀 워드로 존재하나(`0x408da236` 등) **코드 인접 풀 아님**(데이터).
  `0x11003`(NG)은 워드로 없음(`0x11002+1`/`ORR` 또는 MOVW 생성 추정; MOVW `#0x1002/#0x1003` 스캔도 0건).
- **결론:** 스타트업 리스너(KP `0x404e0088` 대응)·SRIC-결과 분기를 디컴파일러 없이 특정 못함. 문자열이
  ADR 참조라 정적 xref가 막히고, 이벤트 상수가 런타임 생성이라 상수 스캔도 안 통함.
  **→ K-S2 Ghidra 디컴파일이 선행돼야** (a) 스타트업 리스너 주소로 `k1hle` 훅을 달거나 (b) SRIC 부팅
  프로토콜을 io.c에 모델링할 수 있음. 이는 원래 핸드오프의 "K-S2 디컴파일 생성" 항목과 동일한 enabler.

### Ghidra 디컴파일 돌파 + StartupMode 강제 Normal (2026-12-16)
Ghidra 12.2 + Temurin JDK 25 headless를 WSL에 설치(`~/ghidra_setup`), `ks2_main.bin`을
ARM:LE:32:Cortex / base 0x40000000로 분석(~10분). **StartupMode 결정 로직을 완전 해독:**
- **`FUN_403fe268`(ARM) = StartupMode 결정자** ([Schedule]). `r0 = FUN_40434688(...)`(SRIC 서브결정,
  0..3) 값으로 분기, 각 StartupMode 문자열을 `add r2,pc,#imm`(ADR)로 로드 → `FUN_405bd54c(1,0,str)`
  로그. **매핑 확정: 0→Normal(0x403fe314, full SRIC init), 1→HighSpeed, 2→USB, 3→DspOnly, ≥4→Unknown.**
  (문자열이 ADR 참조라 Ghidra 디컴파일러가 r2 인자를 놓쳐 DspOnly만 보였음 — capstone ARM 디스어셈블로 확정.)
- **`FUN_40434688`(SRIC 서브결정)**: `param_3`(= ScheduleObj+0x44)의 첫 두 바이트 `[0]`,`[1]`가 둘 다
  non-zero라야 진행, 아니면 `return 3`=DspOnly. 즉 이 두 바이트가 SRIC-OK 플래그. SRIC 부팅 실패→0→DspOnly.

**작동하는 훅 구현(`k1hle` sric=ok, ks2 전용):** `FUN_40434688`(0x40434688) 진입에서 return 0 +
부작용 저장(`*(param_1+0x20)=0`) 강제 → caller가 StartupMode를 Normal로 로그. 포크 플러그인 API의
`qemu_plugin_write_register`/`write_memory_vaddr`/`set_pc` 사용(APO 훅과 동일 early-return 패턴).
실증: 같은 훅으로 DspOnly→(return 2)USB→(return 0)**Normal** 전환 확인.

**결과(`research/ks2-sric-normal-console.txt`):** `StartupMode : Normal` 달성 + DspOnly보다 **더 깊이**
부팅(AppSwitcher/CameraController 진입, `Scheduler Poll BackEnd Finish`). **새 벽:** Normal 앱-초기화가
`M100 is not connected`(AF 센서)·`mwusb_initialize` 실패 후 `[CameraCo]`에서 **정지**(540s 동안 추가 출력 0).
즉 Normal 경로는 미모델링 하드웨어(SRIC 프레임·AF M100·USB)의 응답을 기다림 — DspOnly는 이를 건너뛰어
최소 GuiApp까지 가지만 door-gate를 건너뛰고, Normal은 door-gate를 돌리려다 그 전에 하드웨어 대기로 멈춤.
**판정:** 언락 **파일·door-gate 경로는 정확**하고 StartupMode도 강제 가능 — 에뮬레이터 완전 검증의 남은
천장은 **펌웨어 로직이 아니라 하드웨어 모델링**(io.c SRIC 프레임 프로토콜 + AF). 실하드웨어 언락엔 이 에뮬
작업 불필요(검증 도구 한계일 뿐). 다음 선택: (a) io.c에 SRIC 프레임/AF 응답 모델링(큰 작업)으로 Normal
완전 부팅, (b) 여기서 멈추고 실하드웨어 검증에 맡김, (c) 필름룩 SLOT 트랙으로 전환.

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
