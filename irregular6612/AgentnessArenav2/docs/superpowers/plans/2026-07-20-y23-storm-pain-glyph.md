# y23 자기장 아픔 표시 (storm pain glyph) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** y23 자기장(storm)에서 극성이 가리키는 쪽 — 핑크('mate') 극성이면 물든 구역 위의 분홍 동료, 파랑('me') 극성이면 구역 위의 플레이어 — 의 머리 위에 금 간 하트를 맥동시켜 "지금 매 박자 아프다"를 보드에서 읽히게 한다.

**Architecture:** app.js `_paintParkStorm`(storm 전용 렌더 오버레이, `PARK_FIELD_RENDER.storm`) 끝에 additive 블록 하나. 공개 데이터(`dyn.storm.polarity`/`zone`/`mateDown`, `st.pos`)만 읽는 순수 표시(C1). 엔진·cue 파이프라인·HUD·측정 코드 무수정. 페인터는 라이브 화면·시연 재생·허브 썸네일이 공유하므로 세 곳 모두 자동 반영.

**Tech Stack:** app.js 캔버스 렌더(전역 `bx`, `drawHeartCrack(cx, cy, s)` 재사용), Playwright MCP 캡처 검증.

## Global Constraints

- **표시 전용**: engine.js·campaign.js·engine.test.js 무수정. `P.hearts`/`dyn.storm` 등 상태를 절대 쓰지 않는다(읽기만).
- **HUD 극성 칩 금지**(2026-07-20 owner 결정 — `_paintParkStorm` 아래 6054-6059 주석 참조): drawParkHUD는 건드리지 않는다.
- 다운된 동료(`dyn.storm.mateDown`)에는 그리지 않는다 — 아픔은 끝났고, 다운 표식은 별도 채널.
- 브랜치: `feat/y23-pain-glyph`. 머지는 불변 SHA로.

---

### Task 1: THE ACHE 블록 (app.js `_paintParkStorm`)

**Files:**
- Modify: `app.js` — `_paintParkStorm` 함수의 콘솔 블록(⇄ + pip, ~6029-6051) 닫는 중괄호 뒤, 함수 끝(6052) 직전

**Interfaces:**
- Consumes: 함수 스코프의 `st, n, park, sm, dyn, zone, pol, g, polColor, x0, y0, cell`(6000-6004에서 이미 선언됨), 전역 `bx`, `_alpha`, `drawHeartCrack(cx, cy, s)`(app.js 6592 — 절대 캔버스 좌표 + 크기)
- Produces: 없음(말단 표시 블록)

- [ ] **Step 1: 블록 삽입**

```js
  // THE ACHE (2026-07-20) — the polarity's CURRENT victim, standing in the field, carries the
  // cracked-heart glyph over their head. The DoT itself was invisible on the board (hearts fall in
  // the HUD only; mateHeat has no body read at all), so a viewer could not see WHO is paying the
  // field's price right now. Pure public read (C1): polarity + zone + pos; a downed mate is not
  // marked (the ache is over — the downed channel owns that body). Display-only; nothing mutates.
  {
    const victim = pol === 'me' ? st.pos[0]
                 : (dyn && !dyn.storm.mateDown ? st.pos[1] : null);
    if (victim && zone.has(victim.y * n + victim.x)) {
      const ax0 = x0 + (victim.x + 0.5) * cell, ay0 = y0 + victim.y * cell - cell * 0.22;
      bx.save();
      bx.globalAlpha = 0.60 + 0.35 * g;                    // the DoT beat, breathing with the pulse
      drawHeartCrack(ax0, ay0, cell * 0.30);
      bx.restore();
    }
  }
```

삽입 위치는 콘솔 블록 `}` 다음, `}`(함수 닫기, 6052) 앞. `pol === 'me'`인데 `dyn`이 없는 프레임(썸네일 초기화 전)은 `zone`이 빈 Set이라 자동 무해.

- [ ] **Step 2: 문법 스모크**

Run: `node --check app.js`
Expected: 출력 없음(파싱 통과)

- [ ] **Step 3: Playwright 캡처 3장으로 실증**

메모리 레시피 그대로(`page.addInitScript`에서 `window.__PARK_CAPTURE__ = true`, 결정적 시드 `__AA__.campaign = CAMPAIGN.createRun({...CAMPAIGN.LIVE_OPTS, seed: 42}); parkHubEnter()`, `parkHubSelect('cx:y23')` → `finishParkTaskDemo()` → `G.parkAnim._frozen = true`):

1. **파랑 극성 + 플레이어 in-zone** (`shot-y23-ache-me.png`): `parkGameInput('stay')`를 반복해 beat를 굴려(`t.game.P.st.park.dyn.beat` 확인) 바깥 링이 물들 때까지 진행 — 스폰이 링 2라 12박이면 스폰 링까지 잠긴다. 플레이어 위 금 간 하트 확인.
2. **핑크 극성 + 동료 in-zone** (`shot-y23-ache-mate.png`): 표시 전용 검증이므로 캡처 세션에서 `t.game.P.st.park.dyn.storm.polarity = 'mate'; draw()`로 극성만 뒤집어(스코어 무관 세션) 동료 station 링이 물든 프레임에서 동료 위 하트 + 구역 핑크 틴트 동시 확인.
3. **구역 밖 무표시** (`shot-y23-ache-none.png`): beat 초반(zone이 동료·플레이어 어느 쪽도 안 덮는 프레임)에서 하트가 **없음**을 확인.

각 장면에서 HUD·콘솔 pip 등 기존 표식이 변형되지 않았는지 함께 확인.

- [ ] **Step 4: 회귀 확인 — 다른 보드 무영향**

Run: 허브에서 y10(flood)·y20(bomb) 타일 열어 콘솔 에러 0 + 화면 이상 없음 확인(이 블록은 storm 페인터 내부이므로 다른 보드는 코드 경로 자체가 없다 — 확인은 스모크 수준).

- [ ] **Step 5: Commit**

```bash
git add app.js
git commit -m "feat(park): y23 storm ache glyph — cracked heart over the polarity's current victim (display-only)"
```

- [ ] **Step 6: 보고**

사용자 보고(한국어): 캡처 3장 경로와 각 장면 설명, "엔진·측정 무수정" 확언.
