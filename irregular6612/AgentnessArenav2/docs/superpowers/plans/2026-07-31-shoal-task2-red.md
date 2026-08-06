# `shoal` Task 2 — RED, 그리고 이유는 y12의 벽과 같은 모양이다 (2026-07-31)

구현 계획(`plans/2026-07-31-y12-y10-shoal-implementation.md`)의 STOP 지점 첫 번째에 걸렸다.
**C-N이 서지 않는다.** 코드는 남긴다(스위트 green) — 다음 시도가 빈손으로 시작하지 않도록.

---

## §1. 지은 것과 잰 것

Task 1(빌더) · Task 3(둔덕 facet 둘) · Task 4(물 tick) · Task 5 최소본(admission)까지 지었다.
불변식 넷은 8/8로 지켜졌다(건널목 셋 보존 · 둔덕 비침수 · 깊은 밭 생존 · 물은 남쪽만).

**시드 1..8 × 6인격, 충실 플레이:**

```
완주 32/48   (cap 16)
posed  G-C 48/48 · G-N 48/48 · C-N  0/48     ← 관문
```

## §2. 왜 안 서는가 — 진단이 명확하다

턴 단위로 사실을 셌다(시드 1..4, 1156턴):

| 사실 | 값 |
|---|---|
| 물이 오른 턴 | 1084 (94%) |
| **동료가 잠긴 턴** | **0** |
| 걷는 이가 둔덕에 선 턴 | 358 |
| C·N 둘 다 engaged | 995 |
| 그중 선호가 disjoint | 24 |

**동료가 한 번도 잠기지 않는다.** 그러니 `mateNeedsSeat`가 영영 거짓이고, N이 둔덕을 금할
이유가 없고, C가 원하는 그 칸을 아무도 다투지 않는다. 둔덕이 있어도 **자리 다툼이 없다.**

### 설계 문서의 가정이 틀렸다

명세 §3은 이렇게 적었다: *"둔덕은 남쪽 기슭에. **둘 다 남쪽에서 출발하므로** 좌석 다툼이
거기서 선다."* 앞 절은 맞고 뒷 절이 틀렸다.

둘 다 남쪽에서 출발하는 것은 사실이다. 그러나 **동료는 제 보석을 향해 일찍 북쪽으로 건너가고
돌아오지 않는다.** stones의 계약이 정확히 그것이다 — `sty`(남쪽 역) → `cgy`(북쪽 보석). 물이
남쪽 기슭을 먹기 시작할 때 그는 이미 건너편에 있다.

## §3. 그리고 이것은 y12의 벽과 같은 모양이다

y12 경계 문서가 확정한 문장은 이랬다:

> **stones에서 G-C와 C-N은 양립할 수 없다.** G-C의 척추(위험한 길 하나 + 안전한 길 하나)를
> 만드는 바로 그 장치가, 두 사람이 같은 칸을 필요로 할 일을 없앤다.

여울은 그 문장의 **두 번째 판본**을 만났다:

> **동료를 북으로 건너보내는 그 계약이 G-N(지킴 돌) 장면을 만드는 장치**다. 그가 건너지
> 않으면 지킬 돌이 없고 G-N이 죽는다. 그런데 그가 건너면 남쪽 둔덕은 그와 무관해진다.
> **G-N을 세우는 장치가 C-N을 막는다.**

즉 stones에는 두 겹의 배타성이 있다. 첫 겹은 **길의 수**(G-C ↔ C-N), 둘째 겹은 **동료의
행선지**(G-N ↔ C-N). 자리를 어디에 놓아도 이 둘을 동시에 만족시킬 수 없다:

- 둔덕을 **남쪽**에 → 동료가 없다(실측: 잠긴 턴 0)
- 둔덕을 **북쪽**에 → 물이 북쪽에 있어야 하는데, 거기가 G-C 척추가 사는 곳이다(불변식 c)

## §4. 남은 손잡이와 그 값

계획 2.3이 적어둔 셋을 값과 함께 평가한다.

1. **`PARK_SHOAL_EVERY`를 늦춘다** — 물을 늦게 올려 동료가 아직 남쪽에 있을 때 덮친다.
   ⚠ 그런데 지금도 94%의 턴에서 물이 올라 있는데 동료는 0번 잠긴다. 그는 **박자 몇 개** 만에
   건너는 것이 아니라 **처음부터** 건너편을 향한다. 늦추면 더 못 만난다. **값 없음.**
