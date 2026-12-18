# K-S2 런처(LOADER/AGENT/MENU/PATCHER) 포팅 — 앵커 지도

> **상태: ⏸ 보류 (앵커 RE 완료, 바이너리 재작성은 실기 확보 시 착수).** 정적 RE로 안전하게 도달 가능한 앵커·
> 메커니즘·셸 인벤토리는 전부 매핑됨(아래). 실제 재작성은 소스 없는 100KB+ KP 기계어 RE + 실기 검증(브릭 위험)이라
> 이 환경에서 완결 불가. 전체 상태는 [README.md](README.md) 참조.

목표: KPx의 카드 런처(`LOADER.BIN`, `AGENT.KPH`, `MENU.KPH`, `PATCHER.KPH` + `startup.ttl`)를 K-S2 fw 1.20로
재포팅해, 언락된 카메라가 부팅 시 카드에서 로더를 올려 실행하고 런타임에 필름룩(행렬·커브)을 적용하도록 함.

이 문서는 **포팅에 필요한 K-S2 펌웨어 앵커**를 정적 RE로 정리한 것. 실제 바이너리 재작성은 아래 "하드 블로커"
참조 — 이 레포에 업스트림 로더 소스가 없고, 실기 테스트 없이 로더를 배포하면 브릭/프리즈 위험(FINDINGS 참조).

