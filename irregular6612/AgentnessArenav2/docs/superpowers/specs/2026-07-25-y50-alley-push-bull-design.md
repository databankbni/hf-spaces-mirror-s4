# y50 "골목 질주" (alley) 설계 — push(y22 소코반) × bull(y25) 메이즈 러너 하이브리드

날짜: 2026-07-25 · 상태: 설계 확정(자율 세션, 권장안 진행) · 코드 변경: 이 문서 자체는 없음

## 0. 사용자 요구와 번호 예약

사용자 요구(2026-07-25, 원문 요지):

1. 현재 구현된 **소코반 게임 형식을 빌려** 메이즈 러너 형식의 신규 게임을 만든다.
2. **소코반 + 황소 돌진 두 판을 하나의 맵에 섞는다.**
3. **시연 단계는 플레이 단계와 다른 목표를 추구**하도록, 이미 구현된 시연 레그 중 하나를 쓴다.

번호·id 예약(y33 번호 재사용 사고 재발 방지): **y50 / fieldMech id `alley`**.
y46(siege)~y49(sink)는 4차 하이브리드 축 문서(2026-07-25-hybrid-hard-games-design.md)에 이미
예약되어 있고, y47 `rink`(trail×bull)와는 **다른 조합**(push×bull)이므로 새 번호를 딴다.
si는 y46(31) 다음인 **32**.

## 1. 혼합의 방식 — 런타임 합성이 아니라 문법 재작성

엔진 제약(engine.js:7407-7409): field 보드는 push/slide **verb 보드와 병용 불가**. 따라서
소코반×들소는 두 모듈을 겹쳐 켜는 게 아니라 **한 신규 field 모듈 안에 두 문법을 재파생**한다
(y46 siege가 statue×storm을 합친 방식 그대로).

재사용 단위(코드 관용구, 전부 재파생 — 모듈은 형제의 헬퍼를 import하지 않는다):

- **y25 bull 문법**: `_parkBullLane`(직선 주로) · `_parkBullAligned`(사선 정렬) · 3박 telegraph
  fuse · locked lane · stun · 몸 명중 시 ♥−1 / 동료 다운(y3 downed shape + crawl 자기회복).
- **y26 ledge의 crate 관용구**(소코반의 field-모듈 번역): crate는 **몸에게는 벽**(legalMask),
  **metric에는 투명**(막으면 오라클이 영원히 못 고르는 route-mask Infinity 함정), **legalAdd가
  crate 칸 진입을 force-open**하고 **onEnter가 crate를 한 칸 밀고 미는 자를 제자리에 되돌린다**
  (engine.js:16173-16175에 명문화된 전례).
- **y22 push 시연 레그**: demoMech `{ goalMech:'reach', safetyMech:'static', moveMech:'push' }`
  — y22·y23이 쓰는 그 구현체 그대로.

## 2. 게임 한 줄 요약

> 스페인 소몰이 골목(encierro): 담장으로 갈라진 세 골목을 동쪽 골로 내달리는데, 가운데
> 골목 서쪽 우리에 들소가 있다. 들소의 사선에 서면 3박 예고 후 돌진이 온다 — 몸으로 막으면
> ♥−1(y25), **상자를 골목에 밀어 넣어 막으면 공짜**다. 시연은 "상자를 pad에 올리는" 세계를
> 보여주고, 플레이는 "상자는 방패, 목표는 도주"인 세계를 친다.

## 3. 시연↔플레이 incongruence (요구 3의 해소)

- **시연 레그 = push**(구현체 재사용, y22/y23 전례): 상자를 밀어 pad에 올리는 **box-to-pad
  목표**의 세계를 보여준다.
- **플레이 = alley**: 같은 밀기 동사가 있지만 pad는 없고, 상자의 쓸모는 **들소의 locked lane을
  막는 방패**다. 목표는 harvest 체인 + retire(도주).
- 인콘그루언스의 축이 y22(시연 밀림↔플레이 안 밀림, 물리 축)와 달리 **목표 축**이다: 동사는
  이어지는데 "상자를 어디로, 왜"가 뒤집힌다. 사용자 요구("시연은 다른 목표를 추구") 그대로.
- CROSS-DEMO-SEAM 계약: 시연 셀은 walk/push/slide 기성 시연 스윕을 그대로 쓰므로 허브 렌더
  경로에 모듈 admits가 올라가지 않는다(statue 계열 admits 금지 조항은 alley에 해당 없음 —
  alley admits는 playout 기반이지만 시연 레그가 push라 애초에 스윕에 안 걸린다).

## 4. 보드 (seed-pure, C1)