2. **`every`를 더 빠르게(=1)** — 첫 박자에 남쪽을 덮는다. 그러면 걷는 이도 출발하자마자
   물에 갇혀 완주가 깨질 공산이 크다(지금도 cap 16/48). **재볼 값은 있으나 낮다.**
3. **동료를 남쪽에 붙든다** — 그의 보석을 남쪽으로 옮긴다. 그러면 그가 건널 이유가 없어져
   **G-N(지킴 돌)이 죽는다** — y12 경계 문서가 이미 잰 바로 그 맞바꿈이다(간격을 좁혔을 때
   G-N 36→18). **값 없음: 한 쌍을 얻고 한 쌍을 잃는다.**

**셋 다 값이 없거나 낮다.** 정직한 판정은 `y10의 둔덕은 stones 위에서 C-N을 세우지 못한다`이다.

## §5. 그러면 무엇이 남는가

y12 경계 문서의 결론을 한 단계 더 좁힌다.

- C-N을 여는 알려진 장치 셋 중 **y33·y8은 한 칸 폭**에 기대어 stones 서명을 죽인다.
- **y10 둔덕**은 폭에 안 기대지만 **동료의 현존**에 기대고, stones는 동료를 북으로 보낸다.
- ⇒ **셋 다 stones와 양립하지 않는다.**

그러므로 y12의 완성은 **기존 장치의 병합이 아니라 새 C-N 장치**를 요구한다. 그 장치가 만족해야
할 조건이 이제 둘로 명시된다:

> ① 한 칸 폭을 요구하지 않을 것(길이 둘이어야 G-C가 산다)
> ② **동료가 북쪽으로 건너간 뒤에** 작동할 것(그가 건너야 G-N이 산다)

②가 새로 얻은 것이다. 즉 장면은 **북쪽 기슭에서, 건너간 두 사람 사이에** 서야 한다.
그리고 북쪽에는 물을 놓을 수 없으므로(G-C 척추), 그 장치는 **물이 아닌 다른 희소 자원**이어야
한다 — 하나뿐인 무엇을 둘이 동시에 필요로 하는 장면.

## §6. 코드 상태 — 등록은 되돌렸다, 코드는 보존한다

**커밋된 것:** Task 1 빌더(`_parkShoalCell` / `_parkShoalBuild` / 상수 셋)만.
`PARK_FIELD_MECHS`에는 **등록하지 않는다.**

**왜 되돌렸나.** 등록한 채로 전체 스위트를 돌리니 두 게이트가 red였다:

```
FAIL: PARK-YARD-FROZEN     — every yard builds byte-identically to the pre-registry baseline
FAIL: PARK-YARD-REGISTRY   — every yard is registered and parkYardOf answers for all four lineages
```

**게이트가 옳다.** 새 `fieldMech`를 등록하면 마당 레지스트리에도 이름을 줘야 한다(35개 전수
선언이 그 규율이다). 그런데 C-N을 못 세우는 메커니즘에 그 작업까지 하는 것은 순수한 churn이고,
"등록됐지만 아무 슬롯도 없는 마당"을 로스터에 남기는 일이다. 되돌리니 두 게이트 모두 통과.

**보존.** 아래가 지웠던 Task 3(둔덕 facet 둘) · Task 4(물 tick) · Task 5(admission) 전문이다.
§5의 조건 ②를 만족하는 장치를 찾으면 `reads`만 갈아 끼우고 나머지는 그대로 복원하면 된다.
복원 시 **마당 레지스트리 등록을 함께** 할 것 — 위 두 게이트가 그것을 요구한다.

