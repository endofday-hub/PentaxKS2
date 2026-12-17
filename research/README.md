# KPx → Pentax K-S2 이식 연구 (상태 인덱스)

[t6n55-bot/KPx](https://github.com/t6n55-bot/KPx)(Pentax KP fw 1.31 전용)를 **Pentax K-S2 fw 1.20**
(`fwdc225b.bin`)에 이식. K-S2는 KP와 같은 PRIME IV(Milbeaut, 내부명 KB551, 듀얼 Cortex-A9)라 KP 디컴프레서로
동일하게 풀림(16MB 메인 이미지 @RAM `0x40000000`).

## 한 줄 결론
**정적 RE로 안전하게 도달 가능한 모든 것은 완료.** 언락 2요소 확정, 에뮬레이터 부팅, 필름룩 전 구조 + 생성
파이프라인 완성·펌웨어측 검증, 런처 메커니즘·앵커 전부 매핑. 남은 것은 **모두 실기(또는 더 깊은 HW 모델링)가
있어야** 검증·완결 가능 — 이 환경의 천장.

## 문서
| 파일 | 내용 | 상태 |
|---|---|---|
| [FINDINGS.md](FINDINGS.md) | 전체 분석 + 언락 2요소 + 에뮬레이터 언락 시도 | ✅ 정적 확정 / ⏳ 실기 미검증 |
| [PORT-EMULATOR.md](PORT-EMULATOR.md) | pentax-rom + QEMU 포크에 K-S2 추가 | ✅ 부팅(4 fix) / ⛔ HW 모델링 천장 |
| [FILM-LOOKS.md](FILM-LOOKS.md) | kpfilms/kpcurves 필름룩 포팅 + 생성 파이프라인 | ✅ 전 구조 해결·생성 검증 |
| [LOADER-PORT.md](LOADER-PORT.md) | 런처(LOADER/AGENT/MENU/PATCHER) 포팅 앵커 | ✅ 메커니즘·앵커 매핑 / ⏸ 재작성 보류 |

## 트랙별 상태

### 1) 개발자모드 언락 — ✅ 정적 확정 / ⏳ 실기 미검증
- 트리거 파일명 **`00077860.551`** (모델ID 77860 @0x401fff14, 프로젝트 551 @0x401fff10), `%08ld.%03ld`.
- **DEVELOP.MOD 키 = KP와 동일** `07 01 2c 1f 10 03 1e 16 05 2d` (검증함수 `0x4077fcc4`, memcmp len 10).
- 산출물: `ks2-unlock-once/` (진입), `ks2-undo-unlock/` (되돌리기).
- 에뮬레이터 시도: door-gate·ModeSet 경로 도달·파일 인식 OK, 단 SRIC 부팅 실패 → `StartupMode` 강제 Normal 후에도
  CameraController에서 정지(HW 천장). **실기 검증은 미완** — NAND 디버그 플래그를 쓰므로(undo 가능) 신중히.

### 2) 에뮬레이터(pentax-rom + hcarvalhoalves/qemu) — ✅ 부팅 / ⛔ HW 천장
- 4개 수정으로 K-S2 fw 부팅(양 코어 start, NAND mount, GuiApp 전환). 패치 `patches/`.
- `k1hle sric=ok` 훅으로 `StartupMode: Normal` 강제 가능하나, 이후 `mwusb_initialize`/AF `M100` 미연결로 정지 →
  **develop(이미지처리) 파이프라인에 영원히 도달 못함**. 이게 필름룩 SETS·CROSS, 런처 라이브 검증의 공통 천장.

### 3) 필름룩 — ✅ 전 구조 해결 + 생성 파이프라인 완성·검증
- 전 kpfilms/kpcurves 구조 K-S2 주소 확정: `MAT0 0x4094f574`, `SECT 0x409e6b04`, `TONE 0x4096111c`,
  `GENERATOR 0x4022d914`, `REVERSAL 0x4022e96c`, descriptor `0x40d48840`, CI name table `0x40d0cbb8`.
- **SLOT(프리셋→행렬) 해결**, 커브 디스패치·두 CI enum 정리. 상세 [FILM-LOOKS.md](FILM-LOOKS.md).
- **생성 파이프라인 `tools/ks2curves.py` + `ks2films.py`** (KP kpcurves/kpfilms의 K-S2 포트) — LOOK.BIN/Pnn.LK/
  Pnn.TN/STOCK.*/FILMS.TXT 생성, **펌웨어측 검증 완료**(Monochrome 톤테이블 + STOCK.LK SECT row0=BT.601 바이트일치).
- 남은 것: SETS(RAM 후보 `0x41060000`)/CROSS는 develop 천장으로 미확정(코어 세트엔 불요). **전체 7필름 세트는
  사용자의 `sigma-dp2m-cfw/data/filmpack.bin` 필요**. 생성 결과물 검증은 실기/에뮬 필요(동일 천장).
- 생성된 룩 파일은 **git 커밋 금지**(펌웨어 파생물, 저작권).

### 4) 런처 포팅 — ✅ 앵커·메커니즘 매핑 / ⏸ 바이너리 재작성 보류
- **런치 메커니즘 완전 해독**: 카드 `startup.ttl`(TTL 매크로 `sendln`/`mpause`)이 디버그 셸에 `SYS_rcftb`(적재)/
  `SYS_rcf`(심볼 등록) 명령을 흘려 LOADER.BIN을 RAM 적재 후 점프(`kphb_go`). 디스패처 `FUN_404368e0`.
- **업스트림 확인(2026-12-18)**: `t6n55-bot/KPx`엔 **로더 소스 없음** — 컴파일된 KP ARM 바이너리(LOADER.BIN 12KB,
  AGENT/MENU/PATCHER.KPH)만 배포. K-S2 셸엔 `sendln`/`mpause`+`MED_*` 파일I/O+`SYS_reg`는 있으나 KP의
  `SYS_rcftb/rcf/mm`은 정적 부재 → 글루도 재구성 필요.
- **⏸ 보류 이유**: 포팅 = 소스 없는 100KB+ KP 기계어를 디스어셈블→K-S2 주소 재작성 + **실기 검증(브릭 위험)**.
  이 환경에서 안전히 할 수 있는 앵커 RE는 끝났고, 실제 재작성은 실기 확보 시점에 명시적으로 착수.

## 산출물
- `ks2-unlock-once/`, `ks2-undo-unlock/` — 언락/되돌리기 파일
- `tools/` — 재현 스크립트 + KPx 원본 도구 + **K-S2 생성기 `ks2curves.py`/`ks2films.py`** + `ks2-loader/`(앵커 RE)
- `patches/`, `qemu-fork/` — QEMU K-S2 머신 + 부팅 수정
- `ks2_main.bin` — 디컴프레스된 K-S2 메인 이미지 16MB **(펌웨어 파생물, git 커밋 금지)**

## 실기 확보 시 다음 단계 (우선순위)
1. **언락 실기 검증** — `00077860.551`+`DEVELOP.MOD`로 개발자모드 진입 확인(에뮬 우선 불가 → 실기).
2. **필름룩 적용 검증** — 생성한 Pnn.LK/TN을 카드로 올려 CI 프리셋에 룩 반영 확인. 전체 세트는 filmpack.bin 필요.
3. **런처 재작성** — KP 바이너리 디스어셈블 → K-S2 주소 재배치(글루는 `MED_*`+`SYS_reg`로), 단계적 실기 검증.
   가장 크고 위험한 작업. 필요 미지 주소: K-S2 L2-clean 함수(`kphb_l2` 등가).

## 환경 제약
Windows 호스트 + WSL2(Ubuntu). QEMU 포크·Ghidra·capstone 사용. 이 환경의 천장은 **실기 부재**와 에뮬레이터의
**HW 미모델링**(SRIC/AF → develop 파이프라인 미도달) — 펌웨어 로직이 아니라 하드웨어.