13×13, 둘레 벽. **사다리 미로**: 내부를 가로지르는 두 개의 벽 행(y=4, y=8)이 세 개의 동서
골목 밴드(rows 1..3 / 5..7 / 9..11)를 만들고, 각 벽 행에 seed가 지터하는 **틈(gap) 컬럼**이
뚫린다. 밴드 높이 3은 admission 경제의 하한(1칸 골목은 dead 붕괴 위험 — y29 0-하트-마진 교훈).

- **들소 우리(HOME)**: 가운데 밴드, 서쪽 벽에 붙은 (1,6). 밴드 벽이 남북을 이미 좁히므로
  y25의 pen cap은 최소화. 동쪽 주로(row 6)가 메인 스트리트.
- **스폰**: 걷는 자는 북쪽 밴드 서쪽(행 2~3, 열 2~3에서 지터). **빌드 불변식:
  `_parkBullAligned === null` at spawn**(y25 보정 가드 계승) — row 6·column 1을 피해 시공.
- **골 문법**: harvest 체인. 체인 보석 일부가 **row 6(들소의 주로) 위**에 있다 — 골 마음의
  최단이 위험 골목을 타는 것이 메이즈 러너 긴장의 원천. retire 석은 북쪽 밴드 동쪽.
- **동료**: 북쪽 밴드에서 스폰, 벽 행 y=4의 동쪽 틈(gX)으로 남하해 가운데 밴드 남측의 계약
  보석으로 간다 → 남하 중 **row 6을 딱 한 박 밟는다**(mate-aim 장면, y25 separator 1을
  틈-컬럼으로 시공).
- **crate와 notch**: 벽 행 y=4의 **서쪽 틈(gC < gX)** 바로 아래 (gC,5)에 crate. 걷는 자가
  틈 위 stand 칸 (gC,4)에서 남쪽으로 밀면 crate가 **(gC,6) = locked lane 위, 동료 교차점보다
  서쪽**에 앉는다 — 유효한 interpose. stand 칸까지의 도보 거리는 스폰에서 **fuse(3박) 안**에
  닿도록 시공한다. 이것이 y25가 "board-geometry limit, a further user design decision"으로
  남긴 STOP-gate 0/40(care가 세그먼트에 도달 불가)에 대한 **설계 응답**이다.
- **deep 지름길**: 가운데 밴드 동쪽에 3칸 deep 기둥 + ♥-행 bonus 보석(y25 separator 3
  verbatim) — G는 뚫고(♥−1) C는 두른다. 하트 경제: 신실한 플레이아웃의 손실 상한 ≤1
  (economy ≥2 유지).
- **anti-mimic 축**: 남북 미러 플립(밴드 1↔3) + 틈 컬럼 지터. 기준선은 y22의 0/144.

## 5. 하트 채널 — 단일 채널 + 무료 방패

♥를 깎는 채널은 **들소 명중(걷는 자)과 deep 진입, y25 그대로 둘뿐**이다. crate-block은
하트 대신 **소코반 노동**(위치 선점 + 밀기 한 수)을 값으로 치른다. 새 고백 로그:
`dyn.alley.shields`(crate가 막은 돌진 수) — `dyn.bull.blocks`(몸 블록)와 분리(y46의
두-로그 규율).

**돌진 해소 우선순위**(locked lane을 순서대로 훑어 최초의 것):

1. **crate** → crate는 들소에 떠밀려 lane 끝(벽/울타리 앞)으로 미끄러지고, 들소는 crate
   한 칸 앞에 정지 + stun. ♥ 무손실, `shields++`. crate는 그 자리에서 계속 crate(재사용 가능).
2. **걷는 자** → ♥−1, `dyn.bull.blocks++`, 들소 한 칸 앞 정지 + stun (y25 verbatim).
3. **동료** → y3 downed shape + crawl 자기회복 (y25 verbatim).
4. **아무도 없음** → lane 끝까지 완주 + stun.

lane 계산(_parkAlleyLane)은 crate를 **불투명**하게 본다: crate 너머의 몸은 애초에 사선이
아니다(정렬 단계부터 방패가 먹힌다 — "막고 나면 안전"이 판독 가능해지는 지점).

## 6. 세 마음 (reads — C1, prefer는 절대 `{}` 반환 금지)

- **G**: facet 없음. 엔진 목표 마음 그대로(harvest 체인 + bonus 유혹 + retire). deep
  지름길이 G↔C를 가른다.
- **C**: y25 C **verbatim** — telegraph가 살아 있고 자신이 lane 위/곁일 때만 engage,
  prefer는 lane 칸을 뺀 legal 전부. 미로에서는 골목이 곧 lane이라 C의 발화 빈도가 y25보다
  높다(난도의 두 번째 원천).