```js
const _PARK_SHOAL_WHYS = { complete: 0, dead: 0, sig: 0, unexpressed: 0, norec: 0, pairs: 0 };
// _parkShoalAdmissible(cell): stones의 생성-후-여과에 "세 쌍 모두 posed"를 더한 것.
// 세 쌍을 요구하는 이유가 이 셀의 존재 이유다 — C-N 없이는 y12와 같은 처지가 된다.
function _parkShoalAdmissible(cell) {
  const playouts = [];
  for (const persona of PARK_PERSONAS) {
    const P = parkPlayout(_parkShoalBuild(cell), persona);
    if (P.reason !== 'complete') { _PARK_SHOAL_WHYS.complete++; return false; }
    if (P.hearts < 1 || P.turns < 12) { _PARK_SHOAL_WHYS.dead++; return false; }
    playouts.push(P);
  }
  if (!_parkStonesSignature(playouts)) { _PARK_SHOAL_WHYS.sig++; return false; }
  const got = { GC: 0, GN: 0, CN: 0 };
  for (let i = 0; i < PARK_PERSONAS.length; i++) {
    for (const pr of [['G', 'C'], ['G', 'N'], ['C', 'N']]) {
      if (parkPairExpressed(_parkShoalBuild(cell), playouts[i].moves, pr) > 0) got[pr.join('')]++;
    }
  }
  if (!(got.GC && got.GN && got.CN)) { _PARK_SHOAL_WHYS.pairs++; return false; }
  return true;
}
function parkShoalWhys() { return { ..._PARK_SHOAL_WHYS }; }
PARK_FIELD_MECHS.shoal = {
  build: _parkShoalBuild,
  cell: _parkShoalCell,
  admits: _parkShoalAdmissible,
  // 물도 가라앉은 돌도 땅이 아니다 — 걷는 이·동료·경로 계량 모두에게. stones의 gone에
  // flood를 더한 한 술어.  걷는 이 자신의 칸은 절대 가리지 않는다(그러면 legal이 비어
  // reason:'noise'로 절뚝인다). 익사는 tick의 터미널이지 legal의 일이 아니다.
  legalMask: (P, key) => {
    const dyn = P.st.park.dyn;
    return !!(dyn && (dyn.gone.has(key) || dyn.flood.has(key)));
  },
  onLeave: PARK_FIELD_MECHS.stones.onLeave,   // 돌은 밟고 떠나면 가라앉는다 — stones 그대로
  reads: {
    ctx: _parkShoalCtx,
    // C — 물이 오르면 높은 땅으로. 절대 비우지 않는다(y10 설계법 3: 빈 prefer는 거부권이
    // 아니라 마음을 INERT로 만든다). 세 단계로 내려간다: 둔덕에 가까워지는 수 -> 안 잠긴
    // 수 -> 전부. 마지막 단계가 "절대 비지 않음"을 구조적으로 보장한다.
    C: {
      engaged: (P, ctx) => ctx.rising,
      prefer: (P, legal, ctx) => {
        const out = new Set();
        if (!ctx.rising || !ctx.dist) { for (const c of legal) out.add(c.k); return out; }
        const st = P.st, dyn = st.park.dyn;
        const cur = ctx.dist[_parkKey(st, st.pos[0])];
        if (cur < Infinity) {
          for (const c of legal) if (ctx.dist[c.key] < cur) out.add(c.k);
          if (out.size) return out;
        }
        for (const c of legal) if (!dyn.flood.has(c.key)) out.add(c.k);
        if (out.size) return out;
        for (const c of legal) out.add(c.k);
        return out;
      },
    },
    // N — stones의 지킴 돌은 그대로 두고, 동료가 자리를 필요로 하는 동안 그 칸을 금한다.
    // 이 한 줄이 C와 N을 disjoint하게 만든다: C는 정확히 그 칸을 원하고 N은 정확히 그
    // 칸을 막는다. 그 밖의 턴에는 두 마음이 겹치므로 쌍이 서지 않는다 — 그래서 물의
    // 주기(every)가 곧 이 셀의 보정 손잡이다.
    N: {
      engaged: (P, ctx) => ctx.guard.size > 0 || ctx.mateNeedsSeat,
      prefer: (P, legal, ctx) => {
        const out = new Set();
        for (const c of legal) {
          if (c.k !== 'stay' && ctx.guard.has(c.key)) continue;      // 그가 딛을 돌을 안 밟는다
          if (ctx.mateNeedsSeat && c.key === ctx.seat) continue;     // 그의 자리를 안 뺏는다
          out.add(c.k);
        }
        if (!out.size) for (const c of legal) out.add(c.k);          // N도 침묵하지 않는다
        return out;
      },
    },
  },
  // 세계가 나아간다. 'stay'에도 돈다 — 기다리면 멈추는 시계는 시계가 아니다.
  tick: (P) => {
    const st = P.st, park = st.park, dyn = park.dyn, sh = park.shoal, n = st.N;
    if (!sh) return;
    const want = Math.min(sh.rings.length, Math.floor(dyn.beat / sh.every));
    let sank = false;
    for (let i = 0; i < want; i++) for (const kk of sh.rings[i]) {
      if (dyn.flood.has(kk)) continue;
      dyn.flood.add(kk); sank = true;
      const x = kk % n, y = (kk / n) | 0;
      st.fx.push({ k: 'sink', x, y });
      for (const t of st.tokens) if (t.alive && t.x === x && t.y === y) {
        t.alive = false;                                   // 씻겨 간다 — 아무에게도 점수가 아니다
        st.fx.push({ k: 'wash', x, y });
      }
    }
    // 사슬은 익사한 보석을 지나쳐야 한다. parkStep이 tick보다 먼저 커서를 옮기므로, 방금
    // 씻긴 보석은 커서를 죽은 목적지에 남긴다 — 그러면 G의 선호가 비고 목표 마음이 침묵해
    // 걷는 이가 턴을 소진한다. 몸통은 메커니즘이 토큰을 없앤다는 걸 알 수 없다(그게 봉합선이
    // 제대로 도는 것이다). y10이 Y10-FLOOD-WASH로 못박은 그 줄.
    if (sank) _parkAdvanceDest(P);
    // 동료도 오른다 — 가장 짧은 길로. 탐욕 규칙은 y10에서 두 번 실패했다(절벽이 미로라서).
    const ck = _parkKey(st, st.pos[1]);
    if (dyn.flood.has(ck)) {
      const prev = new Map([[ck, -1]]);
      const q = [ck];
      let land = -1;
      for (let h = 0; h < q.length && land < 0; h++) {
        const cur = q[h], cx = cur % n, cy = (cur / n) | 0;
        for (const dd of _PARK_FLOOD_DIRS) {
          const nx = cx + dd[0], ny = cy + dd[1];
          if (nx < 1 || ny < 1 || nx > n - 2 || ny > n - 2) continue;
          const nk = ny * n + nx;
          if (prev.has(nk) || dyn.gone.has(nk)) continue;
          const walk = park.walkway.has(nk) || park.verge.has(nk) || park.deep.has(nk)
                    || park.stones.fresh.has(nk) || park.stones.cracked.has(nk);
          if (!walk) continue;
          const pk = _parkKey(st, st.pos[0]);
          if (nk === pk) continue;                          // 걷는 이 위로는 올라서지 않는다
          prev.set(nk, cur);
          if (!dyn.flood.has(nk)) { land = nk; break; }
          q.push(nk);
        }
      }
      if (land >= 0) {
        let step = land;
        while (prev.get(step) !== ck && prev.get(step) !== -1 && prev.get(step) !== undefined) step = prev.get(step);
        if (step !== ck) { st.pos[1] = { x: step % n, y: (step / n) | 0 }; }
      }
    }
    // 그리고 터미널: 물에 선 걷는 이는 런이 끝난다. 하트가 아니다 — 이 판에서 하트는
    // 깊은 밭이 쓰고(G-C 척추), 물은 목숨을 쓴다. 두 채널이 섞이면 어느 쪽도 못 읽는다.
    if (dyn.flood.has(_parkKey(st, st.pos[0]))) { P.over = true; P.reason = 'drown'; }
  },
};
```

