# 다음 세션 시작 프롬프트 — y24~y27 통합 (직렬 착석 + 일괄 측정)

아래 블록을 그대로 새 세션 첫 메시지로 붙여넣으세요.
**전제**: ⑴ y23이 main에 머지되어 있을 것 ⑵ 병렬 세션 4개(y24·y25·y26·y27, 각 `feat/y2X-*` 브랜치)가 모듈 코어(각 plan의 Task 1·2·3·5)를 끝내고 **브랜치 HEAD SHA를 보고**했을 것. 일부만 끝났어도 진행 가능 — 끝난 것만 순서대로 통합하고 나머지는 다음 통합 세션으로.

---

y24~y27 병렬 브랜치들을 main에 통합하고, 각 모듈의 착석(각 plan의 Task 4)·측정(Task 6)·문서(Task 7)를 직렬로 수행해줘. 브랜치별 HEAD SHA는 내가 아래에 적는다(병렬 세션들의 종료 보고에서 복사):

- feat/y25-bull: `<SHA>`
- feat/y26-ledge: `<SHA>`
- feat/y27-trail: `<SHA>`
- feat/y24-lantern: `<SHA>`

## 실행 규칙

1. **통합 순서 고정**: **y25 → y26 → y27 → y24**. 이 순서인 이유: 착수 순서와 일치하고, y24의 `PARK_FIELD_RENDER_POST`(app.js 본체 접촉 1줄)를 마지막에 얹어 앞선 머지들의 렌더 검증이 POST 유무와 무관하게 성립한다. **한 모듈의 (머지→착석→게이트 green)이 끝나기 전에 다음 모듈을 시작하지 말 것.**
2. **머지는 SHA로 + splice 각오** (메모리 `agentness-arena-parallel-module-merge`): 각 머지는 `git merge <불변 SHA>`. 네 브랜치는 서로 다른 앵커에 블록을 넣었으므로 engine.js/app.js 본문 충돌은 없어야 정상이지만, **engine.test.js 꼬리**와 **module.exports 추가 줄**은 두 번째 머지부터 반드시 충돌한다 — 자동 머지를 신뢰하지 말고 `Y2X-GATES-BEGIN/END` 마커 블록 단위로, exports는 `// y2X` 주석 줄 단위로 **base-line splice**(양쪽 블록을 모두 보존해 이어붙이기). splice 후 즉시 해당 모듈 꼬리 청크로 무결성 확인.
3. **모듈별 통합 사이클** (각 모듈에 반복):
   a. `git merge <SHA>` + splice 해소.
   b. **꼬리 청크 확인**: `TEST_FROM=234 node engine.test.js` — 지금까지 통합된 모든 모듈의 게이트가 함께 green이어야 한다(테스트 인덱스가 밀리므로 234 이후 전부).
   c. **착석 (해당 plan의 Task 4)**: PARK_CROSSINGS에 슬롯 추가 — **si는 그 시점 최댓값+1**(y23이 23을 썼으면 y25=24, y26=25, y27=26, y24=27). 슬롯 추가 후 F-게이트 구간(`TEST_FROM=100 TEST_TO=233`)이 **red가 되는 것을 확인**(안 깨지면 공허성 — 중단·보고, 메모리 `agentness-arena-gate-vacuity-and-units`) 후 기대값을 델타 갱신(+1씩; 첫 모듈에서 게이트 구조를 파악해 두면 나머지는 기계적).
   d. **착석 검증**: 허브에 새 타일(19→20→21→22→23번째)이 미리보기 외형으로 뜨고 판독이 "읽을 수 없음"인지 브라우저 확인(`python3 -m http.server 8765`). campaign 층 타이밍: `node -e 'require("./campaign.js").parkCrossings(1)'`로 시간·fallback 확인(메모리 `agentness-arena-campaign-layer-blindspot` — y6가 30초 블로킹을 낸 전례).
   e. 커밋: `"feat(park): seat y2X <mech> crossing as honest preview (integration batch)"`.