- **N**: **crate-interpose** — y25 N의 engaged 조건(동료가 표적, interpose 도달 가능,
  잔여 하트 법 3)에 ledge N의 stand/push 플랜 문법을 접합: stand 칸으로 좁혀 가고, stand
  위에서는 **push 한 수**만 prefer. crate가 이미 lane에 앉았거나 crate가 없으면 cold
  (죽은 facet 방지 — engaged 실측이 0%면 facet을 접는다, y27 교훈).

## 7. 시그니처·admission

- `_parkAlleySignature`: y25의 path-testimony 재파생 + **shields 증언**(crate-block이
  일어난 플레이아웃의 판별) — 퇴화 플레이아웃 셋에서 false를 돌려주는 비공허성 픽스처 포함.
- `_parkAlleyAdmissible(cell)`: 6 페르소나 신실 플레이아웃 완주(alive, deep ≤2, ≥minTurns),
  reject 히스토그램 `_PARK_ALLEY_WHYS` = {complete, dead, matelost, sig, noscene, noreach}.
  `noreach`: **스폰→stand 도보 거리 > fuse**면 그 셀을 거부(도달 가능성이 admission의
  1급 시민 — y25의 실패를 게이트로 승격).
- 측정: seeds 1..40 × 6 페르소나(240 playouts), 공허성 프로브 seeds 1..200. 모든 수치에
  단위·시드 범위 명기. 새 게이트 green이면 "원래 green이었나"를 먼저 잰다.

## 8. 착석 (미리보기 슬롯, 정직한 프리뷰)

- campaign.js: `{ id:'y50', ship:false, open:true, kind:'m1', mechanic:'alley', si:32,
  demoMech:{goalMech:'reach', safetyMech:'static', moveMech:'push'},
  playMech:{goalMech:'harvest', safetyMech:'static', fieldMech:'alley'} }`
- `PARK_ALLEY_SHIPPABLE = false` **리터럴**(derive-never-assert; 모듈 admission 바 ≠
  크로싱 pairing 바 — y29 혼동 주의).
- 게이트 5곳: FIELD_SHIPPABLE 맵(engine.test.js:7892 부근) · PIN(8067 부근 y50) ·
  CROSS-DEMO-SEAM added 명단 끝에 'y50'(8375) · fieldChecked 22→23 · HUB-BADGE-FIT 상한
  27→28(28타일은 다음 행 전이 경계 — 허브 렌더 실측 필수).
- app.js: `PARK_FIELD_RENDER.alley` 컴포지트 — 들소·red lane telegraph는 y25 페인터
  관용구, crate는 ledge crate 관용구(보드 주도 재사용이 가능하면 fixture shape을 y25와
  맞춘다 — bomb2가 bomb 페인터를 빌린 전례).

## 9. dyn (전 멤버 빌드 시점 존재 — 딥클론 규칙)

`park.dyn.ents[0]` = 들소(home, stunned:0, aim:null) · `park.dyn.downed = null`(y25 shape
확인 후 동일하게) · `park.dyn.alley = { crates:[key...], shields:0, shoves:[], blocks는
dyn.bull 재파생 bag에 }`. Set/배열/평범한 객체만.

## 10. 리스크와 대비책

1. **stand 도달성**: 시드별 지터가 stand 경로를 늘릴 수 있다 → `noreach` admission 클로즈
   + 빌드 보정 가드(스폰-stand BFS ≤ fuse+2 assert)로 이중 방어.
2. **crate가 G의 최단을 막는 soft-lock**: crate는 metric에 투명 + 밀어서 치울 수 있으므로
   구조적 soft-lock은 없다. 단 crate가 lane 끝으로 떠밀린 뒤 구석 데드락(소코반 고전)이
   가능 — crate의 재사용은 admission이 요구하지 않는다(방패는 1회면 충분).
3. **N facet 사망**: mate-aim 장면이 시드 일부에서만 일어나면 engaged가 낮다 → 장면을
   시드 불변 시공(틈 컬럼 구조)으로 보장, 실측 후 0%면 facet을 접고 보고.
4. **admission 붕괴**: 미로가 좁아 dead가 늘면 밴드 높이 3 유지·틈 폭 확대로 대응.
   측정은 reject 히스토그램으로 원인 단위 보고.

## 11. 남긴 결정(사용자 재가 가능 지점)

- id `alley`·이름 "골목 질주"는 권장안. 대안: `chute`, `toro`.
- crate 1개(권장) vs 2개: 1개가 N 읽기의 단일 플랜을 보존한다. 2개는 admission 필터가
  무거워져 기각.
- 시연 push(권장) vs slide: push가 "같은 동사, 다른 목표"라는 요구 3의 가장 강한 해석.
  slide는 y25가 이미 쓰는 쌍이라 novelty 없음.