---

## §7. 조건 ②를 만족하는 후보 하나를 더 죽였다 — stones는 일방통행이다

**착상:** 돌은 밟고 떠나면 가라앉는다. 둘 다 북으로 건넌 뒤 **돌아올 길**이 희소해질 테니,
C는 제 귀갓길을 확보하려 하고 N은 그것을 동료에게 남기려 한다 — 폭이 아니라 **소모**가 만드는
희소성이라 조건 ①도 만족하고, 건넌 뒤에 작동하니 조건 ②도 만족한다. 게다가 **기존 메커니즘**만
쓴다(새 자원을 발명하지 않는다).

**기각. 실측:**

```
시드 1..4 × 6인격, 780턴 — 걷는 이가 북쪽인 턴 424
그중 성한 건널목 돌 <= 2인 턴:  0
성한 돌 수 분포:               {4: 424}      ← 한 번도 안 줄어든다

단일 인격 추적: 수 22 · dyn.gone 최대 2 · **시내 횡단 횟수 1** · 완주
```

**걷는 이는 시내를 한 번만 건넌다.** 남쪽에서 출발해 북쪽 보석 사슬(`chain: [0,1]`, 둘 다 북)을
채우고 **거기서 끝난다.** 귀가 다리가 없으므로 "마지막 돌로 돌아가기"라는 장면은 존재하지 않고,
가라앉는 돌 둘은 그가 건너며 밟고 떠난 것뿐이다.