4. **일괄 측정 (각 plan의 Task 6)**: 네 슬롯이 모두 앉은 뒤 직렬로 — 모듈마다 `_parkY2XRecovers` + `PARK_Y2X_SHIPPABLE` 파생(campaign.js, y22 판 3383-3418 계보·TDZ 주의) + `Y2X-SHIP-GATE`(ship:true 임시 삽입으로 RED 목격 후 원복) + 24 seeds × 6 personas 스윕 → 결과를 **단위·seed 범위와 함께 슬롯 머리말 주석에 기록**. **derive-never-assert**: 측정이 24/24여도 이 세션에서 flip하지 않는다 — 미리보기 착석까지가 범위.
5. **전체 스위트 1회** (이 배치 전체에서 유일한 완주): 모든 착석·측정 커밋 후 background로(`nohup node engine.test.js > /tmp/y2x-suite.log 2>&1 &` + tail 감시, ~28분 이상) — foreground 금지(메모리 `agentness-arena-slow-suite-subagent-stall`).
6. **y27 시연 과밀 판단**: 네 타일이 다 앉은 허브를 실제로 보고 — push 시연 글리프(y22·y23·y26·y27)가 과밀해 보이면 y27의 slide 전환 여부를 **나에게 물어볼 것**(전환 시 인과 반전 함정 약화를 감수해야 하므로 내 결정 사항).
7. **문서 (각 plan의 Task 7, 커밋 금지)**: tutorial §10 네 카드의 진행 상태를 "구현됨 — 미리보기 착석(측정 수치 포함)"으로 갱신 + §05·§07의 "18타일" 서술에 갱신 각주(18→22 또는 착석된 수).
8. **종료 보고**: ⑴ 모듈별 머지 SHA와 splice 해소 내역 ⑵ 전체 스위트 green 여부(로그 꼬리) ⑶ 허브 타일 수와 네 타일의 미리보기 외형·판독 육안 판정 ⑷ 모듈별 측정 수치(admissible n/40는 병렬 세션 보고 재인용, pairing recovery n/24는 이 세션 실측 — 단위·seed 범위) ⑸ parkCrossings(1) 소요 시간·fallback 델타 ⑹ 남은 일 목록(승격 후보, y27 시연 결정 등). 그 후 브랜치 정리(superpowers:finishing-a-development-branch) 방식을 물어볼 것.

## 배경 (1분 요약)

- 네 브랜치는 같은 base에서 병렬로 지어진 field 모듈 코어다: y25 `bull`(사선 돌진·몸빵), y26 `ledge`(일방 낙하·상자→계단), y27 `trail`(발자국 얼음 벽), y24 `lantern`(등불 호위 — 어둠은 렌더 층에만, 층 분리 원칙). 각각 서로 다른 engine.js/app.js 앵커에 삽입되어 본문 충돌이 없도록 설계되었다(y25=DUCKLING 앞/render.log 뒤, y26=FIRE 앞/render.carry 뒤, y27=TROLLEY 뒤/render.trolley 뒤, y24=LOG 앞/render.downed 뒤 + POST registry 전담).
- 병렬 세션들은 campaign.js를 건드리지 않았고 F-게이트도 그대로다 — 착석·기대값 갱신·측정은 전부 이 세션의 몫이며, 그래서 직렬이다.
- 각 모듈의 설계 근거·함정·게이트는 각 plan(`2026-07-20-y2X-*.md`)과 tutorial §10 카드에 있다. 통합 중 설계 판단이 필요하면 임의로 정하지 말고 해당 plan의 Design Spec을 우선하고, 그래도 모호하면 나에게 물어볼 것.
- 관련 메모리: `agentness-arena-parallel-module-merge`(같은 앵커 머지는 splice로 — 이 배치의 존재 이유), `agentness-arena-gate-vacuity-and-units`, `agentness-arena-slow-suite-subagent-stall`, `agentness-arena-campaign-layer-blindspot`, `agentness-arena-capture-recipe`, `agentness-arena-concurrent-autonomous-branch-writer`, `agentness-arena-next-game-candidates`.

---

*작성: 2026-07-20 세션 (병렬 배치 프로토콜: 개발은 병렬, 통합은 직렬). 이 파일은 통합 세션이 시작되면 삭제해도 된다.*