## 런처 구조(KPx)
- `startup.ttl` (카드 `C:\script\`): 개발자 모드에서 카메라의 디버그 스크립트 실행기가 읽어 실행. 디버그 명령으로
  로더 파일을 RAM에 올리고(KPx 라벨 `SYS_rcftb`=read card file to buffer), L2 캐시 정리(`kphb_l2`) 후 점프(`kphb_go`).
- `LOADER.BIN`: 1단 로더(고정 RAM 주소에 적재·실행) → `AGENT/MENU/PATCHER.KPH` 로드.
- `AGENT.KPH`: 상주 훅(JPEG/develop 파이프라인에 끼어들어 런타임 룩 적용).
- `MENU.KPH`: OSD 메뉴(키 입력·화면 그리기). `PATCHER.KPH`: 패치.
- **주의**: `*.KPH`/`PATCHER`/`KPHB`는 펌웨어 문자열에 **없음**(해킹 자체 파일). 즉 재포팅=이 ARM 바이너리들을
  K-S2 주소로 재작성이며, 업스트림 KPx 로더 소스가 있어야 함(이 레포엔 python 추출도구만 있음).

## ✅ 찾은 K-S2 앵커

### 1) 디버그 스크립트 진입점 (startup.ttl 실행기) — 로더 진입의 핵심 ✅ 디스어셈블로 확정
- **경로 테이블 `0x40d00dc8`**: `[0]=0x40b18e90` `C:\script\startup.ttl`, `[1]=0x40b18e78` `C:\script\shutdown.ttl`
  (이미지 유일 리터럴 참조 `0x404369f4` = `FUN_404368e0`의 리터럴 풀).
- **디스패치 메커니즘** (capstone ARM 디스어셈블, `scratchpad/ks2dis.py` 재현):
  ```
  FUN_404368e0:  bl FUN_402606f8            ; TTL 매니저 싱글톤(0x40d467b4) 획득
                 r4 = singleton[+0x10]      ; = 스크립트 엔진 객체(런타임 생성)
                 r5 = r4->vtable[0x14]
                 r4->vtable[0x14](r4, path=table[1], 1, &local)  ; "스크립트 파일 실행", 상태 반환
                 r4->vtable[0x18](r4, local, ...)                ; 정리/close
                 상태==0 → "script file is not found"
  ```
  - **`FUN_404368e0`은 `table[+4]`=엔트리[1] 사용 → 실제로는 `shutdown.ttl` 실행기.** `startup.ttl`(엔트리[0])은
    같은 함수 클러스터의 형제 경로가 처리(동일 vtable 디스패치, 인덱스만 0). KPx 로더가 타는 건 startup 경로.
  - `FUN_402606f8`은 전역 싱글톤 `0x40d467b4`을 지연 초기화 후 반환(제어 플래그 `0x40d01568`).
- **⚠ 정적 천장**: 싱글톤 `0x40d467b4`과 플래그 `0x40d01568`은 **정적 이미지에서 전부 0** → TTL 엔진 객체와 그
  **vtable(=명령 디스패치)는 런타임 초기화**. 따라서 KPx가 쓰는 load/jump TTL 명령 핸들러 집합
  (KP 라벨 `SYS_rcftb`=read-card-file, `kphb_l2`=L2 clean, `kphb_go`=jump)은 **정적으로 열거 불가** —
  런타임 vtable 덤프가 필요하고, 그건 아래 블로커(소스·실기) 해소 후에나 의미.
- KPx `kphb_l2`(KP 0x403124a0)/`kphb_go`(0x48f00000)는 **KPx가 붙인 라벨**이라 펌웨어 문자열에 없음 → 아래 2·3에서
  K-S2 등가물로 재식별 필요.

### 2) develop/JPEG 파이프라인 훅 + 런타임 행렬 — AGENT가 가로채는 지점 (필름룩 RE에서 이미 매핑 ✅)
`research/FILM-LOOKS.md` 참조. AGENT가 런타임에 룩을 적용하려면 이 지점들을 후킹/패치:
- **CI-develop 파이프라인**: `FUN_4022df74`(init) → `FUN_4022d880`(tone-apply, TONE 0x4096111c 사용) →
  `FUN_4022d914`(=GENERATOR, 섹터/컬러). 커브 디스패치 `FUN_4022eb04`(type==6→REVERSAL 0x4022e96c, else GENERATOR).
- **런타임 행렬 위치**: look-행렬 `MAT0 0x4094f574`(13×Q2.13 3×3), CI descriptor 배열 `0x40d48840`(stride 0x40),
  빌더 `0x40889930`. 섹터계수 `SECT 0x409e6b04`, 리맵 `TONE 0x4096111c`.
- 즉 **AGENT의 핵심 훅 타깃은 필름룩 작업으로 이미 확정** — 로더 포팅의 가장 큰 미지수가 해소돼 있음.

### 3) RAM 로드 영역 (kphb_go 등가물)
- KPx `kphb_go`=KP `0x48f00000`. K-S2 DDR 맵은 `0x40000000–0xBFFFFFFF`(2GB, qemu-fork machine.c) → `0x48f00000`은
  **범위 내**이고 16MB 펌웨어 이미지(…0x41000000) 한참 위라 **빈 스크래치일 가능성 높음**.
- **정적 스캔 결과**(`scratchpad/scan_scratch.py`): 이미지 내 `0x48f00000` **정확 리터럴 참조 = 0건**(약한 free 신호).
  단 정렬·전수 리터럴 스캔 모두 노이즈가 커서(문자열/데이터 우연 일치) 정적으로는 **불확정**. 확정하려면
  펌웨어 DDR 리전/할당 테이블 파싱 또는 런타임 덤프 필요 — 이는 소스 확보 후 포팅 단계에서 하는 게 맞음.

### 4) L2 캐시 정리 (kphb_l2 등가물) — ✅ 식별 완료 (C-1, 2026-12-18)
- KP CMD.TXT: `kphb_l2 → 0x403124a0`. **K-S2 등가 = `0x40212f14`** (바이트 동일 복사본 `0x400d132c`).
- **PL310(L2C) 베이스 = `0xF8102000`** (PERIPHBASE `0xF8100000` + 0x2000, qemu-fork `machine.c` `l2x0`).
- 함수 동작(디스어셈블): `r4=0x80`부터 각 way 비트를 `CLEAN_INV_WAY(+0x7FC)`에 써 폴링, 8-way 순회 후 `+0x7FC←0`
  + `DSB sy` = **L2 전체 clean+invalidate**. `push {r0-ip,lr}`/`pop {r0-ip,pc}` — **인자·반환 없음** → CMD.TXT
  `kphb_l2 , 0x40212f14`나 스텁 `--clean-fn 0x40212f14`로 그대로 사용 가능.
- ⚠ 이건 **L2 전용**(KP kphb_l2와 동일 범위). 다른 코어/DMA가 룩 테이블을 읽을 때 L1 D-cache에 쓰기가 남아
  안 보이면, 호출 전에 L1 D-cache clean(CP15 DCCSW/DCCMVAC)이 선행돼야 할 수 있음 — 실기 조정 노브.

## 🔑 업스트림 확인 결과 (2026-12-18, t6n55-bot/KPx@main 클론)
업스트림 레포 전체 파일 = python 도구(`tools/{armlite,build_looks,kpcurves,kpfilms,kplut,kpsets}.py`) + 웹빌더 +
**`web/kp-card.zip`**. zip에 **컴파일된 KP 바이너리만** 들어있음(소스 전무):
- `2-setup/KPHB/`: `LOADER.BIN`(12288B), `AGENT.KPH`(51360B), `MENU.KPH`(31204B), `PATCHER.KPH`(10108B),
  `APPS/LVHIST.KPH`, `CMD.TXT`, `APPS.INI`, `MODS.OFF` — 전부 **KP ARM 기계어, 소스 없음**.
- `2-setup/script/startup.ttl` + `CMD.TXT` = **텍스트 글루**(로더 런치 메커니즘 전모를 드러냄).

### KP 런치 메커니즘 (startup.ttl → 디버그 셸)
```
sendln "SYS_mm file"
sendln "SYS_rcftb C:\KPHB\LOADER.BIN 0x48F00000 0x4000"   # 카드파일 → RAM 0x48F00000 적재
sendln "SYS_rcf  C:\KPHB\CMD.TXT"                          # 이름→주소 심볼 등록
sendln "kphb_l2"    # CMD.TXT 등록: kphb_l2 → 0x403124a0 (KP L2 clean)
sendln "kphb_go"    # CMD.TXT 등록: kphb_go → 0x48f00000 (적재된 LOADER.BIN 진입)
```
→ `kphb_l2`/`kphb_go`는 펌웨어 심볼이 아니라 **CMD.TXT로 런타임 등록**되는 셸 명령. 로더가 의존하는 **펌웨어
원시명령은 `SYS_mm`/`SYS_rcftb`/`SYS_rcf` 3개뿐**. `FUN_404368e0`이 실행하는 TTL 매크로(`sendln`/`mpause`)가
이 명령들을 셸로 흘려보냄.

### K-S2 디버그 셸 명령 인벤토리 (이미지 `@?shell_*` 등록 문자열)
- **`sendln`/`mpause` 존재**(0x40526ebc/0x40526e88) → K-S2에도 TTL 매크로 인터프리터 내장 ✅.
- **KP 로더 원시명령 `SYS_rcftb`/`SYS_rcf`/`SYS_mm`는 정적 이미지에 부재** ❌.
- 대신 K-S2는 **파일 I/O 셸 명령 다수**: `MED_fopen/fread/fwrite/fclose/fexist/finfo/mread/mwrite/copy/mkdir/rm`,
  메모리계 `CPU_DPRead`/`DPU_PortRead`, 그리고 **`SYS_reg`(@shell_SYS_reg)·`SYS_relc`·`SYS_crash`·`SYS_osdump`**.
- **글루 재설계 경로(초안)**: `SYS_rcftb` 등가물을 `MED_*`로, `SYS_rcf` 등가물을 `SYS_reg`로 구성 — **그러나 C-2에서
  반증됨(아래)**.

#### C-2 핸들러 디컴파일 결과 (2026-12-18) — ⚠ 적재 경로 없음
- **전체 셸 핸들러 48개 열거**(`@?shell_*` 등록명). **적재(load-to-RAM)·메모리쓰기·점프/exec 명령이 하나도 없음.**
  write-ish는 `MED_mwrite/fwrite/copy`(미디어/카드), `GUI_lcdreg/hdmireg`(디스플레이 레지스터)뿐; `CPU_DPRead`/
  `DPU_PortRead`는 읽기전용. SYS 계열 전체 = `SW_flash, SYS_crash, SYS_reg, CPU_DPRead, CPU_levelloop/levelupdate,
  DPU_PortRead, SW_dummy, SYS_relc`.
- **`MED_fread` 핸들러(0x40887bec) 디컴파일**: 파일을 **내부 할당 버퍼(0x80800B)로 읽어 덤프/표시**하는 **검사용** —
  호출자가 지정한 임의 RAM 주소로 적재하지 **않음**. 즉 KP `SYS_rcftb`(주소 지정 적재)와 **다름**. `MED_fopen`
  (0x408873e8)도 같은 파일서비스 계열. 핸들러 등록은 ADR 기반이라 명령 테이블/`SYS_reg` 핸들러는 litref로 추적 불가
  (Ghidra 데이터플로우 필요).
- **결론(강화)**: KP `SYS_rcftb/rcf/mm`은 shell 레지스트리에 **문자열만 없는 게 아니라 그 명령 클래스 자체가 없음**.
  이들은 아마 **다른 명령 프로세서(모니터/SRIC/부트로더)** 소속이고, 그건 `ks2_main.bin`(디컴프레스 메인)에 없음.
  → **스텁의 "셸 명령으로 적재+점프" 경로는 메인 이미지 셸엔 부재.** 적재 경로 확인은 **부트로더/SRIC 펌웨어 RE**
  또는 **언락 실기 탐지**가 필요(해시/동적/dev-mode 등록 가능성은 여전히 열려 있음).

## 🧩 최소 적용 스텁 (런처 없이 필름룩 PoC) — `tools/ks2-loader/apply_klk1.s`
런처 전체 포팅 전에 **필름룩 1종을 수동 적용**하는 최소 A32 스텁. KLK1(LOOK.BIN/Pnn.LK)의 addr/val 목록을 RAM에
쓰고 Pnn.TN(raw u16[16385])을 TONE(0x4096111c)으로 복사. PIC(자기 job 테이블을 PC-상대 ADR로 탐색 → 셸이 r0에
뭘 넘기든 무관), **브릭 가드**(쓰기 대상이 DDR `0x40000000–0xC0000000` 밖이면 건너뜀). 빌드·검증:
`py -3 build_apply.py --sim ../../ks2-looks/KPHB` → keystone 어셈블 + capstone 라운드트립 + 로직 시뮬(생성
파일로 141 KLK1 쓰기 + 32770 톤바이트 전부 가드 통과 확인). 284B.
- **남은 의존**: (1) **적재·호출 경로가 핵심 미해결** — C-2 결과 메인 이미지 셸엔 load/jump 명령이 없음(위 2절).
  부트로더/SRIC 펌웨어 RE 또는 언락 실기 탐지 필요. (2) `clean_fn`은 **C-1에서 식별됨 = `0x40212f14`**(L2 flush) →
  `--clean-fn 0x40212f14`로 베이킹 가능(L1 선행 clean은 실기 조정 노브). 스텁 자체(쓰기 로직)는 검증 완료; 막힌 건
  "스텁+데이터를 RAM에 올려 호출하는 수단". 실행은 실기 전용(브릭 위험).

## ⛔ 하드 블로커 (이 환경에서 완결 불가)
1. **업스트림에 로더 소스 전무 — 확정(위 "업스트림 확인 결과")**: `LOADER/AGENT/MENU/PATCHER`는 KP ARM
   바이너리로만 배포됨. K-S2 포팅 = 이 100KB+ KP 기계어를 **디스어셈블→K-S2 주소로 재작성**(소스 없이). 글루
   (startup.ttl/CMD.TXT)조차 K-S2는 다른 원시명령(`MED_*`+`SYS_reg`) 위에서 **재구성** 필요.
2. **실기 테스트 부재**: 에뮬레이터는 develop 파이프라인·AF·SRIC 하드웨어 미모델링으로 CameraController에서 정지 →
   로더 실행을 라이브로 검증 불가(필름룩 SETS와 동일 천장). 로더 검증엔 실제 K-S2 필요.
3. **브릭/프리즈 위험**: 잘못된 주소 호출 시 KP에서도 멈춤(배터리 분리) 사례. 미검증 기종(K-S2)은 위험 더 큼 →
   미검증 로더 바이너리를 생성·배포하는 것은 부적절. 앵커 RE(안전)와 바이너리 재작성(위험)을 분리.

## 권장 경로
- **단기(안전·가능) — ✅ 완료**: 디스패치 메커니즘 디스어셈블로 확정(1절), kphb_go 정적 스캔(3절). 더 깊은 항목
  (TTL 명령 vtable 열거, kphb_go free 확정, L2 cache-clean 함수)은 모두 **런타임 초기화 천장 + 소스 의존**에
  걸려, 블로커 해소 전엔 투자 가치 없음. 정적 RE 산출물(주소표·메커니즘)은 여기서 마감.
- **본 포팅**: 업스트림 KPx 로더 소스를 확보한 뒤, 이 주소표로 KP→K-S2 주소 치환 + AGENT 훅을 2)의 K-S2 지점에
  재배치. **반드시 실제 K-S2에서 단계적 검증**(RAM 전용이라 전원 재투입으로 복구 가능하나 신중히).

## 재현(정적 스캔)
- `research/tools/ks2-loader/scan_debug_entry.py` — 경로 테이블·실행기 위치.
- `research/tools/ks2-loader/ks2dis.py` — capstone ARM 디스어셈블(리터럴 풀/bl 타깃 주석).
  예: `py -3 ks2dis.py 404368e0 0x180` (cwd=repo 루트, `research/ks2_main.bin` 필요).
- `research/tools/ks2-loader/scan_scratch.py` — kphb_go 근방 고DDR 리터럴 스캔.
- (옵션) Ghidra 디컴파일 `scratchpad/FindTtl.java`, 프로젝트 `~/ghidra_setup/proj/ks2` — capstone로 충분해 불요.