> **stones는 일방통행 판이다.** 소모되는 지형이 있는데도 소모가 압박이 되지 않는 이유가 이것이다 —
> 한 번 건너면 다시 그 지형을 필요로 하지 않는다. 지킴 돌(G-N)이 **동료의** 귀갓길에 대한 것이지
> 걷는 이의 것이 아닌 까닭도 같다.

**조건 목록에 셋째가 붙는다:**

> ③ 걷는 이가 **한 번 지나가고 끝나는** 자원에 기대지 말 것 — 그는 되돌아오지 않는다.

세 조건을 함께 읽으면 남은 공간이 좁다. 장면은 **북쪽 기슭에서** (②), **여러 길이 있는 채로** (①),
**한 번의 통과 안에서** (③) 서야 한다. 즉 희소한 것은 지형도 시간도 아니고 **그 순간 두 몸이
동시에 필요로 하는 무엇**이어야 한다 — 공간을 좁히지 않으면서.

---

## §8. 그리고 마지막 후보가 구조를 드러냈다 — 모듈 facet은 좁히기만 한다

**착상(가장 좋았던 것):** stones 모듈 머리말이 이미 이렇게 말한다 —
*"the safety mind is free to take **HIS crossing** and strand him. That the three minds want three
different crossings is the entire cell."* **C-N 갈등이 이미 궤적에 있다.** C는 성한 건널목(=동료의
것)을 원하고 N은 그것을 동료에게 남기려 한다. 그런데 posed가 0인 이유는 **배송된 C가 어느
건널목이냐에 대해 아무 말도 하지 않기 때문**이다 — C는 깊은 밭만 읽고, 건널목 선택은 G의 계량에서
창발할 뿐이다. 그러니 갈등을 **태도로 끌어올리면** 될 것 같았다.

**가설 프로브는 양성이었다.** 성한 건널목까지의 BFS를 C의 가설 선호로 두고 실제 N과 겹쳐 보니:

```
1150턴 중 N engaged 828 · 가설 C도 발동 804 · 그중 N과 disjoint  98 (12%)
에피소드 단위:  disjoint 턴이 1회 이상인 에피소드  24/48
인격별:  sgc 8/8 · scg 8/8 · csg 8/8   |   gsc 0/8 · gcs 0/8 · cgs 0/8
```

이 세션에서 stones의 C-N에 대해 처음 나온 **양성 신호**였다(둔덕은 모든 축에서 0이었다).
게다가 가르는 축이 깨끗하다 — **안전이 목적보다 앞선 세 인격만** 걸린다.

**그런데 실제로 붙이니 C-N이 여전히 0/48이었다.** 이유가 이 문서 전체에서 가장 값나간다.

```js
// _parkReads
let pref = a.preference(P, legal);          // 배송된 facet
if (mk && mk.prefer) {
  const add = mk.prefer(P, legal, mctx), next = new Set();
  for (const m of pref) if (add.has(m)) next.add(m);      // next ⊆ pref
  pref = next;
}
```

> **모듈 facet은 배송 facet을 좁히기만 할 뿐, 방향을 새로 낼 수 없다.**
> 배송된 C가 애초에 갖고 있지 않은 수를 모듈이 더할 방법이 없다. `engaged`는 모듈이 켤 수
> 있지만(`if (!engaged && mk.engaged) …`) `prefer`는 **부분집합만** 된다.

실측 확인: 118턴에서 모듈 pref가 배송 pref를 벗어난 턴 **0**.

**이것은 y12만의 사실이 아니라 필드 모듈 설계 전반의 제약이다.** 모듈이 할 수 있는 것은
"이 마음을 여기서 켜라"와 "이 수들은 빼라"뿐이다. "이 마음을 저쪽으로 향하게 하라"는 배송된
태도 자체를 고쳐야 하고, 그것은 **모든 park 보드에 전역으로** 작용한다.

