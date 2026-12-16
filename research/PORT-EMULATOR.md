# K-S2를 pentax-rom 에뮬레이터에 추가하기 (언락 경로 검증용)

목표: KP용 PRIME IV QEMU 머신을 바탕으로 `pentax-ks2` 머신을 만들어, 실기 없이
개발자 모드 언락(`00077860.551` + `DEVELOP.MOD`) 진입 경로를 검증한다.

## 좋은 소식: K-S2는 구조적으로 PRIME IV
- `detect.py`가 K-S2(`fwdc225b.bin`)를 **이미 `prime-iv`로 분류**(헤더 `PENTAX `, 프로젝트 번호 `+0x18`=0x227=551).
- 내부 프로젝트명 **KB551** (`C:\KB551DCR.BIN`/`KB551CCR.BIN`/`KB551.BIN`, 빌드경로 `D:/dev/KR712/KB551DC/System/M7M/...`).
- SoC = Milbeaut **M-7M**(PRIME IV 계열), 듀얼 Cortex-A9 호환 → QEMU `cortex-a9` 그대로.
- 부트 컨테이너·LZ77 압축·NAND 업데이트 포맷이 KP와 동일.

## 정적으로 확정한 K-S2 머신 메모리 맵
| 항목 | K-S2 | KP (참고) | K-1 II (참고) |
|---|---|---|---|
| Image A (CpuCore) 로드 | 0x40000000, 2 MB | 0x40000000, 3 MB | 0x40000000, 2 MB |
| Image A 트레일러(HOKK…) | 0x401fff00 | - | 0x401fffEE0 |
| **Image B(DspCore) 리셋 벡터** | **0x40200000** | 0x40300000 | 0x40200000 |
| 전체 이미지 끝 | 0x41000000 (16 MB) | ~0x41300000 | 0x41600000 |
| **코어 간 공유 섹션 base** | **0x41000000** | 0x41300000 | 0x41600000 |
| **release word** | **0x410FFFF0** | 0x413FFFF0 | 0x416FFFF0 |

(근거: Image A/B의 "System is started"·"MAIN TASK"·REALOS 배너 위치, 트레일러,
release word 상수 참조. `research/tools/`의 스캔으로 재현 가능.)

## 식별/파일명 상수 (언락 트리거)
- Image A 트레일러(0x401fff00)에 `*+0x14`=77860(모델 ID), `*+0x10`=551(프로젝트).
- 트리거 파일명 = `%08ld.%03ld` = **`00077860.551`** (상세 `FINDINGS.md`).

## 포팅 터치포인트
| # | 파일/구성요소 | 작업 | 상태 |
|---|---|---|---|
| 1 | `detect.py` | `PRIME_IV_BODIES`에 `0x227:"K-S2"` 추가 | ✅ 완료·테스트됨 |
| 2 | `prime-iv/emulator/launch-prime-iv.sh` | `00000227 → BODY=ks2, MACH=pentax-ks2` 라우팅 | ✅ 완료 |
| 3 | QEMU 포크 `hw/arm/pentax/ks2.c` (+meson) | `kp.c` 복제, `.entry=0x40200000`·`.image_len=0x1000000`, 머신명 `pentax-ks2` | ✅ 스켈레톤 작성·`git apply` 검증 (하드웨어 테이블은 KP placeholder) |
| 4 | k1hle 플러그인 `model=ks2` | 기종별 주소(first-boot 플래그, 키 매트릭스 주입 등) K-S2 값으로 | ⏳ RE+빌드 필요 |
| 5 | `nandfw.py` | K-S2 NAND 블록맵 확인(128블록맵 동일 추정) | ⏳ 확인 필요 |
| 6 | `keys/ks2-first-boot.keys` | 또는 `FIRST_BOOT=skip`로 우회(언락 테스트엔 충분) | ⏳ |

- 1·2번 diff: `research/patches/pentax-rom-ks2-tooling.patch` (detect.py + launcher).
- 3번 diff: `research/patches/qemu-ks2-machine.patch` (ks2.c 신규 + meson 1줄). `git apply --check` 통과.
- 작성된 머신 파일: `research/qemu-fork/hw-arm-pentax/ks2.c` (참고용 다운로드 소스 동봉).

## ks2.c 필드별 RE 체크리스트 (빌드 환경에서 부팅하며 반복 검증)
머신의 `PentaxBody` 중 **메모리 맵만 K-S2 확정**, 나머지는 KP 값 복사(placeholder):
1. **`ks2_mcu` (최우선·부트 치명적)** — CpuInformation 응답 길이표. 틀리면 `cpu startup step 1 error` → `TriggerShutDown(3)`로 언락 전에 꺼짐. KP는 firmware 표 0x40aa83fc/0x40aa80a8. K-S2 대응 표 주소·길이 추출 필요.
2. `board_id` — KP 0x0F(양산). K-S2 스트랩 값 확인(AeSensorService 게이트).
3. `raw_w/raw_h` — K-S2는 20 MP(≈5472×3648), KP 6112×4060 아님. DNG 없으면 컬러바라 부트엔 비치명적.
4. `keys`/`dials` — K-S2 키 스캔 함수·스위치 비트맵(메뉴 탐색 검증 시).
5. `cis`/`ppu`/`fd_stages`/`thermistor`/sensor — 라이브뷰·촬영 경로(언락 검증엔 불필요, 후순위).

## 환경 블로커 (중요)
이 Windows 환경에는 C 컴파일러·ninja·meson·glib이 없고 **WSL도 미설치**라
**QEMU 포크를 빌드·실행할 수 없음**. 3~6번과 실제 부팅 검증은
Linux/macOS 또는 WSL 설치 환경에서만 가능.

## 실행 런북 (Linux/macOS 또는 WSL)
```sh
# 0) 빌드 도구: git, python3, cc, pkg-config, glib, ninja, (meson), unzip, exiftool, dcraw
# 1) 포크 소스 확보 + 툴링 패치 적용
git clone https://github.com/hcarvalhoalves/pentax-rom && cd pentax-rom
git apply /path/to/research/patches/pentax-rom-ks2-tooling.patch   # #1,#2
# 2) pentax-ks2 머신(#3) + plugin model=ks2(#4)를 qemu/ 포크에 추가 (위 메모리 맵)
# 3) 언락 카드 이미지: research/ks2-unlock-once/ 의 00077860.551 + DEVELOP.MOD 를 카드 루트에
#    (mksd.sh로 카드 생성 후 파일 배치), 도어 OPEN 상태로 부팅 모델링
# 4) 실행
FIRST_BOOT=skip ./launch.sh /path/to/ks2_v120.zip
#    기대: console.txt 에 ModeSetOperation 진입 / DEBUG MODE 전이 로그
```

## 검증 포인트 (언락이 동작하면 콘솔/상태에서 보일 것)
- `FUN_*`(KP FUN_404e1770 대응)에서 도어-오픈 + `00077860.551` + Key A → `ModeSetOperation`.
- `[SCRIPT_EN_MODE EN]`/`[DEBUG_MODE EN]` 토큰 처리 → `CAMERA_MODE` 플래그 set.
- 다음 부팅에 빨간 `DebugMode` 라벨.
