# KPx → Pentax K-S2 포팅 연구

> Reverse-engineering notes and tooling for porting the [KPx](https://github.com/t6n55-bot/KPx)
> film-simulation / launcher system from the Pentax **KP** (fw 1.31) to the Pentax
> **K-S2** (fw 1.20). Static RE only — no firmware binaries are included.

[t6n55-bot/KPx](https://github.com/t6n55-bot/KPx)(Pentax KP 전용)를 **Pentax K-S2 (fw 1.20)**로
이식하기 위한 정적 리버스 엔지니어링 기록과 도구 모음입니다. K-S2는 KP와 같은 PRIME IV(Milbeaut,
듀얼 Cortex-A9)라 KP 디컴프레서로 16 MiB 메인 이미지가 그대로 풀립니다.

## 상태 요약

| 트랙 | 상태 |
|---|---|
| 개발자모드 언락 | ✅ 2요소 정적 확정(`00077860.551` + `DEVELOP.MOD`) / ⏳ 실기 미검증 |
| QEMU 에뮬레이터 | ✅ K-S2 펌웨어 부팅(4 fix) / ⛔ HW 모델링 천장(develop 미도달) |
| 필름룩 | ✅ 전 구조 해결 + 생성 파이프라인 완성·검증(7필름+Mono) |
| 런처 포팅 | ✅ 메커니즘·앵커 매핑 + 최소 적용 스텁 / ⏸ 바이너리 재작성 보류(소스 없음·실기 필요) |

자세한 내용과 확정 주소는 **[`research/README.md`](research/README.md)** (상태 인덱스) 참조.

## 저장소 구성

```
research/
  README.md          상태 인덱스 (여기부터 읽기)
  FINDINGS.md        전체 분석 + 언락 2요소
  PORT-EMULATOR.md   QEMU K-S2 머신 추가 + 부팅 수정
  FILM-LOOKS.md      필름룩 구조 RE + 생성 파이프라인
  LOADER-PORT.md     런처 포팅 앵커 + 적용 스텁
  tools/             재현 스크립트 + K-S2 생성기 (ks2curves.py / ks2films.py)
    ks2-loader/      런처 앵커 RE + apply_klk1 스텁 + 카드 스테이징
  patches/, qemu-fork/   QEMU K-S2 머신 정의 + 부팅 패치
```

## 빠른 시작 (정적 작업)

```bash
# 필름룩 카드 파일 생성 (ks2_main.bin + sigma filmpack.bin 필요 — 아래 "포함되지 않는 것")
py -3 research/tools/ks2films.py OUT --pack filmpack.bin --main ks2_main.bin

# 적용 스텁 빌드 + 검증 (keystone + capstone)
py -3 research/tools/ks2-loader/build_apply.py --sim research/ks2-looks/KPHB

# 실기 테스트용 SD 카드 트리 스테이징
py -3 research/tools/ks2-loader/stage_card.py --all
```

## ⚠️ 포함되지 않는 것 (저작권)

- **펌웨어 이미지** `ks2_main.bin`, 원본 `.bin`/`.frm` — 저작권 파생물이라 **커밋하지 않음**(gitignore).
  연구 재현에는 사용자가 K-S2 펌웨어 1.20에서 직접 추출해야 합니다.
- **생성된 룩 파일** `research/ks2-looks/` (LOOK.BIN / `*.LK` / `*.TN`) — 펌웨어 파생물, 커밋 안 함.
- **Sigma 필름 데이터** `filmpack.bin` — [shaunsingh/sigma-dp2m-cfw](https://github.com/shaunsingh/sigma-dp2m-cfw)
  (MIT)의 `data/filmpack.bin`을 별도로 받으세요.

## ⚠️ 면책 / 주의

- 전 작업이 **fw 1.20 전용** — 다른 버전은 주소가 맞지 않습니다.
- **실기 미검증**: 에뮬레이터가 이미지 처리 파이프라인에 도달하지 못해(SRIC/AF 하드웨어 미모델링)
  필름룩·언락의 최종 검증은 실제 K-S2에서만 가능합니다. 로더 실행은 **브릭/프리즈 위험**이 있습니다.
- 교육·연구·상호운용 목적의 리버스 엔지니어링입니다. 각자 관할의 법·보증을 확인하고 자기 책임으로 사용하세요.

## 크레딧 / 라이선스

- 상위 프로젝트 [t6n55-bot/KPx](https://github.com/t6n55-bot/KPx) (**GPL-2.0**). `ks2curves.py`/`ks2films.py`는
  KPx의 `kpcurves.py`/`kpfilms.py` 포트이므로 동일하게 **GPL-2.0**을 따릅니다.
- 필름 데이터: [shaunsingh/sigma-dp2m-cfw](https://github.com/shaunsingh/sigma-dp2m-cfw) (MIT).
- 에뮬레이터: [hcarvalhoalves/qemu](https://github.com/hcarvalhoalves/qemu) 포크 + pentax-rom.