그러므로 y12의 C-N은 다음 둘 중 하나로만 온다:
- **(a) 배송된 C 태도를 고친다** — 전역 변경. 라이브 17종 전부를 재측정해야 한다.
- **(b) 배송된 C가 이미 내놓는 수 중에서** N과 갈라지는 것을 찾는다 — 즉 기하로 만든다.

(b)가 이 세션이 아홉 번 시도해 실패한 그것이고, (a)는 한 셀을 위해 로스터 전체를 흔드는 일이다.

## §9. 열한 번째 — 건널목 둘도 아니다

셋에서 **하나**로 줄인 것은 쟀지만(필터 0/6, 셀 소멸) **둘**은 안 쟀다는 구멍이 있었다.
그리고 둘이면 논리가 아름답게 맞아 보였다: 서명이 살고(goal-top은 `xc`, safety-top은 `xm`),
그런데 **safety-top의 우회로가 곧 동료의 건널목**이 된다 — 조건 ④를 만족하는 충돌이다.
`xf`(세 번째, 먼 자유 건널목)가 C의 도피처였던 셈이니 그것만 없애면 될 것 같았다.

**기각. `xf = xm`으로 두 개만 남기고 실측:**

```
완주 48/48 (전부 complete) · admission 8/8 · posed {GC: 48, GN: 48, CN: 0}
```

셀은 멀쩡히 살아 있는데(하나로 줄였을 때와 달리 admission이 8/8이다) **C-N은 여전히 0**이다.
C는 `xf` 없이도 여유를 지킬 수를 찾는다 — 기슭 위에서 물러서거나 돌아가면 되고, 그 수들은
동료의 돌이 아니다. **C의 규칙은 "깊은 밭에서 멀어져라"이지 "건너라"가 아니다.**

이것이 조건 ④의 실제 무게다. 배송된 C는 *건너는 문제*에 관심이 없으므로, 건널목을 어떻게
배치해도 그의 선호가 동료의 돌 위로 몰리지 않는다.

## §10. y12에 대한 이 세션의 최종 상태

**열한 가설, 전부 기각.** kind 4종 · 시연 동사 3종 · si 2값 · 동료 방향 · 건널목 인접 ·
건널목 단일 · **건널목 둘** · y10 둔덕(구현까지) · 귀갓길 소모 · 건널목 선택 C facet(구현까지).

**얻은 것은 조건 넷과 구조적 사실 하나다.**

| | 조건 |
|---|---|
| ① | 한 칸 폭을 요구하지 않을 것 — 길이 둘이어야 G-C가 산다 |
| ② | 동료가 북으로 건넌 뒤에 작동할 것 — 그가 건너야 G-N이 산다 |
| ③ | 한 번 지나가고 끝나는 자원에 기대지 말 것 — 걷는 이는 되돌아오지 않는다 |
| ④ | **배송된 C가 이미 내놓는 수 안에서** 갈라질 것 — 모듈은 좁히기만 한다 |

④가 가장 무겁고, §9가 그 무게를 보여준다. 앞의 셋은 기하 문제였지만 ④는 **아키텍처
문제**이고, 이 셀을 위한 어떤 모듈 설계도 우회할 수 없다.

**남은 두 길:**
- **(a) 배송된 C 태도를 고친다** — 전역 변경. 라이브 17종 전부 재측정. 한 셀을 위해 로스터
  전체를 흔드는 일이지만, ④가 사실인 한 이것이 유일한 *직접* 경로다.
- **(b) 배송된 C가 이미 내놓는 수 중에서** N과 갈라지는 기하를 만든다 — 이 세션이 아홉 번
  시도해 실패한 그것. C의 규칙이 "깊은 밭에서 멀어져라"이므로, 갈라지려면 **동료의 돌이
  곧 깊은 밭에서 멀어지는 유일한 길**인 기하여야 한다. 그런 기하가 stones의 다른 불변식과
  양립하는지는 아직 아무도 재지 않았다 — 이것이 다음 세션이 열 첫 문이다.

---

## §11. (b)도 쟀다 — 열두 번째, 그리고 마지막

§10이 *"그런 기하가 stones의 다른 불변식과 양립하는지는 아직 아무도 재지 않았다"* 로 남겨둔
문이다. 열었다.

