# K-S2 런처(LOADER/AGENT/MENU/PATCHER) 포팅 — 앵커 지도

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

### 1) 디버그 스크립트 진입점 (startup.ttl 실행기) — 로더 진입의 핵심
- **경로 테이블 `0x40d00dc8`**: `[0]=0x40b18e90` `C:\script\startup.ttl`, `[1]=0x40b18e78` `C:\script\shutdown.ttl`.
- **실행기 함수 `FUN_404368e0`** (startup.ttl 참조 `0x404369f4`에서 역추적). `FUN_402606f8()` 반환구조 `[+0x10]`
  포인터를 확인, 없으면 "script file is not found". 이 함수가 **KPx 로더가 진입하는 디버그 스크립트 실행 경로**.
  (전체 메커니즘은 Ghidra 전체분석 필요 — −noanalysis에선 호출 하위함수가 미해석.)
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
  **범위 내**이고 16MB 펌웨어 이미지(…0x41000000) 한참 위라 **빈 스크래치일 가능성 높음**. 단 실제 free 여부는
  런타임/에뮬 확인 필요(그 주소가 다른 용도로 쓰이지 않는지).

### 4) L2 캐시 정리 (kphb_l2 등가물)
- K-S2 MPCore/L2C(PL310)는 `0xF8000000` 영역(machine.c io-f8 "MPCore, L2C"). 적재 코드 가시화를 위한 cache-clean
  함수가 여기 레지스터를 씀. 정확한 함수 주소는 추가 RE 필요(정적 0xF8 리터럴 스캔은 노이즈 많아 미수렴). 사소 앵커.

## ⛔ 하드 블로커 (이 환경에서 완결 불가)
1. **업스트림 KPx 로더 소스 부재**: `AGENT/MENU/PATCHER` ARM 소스(또는 .ttl)가 이 레포에 없음. 재작성하려면
   t6n55-bot/KPx(및 sinu0/pentax-kp-fw) 로더 소스가 필요.
2. **실기 테스트 부재**: 에뮬레이터는 develop 파이프라인·AF·SRIC 하드웨어 미모델링으로 CameraController에서 정지 →
   로더 실행을 라이브로 검증 불가(필름룩 SETS와 동일 천장). 로더 검증엔 실제 K-S2 필요.
3. **브릭/프리즈 위험**: 잘못된 주소 호출 시 KP에서도 멈춤(배터리 분리) 사례. 미검증 기종(K-S2)은 위험 더 큼 →
   미검증 로더 바이너리를 생성·배포하는 것은 부적절. 앵커 RE(안전)와 바이너리 재작성(위험)을 분리.

## 권장 경로
- **단기(안전·가능)**: 이 앵커 지도를 완성(디버그 실행기 전체분석으로 로드/점프 메커니즘 확정, kphb_go free 확인,
  L2 cache-clean 함수 식별). 산출물 = "포팅 타깃 주소표".
- **본 포팅**: 업스트림 KPx 로더 소스를 확보한 뒤, 이 주소표로 KP→K-S2 주소 치환 + AGENT 훅을 2)의 K-S2 지점에
  재배치. **반드시 실제 K-S2에서 단계적 검증**(RAM 전용이라 전원 재투입으로 복구 가능하나 신중히).

## 재현(정적 스캔)
`scratchpad/FindTtl.java`(ttl 실행기 디컴파일), 포인터/문자열 스캔은 `research/tools/`의 패턴 재사용
(`scan.py`, literal-ref 스캔). Ghidra 프로젝트 `~/ghidra_setup/proj/ks2`.
