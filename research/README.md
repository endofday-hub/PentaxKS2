# KPx → Pentax K-S2 이식 연구 (핸드오프)

[t6n55-bot/KPx](https://github.com/t6n55-bot/KPx)(Pentax KP fw 1.31 전용)를 **Pentax K-S2 fw 1.20**
(`fwdc225b.bin`)에 이식 가능한지 분석하고, 가능한 정적 작업을 수행한 기록.

## 한 줄 결론
**이식 가능.** K-S2는 구조적으로 KP와 같은 PRIME IV(Milbeaut M-7M / 내부명 KB551, 듀얼 Cortex-A9).
언락 메커니즘은 사실상 동일(파일명·키 확정), 에뮬레이터·필름룩은 토대까지 정적 확정.
남은 마무리는 모두 **빌드/디컴파일/실기 환경**이 있어야 진행 가능.

## 문서
| 파일 | 내용 | 상태 |
|---|---|---|
| [FINDINGS.md](FINDINGS.md) | 전체 분석 + 언락 2요소 | ✅ 정적 확정 |
| [PORT-EMULATOR.md](PORT-EMULATOR.md) | pentax-rom 에뮬레이터에 K-S2 추가 | ✅ 스켈레톤+패치 |
| [FILM-LOOKS.md](FILM-LOOKS.md) | kpfilms 필름룩 포팅 | ✅ 행렬영역 검증 / ⛔ SLOT |

## 산출물
- `ks2-unlock-once/` — K-S2 개발자모드 진입 파일: **`00077860.551`** + `DEVELOP.MOD`
- `ks2-undo-unlock/` — 되돌리기 파일
- `patches/pentax-rom-ks2-tooling.patch` — detect.py + 런처 (K-S2 인식, `git apply` OK)
- `patches/qemu-ks2-machine.patch` — `pentax-ks2` QEMU 머신 스켈레톤 (`git apply` OK)
- `qemu-fork/` — 참고용 QEMU 포크 소스(머신 정의) + 작성한 `ks2.c`
- `tools/` — 재현 스크립트 + KPx 원본 도구
- `ks2_main.bin` — 디컴프레스된 K-S2 메인 이미지 16MB **(펌웨어 파생물, git 커밋 금지)**

## 정적으로 확정한 핵심 값
- 언락 트리거 파일명: **`00077860.551`** (모델ID 77860 @0x401fff14, 프로젝트 551 @0x401fff10)
- DEVELOP.MOD 키: KP와 **동일** `07 01 2c 1f 10 03 1e 16 05 2d` (검증함수 `0x4077fcc4`)
- 머신 메모리맵: Image B 리셋 `0x40200000`, 공유섹션 `0x41000000`/release `0x410FFFF0`, image_len `0x1000000`
- 필름 룩 행렬영역: `0x4094f574` (AdobeRGB 앵커 `0x4094f882`로 검증)

## 다음에 해야 할 일 (우선순위)
1. **언락 실기/에뮬레이터 검증** — `00077860.551`+`DEVELOP.MOD`로 개발자모드 진입 확인.
   ⚠️ 실기는 NAND에 디버그 플래그를 씀(undo 가능하나 영구). 가능하면 에뮬레이터 먼저.
2. **빌드 환경(WSL/Linux/macOS)** — QEMU 포크 빌드 → `pentax-ks2` 머신으로 부팅,
   `ks2_mcu` 등 하드웨어 테이블을 부팅-에러 루프로 교정. (PORT-EMULATOR.md 런북)
3. **K-S2 Ghidra 디컴파일** — 필름룩 SLOT 매핑(CI type→행렬)과 로더 재포팅 주소 확보.
4. **로더 재포팅** — LOADER.BIN/AGENT/MENU/PATCHER.KPH를 K-S2 주소로 (가장 큰 작업).

## 환경 제약 (이 분석 환경)
Windows, C 툴체인/ninja/meson/glib 없음, WSL 미설치, K-S2 디컴파일 없음 →
빌드·에뮬레이터·디컴파일 불가. 정적 분석(디스어셈블·패턴·앵커)만 수행함.