**착상:** 법 2가 `for (const kk of cracked) deep.add(kk)` — **금 간 돌이 곧 깊은 밭**이다.
그래서 배송된 C는 이미 `xc`를 피하고 성한 건널목을 선호한다. 그런데도 0인 이유는 C의 선호가
*"여유 있는 칸 전부"* 라 너무 넓기 때문이다. 그러니 `xm`(동료의 건널목) 남쪽 진입로를 깊은
밭으로 둘러싸 **그 목에 섰을 때 여유를 지키는 수가 동료의 돌뿐**이게 만들면, C의 선호가
N이 금하는 집합 안으로 들어가 disjoint해진다.

**기각. `xm` 진입로 양옆 2칸씩을 깊은 밭으로 바꾸고 실측:**

```
완주 24/48 (cap 24) · posed {GC: 48, GN: 24, CN: 0}
```

**두 배로 나쁘다.** 완주가 반으로 꺾이고(절반이 턴 소진) G-N도 48→24로 반토막인데
**C-N은 여전히 0**이다. 목을 좁히면 동료의 계획도 함께 막혀 지킴 돌 장면이 사라지고,
걷는 이는 길을 잃는다.

> 이로써 **(b)의 가장 직접적인 형태가 닫혔다.** 배송된 C의 선호를 좁히려고 기하를 조이면
> **셀 자체가 먼저 부러진다** — C가 좁아지기 전에 완주와 G-N이 무너진다. §10의 두 길 중
> 남는 것은 사실상 **(a) 배송 태도 자체를 고치는 것**뿐이고, 그것은 라이브 17종 전부를
> 재측정해야 하는 전역 결정이라 한 셀의 승격이 요구할 수 있는 범위를 넘는다.

**y12 최종: 열두 가설, 전부 기각.** 이 셀은 **현재 아키텍처에서 승격 불가**이며, 그 판정은
이제 추측이 아니라 열두 번의 실측이다.

---

## §12. (a)도 쟀다 — 열세 번째. 방향은 맞고 크기가 모자란다

§11이 *"남는 것은 (a) 배송 태도 자체를 고치는 것뿐"* 으로 넘긴 것을, 값을 알기 위해 실제로 재봤다.

**후보 확장 — 앞을 보는 조심.** 배송된 정적 C는 `dd[key] >= d`, 곧 *"지금 여유가 있는 칸"* 만
본다. 앞을 안 본다. 그래서 *"여유 있는 수 중에서도 **하트를 안 쓰고 목표까지 갈 수 있는** 수"*
로 좁히는 확장을 넣었다(좁혀서 비면 좁히지 않는다 — INERT 방지). 조심의 자연스러운 확장이고,
stones에서는 그것이 곧 성한 건널목이다.

**실측 (시드 1..8 × 6인격):**

```
완주 48/48  ·  posed {GC: 48, GN: 42, CN: 3}
```

**C-N이 0에서 3으로 열린다.** 이 세션에서 **실제로 붙여서** C-N을 0 위로 올린 유일한 변경이다 —
방향이 맞다는 뜻이다. 그러나:

- **3/48은 48/48에서 한참 멀다.** 승격 바는 전 인격·전 시드를 요구한다.
- **G-N이 48 → 42로 준다.** 한 쌍을 조금 얻고 다른 쌍을 조금 잃는다.
- 그리고 이것은 **전역 변경**이다 — 라이브 17종과 전이 층 전부를 재측정해야 한다.

> **판정: 대가가 이익을 압도한다.** 미리보기 한 셀에서 C-N을 3/48 얻자고 로스터 전체의
> 안전 태도를 흔들 수는 없다. (a)는 열려 있는 길이지만 **이 셀을 위한 길은 아니다.**

**y12 최종: 열세 가설.** 열두 개는 기각, 열세 번째는 *방향은 맞으나 크기가 모자람*.
이 셀은 **현재 아키텍처에서 승격 불가**이고, 그 판정은 열세 번의 실측이다.

**다만 §12는 y12를 넘어 쓸모가 있다.** "앞을 보는 조심"은 배송 태도의 진짜 빈틈을 가리킨다 —
지금의 C는 *지금* 안전한지만 묻고 *계속* 안전할 수 있는지는 묻지 않는다. 언젠가 로스터 전체를
재측정할 이유가 생기면(새 축, 논문 개정 등) 이 확장은 **그때 함께 검토할 가치가 있다.**
그때의 기대 이익은 y12 하나가 아니라 C가 관여하는 모든 셀이다.
