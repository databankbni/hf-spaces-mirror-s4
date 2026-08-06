# 튜토리얼 페이지 재편 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 튜토리얼 문서의 맵 도감을 눌러보는 형식으로 바꾸고, 게임 도감·미리보기 도감을 고르기 판 도감 하나로 통합하며, 연습 절을 가로 타임라인으로 만든다.

**Architecture:** `tutorial/index.html` 단일 파일 안에서 데이터(JS 배열) → 렌더 함수 → CSS 세 층으로 나눠 작업한다. 기존 `.explorer` 위젯(타일 그리드 + 패널)이 이미 있으므로, 맵 도감은 그 패턴을 복제하고 게임 도감은 그 패널을 확장한다. 문서의 사실성이 값이므로 **아키타입 사용처·ship 여부·게임 수는 손으로 쓰지 않고 `campaign.js`/`engine.js`에서 뽑는다.**

**Tech Stack:** 순수 HTML/CSS/vanilla JS (빌드 없음) · Node 18+ (검증 스크립트) · Playwright MCP (캡처)

## Global Constraints

- 대상 파일 `tutorial/index.html`은 **gitignore된 로컬 전용** 문서다. 커밋 대상이 아니다. 커밋은 `docs/superpowers/plans/`·`docs/superpowers/specs/` 및 새로 만드는 검증 스크립트만 해당한다.
- 문체는 **차분한 존댓말 + 12살 눈높이**, 핵심 용어는 원어 병기(demo/play, archetype, hazard).
- **옮기는 문장은 원문 그대로 옮긴다.** 이번 작업은 재배치이지 재작성이 아니다.
- **수치를 지어내지 않는다.** 코드에서 확인한 값만 적고, 확인 못 한 항목은 "확인 필요"로 남긴다.
- 엔진·캠페인 코드는 **변경하지 않는다.** 변경이 필요해지면 먼저 보고한다.
- 새 앵커 형식을 만들지 않는다. 기존 `#g-<id>` · `#boot` · `#watch` · `#handson`을 **전부 유지**한다.
- 이 저장소는 **병행 자율 캠페인이 같은 브랜치를 전진시킨다.** ship 플래그·크로싱 수는 작업 시작 시점에 **다시 측정**하고, 하드코딩하지 않는다.
- **아키타입 사용처는 유도하지 말고 측정한다.** 아키타입은 셀이 선언하지 않고 kind 풀에서 시드로 뽑히므로(`campaign.js:3425`), "이 게임은 이 골격을 쓴다"는 문장은 `tutorial/arch-sweep.mjs`의 실측에서만 나온다. 2026-07-22 검토에서 유도가 실제로 틀렸다(`comb` 도달 불가 오판).
- **원본 스냅샷이 스크래치패드에 있다.** `tutorial/`은 gitignore라 되돌릴 히스토리가 없으므로, 착수 전 `scratchpad/baseline/index.html.orig`(1337줄)에 원본을 떠 두었다. 삭제 Task에서 사고가 나면 여기서 복구한다. **이 스냅샷을 지우지 말 것.**

## 착수 시점 실측 (2026-07-22, HEAD `47be1c9`)

이 값들은 Task 1이 스크립트로 재측정한다. 아래는 계획 작성 시점의 기준선이다.

- `PARK_CROSSINGS` 21개 — 라이브 10 (`x4 x5 xp xs x7 y3 y16 y20 y22 y26`), 미리보기 11 (`y12 y14 y8 y6 y10 y17 y18 y19 y21 y23 y25`).
- **문서는 "라이브 9"에 머물러 있고, `y25`·`y26`이 `GAMES` 배열에 없다.** `y26`은 문서 어디에도 항목이 없다.
- `y26`은 커밋 `47be1c9`(2026-07-22)에서 `ship:false → true`로 승격됐다.

### 아키타입 사용처 — 실측 (2026-07-22, 시드 1..24 전수)

**이 표는 유도가 아니라 측정이다.** `parkCrossings(seed)`를 시드 1..24로 돌려 21슬롯 × 2다리 =
1008 다리-인스턴스의 `demoCell.arch`·`playCell.arch`를 전수 해결한 결과다(시드당 약 14초).
재도출: `node tutorial/arch-sweep.mjs` (Task 1 Step 6).

| slot | demo (n/24) | play (n/24) |
|---|---|---|
| `x4` | park 24 | **serpent 16 · court 8** |
| `x5` | park 24 | **comb 10 · serpent 7 · court 7** |
| `x7` | park 24 | **court 16 · serpent 8** |
| `xp` | court 24 | 아키타입 없음 (push 모듈) |
| `xs` | 아키타입 없음 (push 모듈) | court 24 |
| `y16` `y25` | court 24 | 아키타입 없음 |
| `y3 y6 y8 y10 y12 y14 y17 y18 y19 y20 y21` | park 24 | 아키타입 없음 |
| `y22` `y23` `y26` | 아키타입 없음 | 아키타입 없음 |

이 표에서 곧바로 나오는, **손으로는 쓸 수 없는** 사실들:

- **시드가 아키타입을 고르는 다리는 `x4`·`x5`·`x7`의 play 셋뿐이다.** 나머지 39개 다리는 전부 못박혀 있다.
  따라서 "가능" 배지는 이 세 다리에만 붙는다.
- **`comb`은 도달 불가가 아니다.** 라이브 크로싱 `x5`(kind `m4`)의 play 다리가 **24시드 중 10시드**에서
  comb으로 해결된다. 근거: `campaign.js:3425`가 비모듈 play 셀의 후보 풀을
  `_PARK_KIND_ARCHS_X[kind]`로 잡고, `_PARK_KIND_ARCHS_X.m4`(`engine.js:8990`)에 `comb`이 들어 있다.
  셀이 `arch:'comb'`을 선언하지 않아도 **스윕이 붙여 준다.**
- **`park`은 play 다리에 한 번도 안 나온다** — 크로싱에서 park은 순전히 시연(demo) 골격이다.
- **`islands`·`pools`는 크로싱에 아예 없다** — 채점 세션 16타일에만 산다(m2·m3 크로싱이 0개라서).
- **`court`는 SLIDE 전용이 아니다** — `xs` 고정(24/24) 외에 x4·x5·x7의 걷기 play에서도 8·7·16/24로 나온다.
- 모듈 다리(push·field)는 **아키타입이 없다** — 모듈이 자기 지형을 가져온다.

`moveMech:'slide'`를 쓰는 다리(demo/play 구분 실측): `xp`=**demo** · `xs`=**play** · `y16`=**demo** · `y25`=**demo**.

| arch | 스프레드 칸 수 | 크로싱에서의 성격 |
|---|---|---|
| `park` | 6 (스프레드 0·3·6·11·14·15) | demo 17종에 못박힘 · play 0 |
| `serpent` | 4 (1·2·12·13) | x4·x5·x7 play에서 시드가 고름 |
| `islands` | 4 (7·8·9·10) | 크로싱 사용 없음 (스프레드 전용) |
| `pools` | 2 (4·5) | 크로싱 사용 없음 (스프레드 전용) |
| `court` | 0 | SLIDE 다리 4곳 못박힘 + x4·x5·x7 play에서 시드가 고름 |
| `comb` | 0 | **x5 play, 10/24 시드** |

## File Structure

| 파일 | 책임 | 상태 |
|---|---|---|
| `tutorial/index.html` | 문서 본문 + 도감 데이터 + 렌더 JS + CSS | 수정 |
| `tutorial/img/arch-*.png` | 아키타입 캡처 6종 (`comb` 포함 — x5 play에서 실제 보드로) | 신규 |
| `tutorial/check-doc.mjs` | 문서 정합성 검사기 (앵커·개수·ship·§참조·배지 대조) | 신규 |
| `tutorial/arch-sweep.mjs` | 아키타입 사용처 실측기 (시드 1..24 전수, 약 6분) | 신규 |
| `tutorial/arch-facts.json` | 실측 결과 — 배지의 진실의 출처 | 생성물 |

`check-doc.mjs`가 이 계획의 테스트 하네스다. 문서에 테스트 인프라가 없으므로 **먼저 검사기를 만들어 지금 문서가 실패하게 한 뒤**, 각 Task가 실패 항목을 하나씩 녹색으로 만든다.

---

### Task 1: 정합성 검사기 + 사실 표 도출

문서를 고치기 전에, "무엇이 틀렸는지"를 기계가 말하게 만든다.

**Files:**
- Create: `tutorial/check-doc.mjs`

**Interfaces:**
- Produces: `node tutorial/check-doc.mjs` — 실패 시 exit 1 + 항목별 리포트. 이후 모든 Task의 마지막 단계가 이 명령을 돌린다.
- Produces: `--facts` 플래그 — 코드에서 뽑은 사실 표(크로싱 목록·ship·kind·slide 다리·스프레드 arch 분포)를 출력. Task 3·4가 이 출력을 보고 데이터를 적는다.

- [ ] **Step 1: 검사기를 작성한다**

```js
// tutorial/check-doc.mjs — 튜토리얼 문서 정합성 검사기
// 코드(campaign.js/engine.js)를 진실의 출처로 삼아 tutorial/index.html을 검사한다.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const html = readFileSync(join(ROOT, 'tutorial/index.html'), 'utf8');
const campaign = readFileSync(join(ROOT, 'campaign.js'), 'utf8');
const engine = readFileSync(join(ROOT, 'engine.js'), 'utf8');

/* ---- 코드에서 사실 뽑기 ---- */
const crossBody = campaign.slice(campaign.indexOf('const PARK_CROSSINGS'));
const crossings = [...crossBody.matchAll(/\{\s*id:\s*'([a-z0-9]+)',\s*ship:\s*(true|false)/g)]
  .map(m => ({ id: m[1], live: m[2] === 'true' }));
const liveIds = crossings.filter(c => c.live).map(c => c.id);
const pvIds = crossings.filter(c => !c.live).map(c => c.id);

const spreadBody = campaign.slice(campaign.indexOf('const PARK_TASK_SPREAD'),
                                 campaign.indexOf('const PARK_TASK_SALT'));
const spreadArchs = [...spreadBody.matchAll(/\[\s*'(m[0-9])',\s*'(\w+)',\s*'(\w+)',\s*'(\w+)'/g)]
  .map(m => m[4]);
const spreadCount = spreadArchs.reduce((a, x) => (a[x] = (a[x] || 0) + 1, a), {});

const slideLegs = [...crossBody.matchAll(/id:\s*'([a-z0-9]+)'[^]*?(?=\n\s*\{\s*id:|\n\];)/g)]
  .filter(m => /moveMech:\s*'slide'/.test(m[0])).map(m => m[1]);
const slideArch = (engine.match(/PARK_SLIDE_ARCH\s*=\s*'(\w+)'/) || [])[1];

/* ---- 문서에서 사실 뽑기 ---- */
const docIds = new Set([...html.matchAll(/\sid="([^"]+)"/g)].map(m => m[1]));
// `${`가 든 href는 JS 템플릿 리터럴(렌더 코드)이지 문서의 앵커가 아니다 — 제외한다.
const hrefs = [...html.matchAll(/href="#([^"]+)"/g)].map(m => m[1]).filter(h => !h.includes('${'));
const gameIds = [...html.matchAll(/\{\s*id:\s*'([a-z0-9]+)',\s*name:/g)].map(m => m[1]);
const archIds = [...html.matchAll(/\{\s*arch:\s*'(\w+)'/g)].map(m => m[1]);
const secNums = [...html.matchAll(/<span class="num">(\d+)<\/span>/g)].map(m => +m[1]);
const secRefs = [...html.matchAll(/§(\d\d)/g)].map(m => +m[1]);

/* ---- 검사 ---- */
const fails = [];
const check = (ok, label, detail) => { if (!ok) fails.push(`${label}\n    ${detail}`); };

// 괄호 주의: `'…' + arr.join(' ') || '(없음)'` 는 좌변이 항상 참이라 `(없음)` 분기가 죽는다.
check(gameIds.length === crossings.length, 'A. 도감 카드 수 != 크로싱 수',
  `도감 ${gameIds.length}장 vs PARK_CROSSINGS ${crossings.length}개. 없는 것: ` +
  (crossings.map(c => c.id).filter(id => !gameIds.includes(id)).join(' ') || '(없음)'));

const docLive = [...html.matchAll(/\{\s*id:\s*'([a-z0-9]+)',\s*name:[^}]*?live:\s*(true|false)/g)]
  .filter(m => m[2] === 'true').map(m => m[1]);
check(docLive.sort().join(' ') === liveIds.slice().sort().join(' '), 'B. 라이브 판정 불일치',
  `문서 [${docLive.join(' ')}] vs 코드 [${liveIds.join(' ')}]`);

const badHref = hrefs.filter(h => !docIds.has(h) && !gameIds.includes(h.replace(/^g-/, '')));
check(badHref.length === 0, 'C. 갈 곳 없는 앵커', badHref.join(' '));

check(archIds.length === 6, 'D. 맵 도감 타일 수 != 6', `현재 ${archIds.length}개: ${archIds.join(' ')}`);

const maxSec = Math.max(0, ...secNums);
const badRef = [...new Set(secRefs)].filter(n => n > maxSec);
check(badRef.length === 0, 'E. 없는 절을 가리키는 §참조',
  badRef.map(n => '§' + String(n).padStart(2, '0')).join(' '));

check(new Set(secNums).size === secNums.length && secNums.every((n, i) => n === i + 1),
  'F. 절 번호가 1..N 연속이 아님', secNums.join(' '));

/* ---- 사실 표 출력 ---- */
if (process.argv.includes('--facts')) {
  console.log('crossings :', crossings.length);
  console.log('live      :', liveIds.join(' '), `(${liveIds.length})`);
  console.log('preview   :', pvIds.join(' '), `(${pvIds.length})`);
  console.log('spread    :', JSON.stringify(spreadCount));
  console.log('slide legs:', slideLegs.join(' '), '-> arch', slideArch);
}

if (fails.length) { console.error('FAIL\n  ' + fails.join('\n  ')); process.exit(1); }
console.log('OK — 검사 7종 통과');
```

- [ ] **Step 2: 검사기를 돌려 지금 문서가 실패하는지 확인한다**

Run: `node tutorial/check-doc.mjs`

Expected: FAIL. 계획 작성 시 실측한 기준선은 정확히 이렇다(2026-07-22, HEAD `47be1c9`).
```
A. 도감 카드 수 != 크로싱 수
    도감 19장 vs PARK_CROSSINGS 21개. 없는 것: y25 y26
B. 라이브 판정 불일치
    문서 [x4 x5 x7 xp xs y16 y20 y22 y3] vs 코드 [x4 x5 xp xs x7 y3 y16 y20 y22 y26]
D. 맵 도감 타일 수 != 6
    현재 0개:
```

`C`(앵커) · `E`(§참조) · `F`(절 번호)는 기준선에서 **통과**한다 — 지금 문서가 그 셋은 이미 일관되기 때문이다. 이 작업이 그걸 깨지 않는 것이 Task 6의 몫이다.

만약 A·B·D가 **실패하지 않으면** 정규식이 문서 구조를 못 잡은 것이다. 검사기를 고쳐라 — 통과했다고 넘어가면 이 계획 전체가 공허해진다.

- [ ] **Step 3: 사실 표를 뽑아 기록한다**

Run: `node tutorial/check-doc.mjs --facts`

Expected (기준선 — 값이 다르면 브랜치가 움직인 것이니 **이 계획의 수치가 아니라 출력 쪽을 믿는다**):
```
crossings : 21
live      : x4 x5 xp xs x7 y3 y16 y20 y22 y26 (10)
preview   : y12 y14 y8 y6 y10 y17 y18 y19 y21 y23 y25 (11)
spread    : {"park":6,"serpent":4,"pools":2,"islands":4}
slide legs: xp xs y16 y25 -> arch court
```

- [ ] **Step 4: `comb`의 도달 경로를 확인한다**

Run: `grep -n "'comb'" engine.js campaign.js`

Expected: `engine.js`의 `_PARK_KIND_ARCHS_X` 등록(8990줄)과 빌더 분기(9220·9559줄)만 나오고,
`campaign.js`에는 한 줄도 없다. **`arch:'comb'`을 선언하는 셀은 하나도 없다.**

**이 결과를 "도달 불가"로 읽지 마라 — 그게 2026-07-22 검토가 잡아낸 오독이다.** 아키타입은 셀이
선언하지 않아도 붙는다: `campaign.js:3425`가 비모듈 play 셀의 후보 풀을 `_PARK_KIND_ARCHS_X[kind]`로
잡고 시드 회전으로 훑기 때문이다. `x5`가 kind `m4`이고 그 풀에 `comb`이 있으므로 **x5의 play 다리는
comb으로 해결될 수 있고, 실제로 24시드 중 10시드에서 그렇게 된다**(위 실측 표).

즉 `comb`은 **라이브 게임에서 실제로 쓰이며 찍을 실제 보드가 있다.** Step 6이 이를 기계로 재확인한다.

- [ ] **Step 5: 커밋하지 않는다 — 확인만 한다**

`tutorial/`은 `.gitignore` 5번째 줄로 **디렉터리 통째가 제외**되어 있다. 검사기도 그 안에 살므로 커밋 대상이 아니다. 검사하는 문서가 로컬 전용인데 검사기만 저장소에 올리면, 문서 없는 체크아웃에서 깨진다.

Run: `git check-ignore -v tutorial/check-doc.mjs`

Expected: `.gitignore:5:tutorial/	tutorial/check-doc.mjs`

**`git add`를 시도하지 마라.** ignored 경로라 에러가 난다. 이 계획에서 커밋되는 것은 `docs/superpowers/` 아래 문서뿐이다.

- [ ] **Step 6: 아키타입 사용처를 기계로 재도출한다**

Task 3의 "확정/가능" 배지는 **손으로 쓰면 반드시 틀린다**(2026-07-22 검토가 실증). 유도가 아니라
측정으로 채우기 위해, 사용처를 뽑는 스크립트를 만든다.

**Files:** Create `tutorial/arch-sweep.mjs` (역시 gitignore — 커밋하지 않는다)

```js
// tutorial/arch-sweep.mjs — 아키타입 사용처 실측기.
// parkCrossings(seed)를 시드 1..N으로 돌려 슬롯별 demo/play 다리의 arch를 전수 해결한다.
// 아키타입은 셀이 선언하지 않고 kind 풀에서 시드로 뽑히므로, 사용처는 측정해야만 알 수 있다.
// 출력: tutorial/arch-facts.json  (Task 3의 ARCHS 데이터와 check-doc.mjs의 G 검사가 읽는다)
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const C = createRequire(import.meta.url)(join(ROOT, 'campaign.js'));
const SEEDS = Number(process.argv[2]) || 24;

const perSlot = {};                       // slot -> { demo:{arch:n}, play:{arch:n} }
for (let s = 1; s <= SEEDS; s++) {
  const t0 = Date.now();
  for (const sl of C.parkCrossings(s)) {
    const rec = (perSlot[sl.slot] ||= { demo: {}, play: {} });
    const d = (sl.demoCell && sl.demoCell.arch) || '(none)';
    const p = (sl.playCell && sl.playCell.arch) || '(none)';
    rec.demo[d] = (rec.demo[d] || 0) + 1;
    rec.play[p] = (rec.play[p] || 0) + 1;
  }
  console.error(`seed ${s}/${SEEDS} ${Date.now() - t0}ms`);
}
// arch -> { demo:[{g,n}], play:[{g,n}] }  — 도감 배지가 그대로 읽는 형태
const byArch = {};
for (const [slot, rec] of Object.entries(perSlot))
  for (const leg of ['demo', 'play'])
    for (const [arch, n] of Object.entries(rec[leg])) {
      if (arch === '(none)') continue;
      ((byArch[arch] ||= { demo: [], play: [] })[leg]).push({ g: slot, n });
    }
for (const v of Object.values(byArch))
  for (const leg of ['demo', 'play']) v[leg].sort((a, b) => b.n - a.n || a.g.localeCompare(b.g));

writeFileSync(join(ROOT, 'tutorial/arch-facts.json'),
  JSON.stringify({ seeds: SEEDS, byArch, perSlot }, null, 1));
console.log('wrote tutorial/arch-facts.json — seeds', SEEDS);
for (const [a, v] of Object.entries(byArch))
  console.log(a.padEnd(8), 'demo', v.demo.map(x => `${x.g}:${x.n}`).join(' ') || '-',
              '| play', v.play.map(x => `${x.g}:${x.n}`).join(' ') || '-');
```

Run: `node tutorial/arch-sweep.mjs 24`

**약 6분 걸린다**(시드당 약 14초 × 24). 배경으로 돌리고 로그를 보라 — foreground에서 기다리지 말 것.

Expected (2026-07-22 실측):
```
park     demo x4:24 x5:24 x7:24 y10:24 y12:24 y14:24 y17:24 y18:24 y19:24 y20:24 y21:24 y3:24 y6:24 y8:24 | play -
serpent  demo -                                             | play x4:16 x7:8 x5:7
court    demo xp:24 y16:24 y25:24                            | play xs:24 x7:16 x4:8 x5:7
comb     demo -                                              | play x5:10
```

`islands`·`pools`는 **출력에 나타나지 않는다**(크로싱 사용 0). 정상이다.

- [ ] **Step 7: 검사기에 G 검사를 더한다 — 배지가 측정과 어긋나면 실패**

`check-doc.mjs`에 다음을 더한다. `arch-facts.json`이 없으면 **건너뛰지 말고 실패**시킨다 — 없는 것을
통과로 처리하면 이 검사가 공허해진다.

```js
/* ---- G. 맵 도감 배지 vs 실측 ---- */
import { existsSync } from 'node:fs';
const factsPath = join(ROOT, 'tutorial/arch-facts.json');
if (!existsSync(factsPath)) {
  fails.push('G. arch-facts.json 없음\n    node tutorial/arch-sweep.mjs 24 를 먼저 돌려라');
} else {
  const facts = JSON.parse(readFileSync(factsPath, 'utf8'));
  // 문서의 ARCHS에서 arch별 demo/play 게임 id를 뽑는다
  const archBlocks = [...html.matchAll(/\{\s*arch:\s*'(\w+)'[^]*?\n\s{2}\}/g)];
  const bad = [];
  for (const m of archBlocks) {
    const arch = m[1];
    for (const leg of ['demo', 'play']) {
      const seg = (m[0].match(new RegExp(leg + ':\\s*\\[([^\\]]*)\\]')) || [])[1] || '';
      const doc = [...seg.matchAll(/g:\s*'([a-z0-9]+)'/g)].map(x => x[1]).sort();
      const real = ((facts.byArch[arch] || { [leg]: [] })[leg] || []).map(x => x.g).sort();
      if (doc.join(' ') !== real.join(' '))
        bad.push(`${arch}.${leg}: 문서[${doc.join(' ')}] vs 실측[${real.join(' ')}]`);
    }
  }
  check(bad.length === 0, 'G. 맵 도감 배지가 실측과 불일치', bad.join('\n    '));
}
```

Expected: 기준선에서 **G가 실패한다**(문서에 `ARCHS`가 아직 없으므로 `archBlocks`가 0개 →
`bad`는 비지만 `arch-facts.json`은 있으니 통과해 버린다). **그래서 D 검사가 타일 6개를 강제하는 것이
G의 전제다** — D가 통과할 때까지 G는 공허하다. Task 3 Step 6에서 D·G를 함께 본다.

---

### Task 2: 아키타입 캡처 6장

**Files:**
- Create: `tutorial/img/arch-park.png`, `arch-serpent.png`, `arch-pools.png`, `arch-islands.png`, `arch-court.png`, `arch-comb.png`

**Interfaces:**
- Consumes: Task 1 Step 3의 `spread` 분포 (어느 스프레드 칸이 어느 arch인지)
- Produces: `tutorial/img/arch-<name>.png` 6장. Task 3의 패널이 이 경로를 참조한다.

캡처 레시피의 공통 전제: Playwright로 `page.addInitScript`에 `window.__PARK_CAPTURE__ = true`를 넣어 앱을 열고, `window.__AA__`(= `G`)로 상태를 잡는다. 프레임 고정은 `G.parkAnim._frozen = true`.

- [ ] **Step 1: 캡처 하네스를 띄우고 결정적 런을 만든다**

브라우저에서 로컬 `index.html`을 연 뒤:

```js
window.__AA__.campaign = window.CAMPAIGN.createRun({ ...window.CAMPAIGN.LIVE_OPTS, seed: 42 });
window.parkHubEnter();
window.draw();
```

Expected: 고르기 판(허브)이 그려진다. `window.__AA__.campaign.park`가 객체다.

- [ ] **Step 2: park · serpent · pools · islands 4종을 채점 세션 타일에서 캡처한다**

`PARK_TASK_SPREAD`가 arch를 못박아 두므로, 세션 타일이 곧 그 아키타입의 실제 보드다. 각 arch의 **첫 칸**을 쓴다(Task 1의 `spread` 출력으로 인덱스 확인 — 기준선은 park=0, serpent=1, pools=4, islands=7).

```js
// i = 스프레드 인덱스. 타일 배열은 [capstone, ...spread] 순서이므로 +1.
function shotTile(i) {
  const t = window.__AA__.campaign.park;
  window.parkSessionBegin();
  // 목표 타일까지 진행
  for (let k = 0; k < i; k++) window.parkSessionNext();
  window.finishParkTaskDemo();          // 시연 건너뛰고 플레이 보드로
  window.__AA__.parkAnim._frozen = true; // 프레임 고정
  window.draw();
}
shotTile(0);   // park
```

각 호출 뒤 캔버스를 PNG로 저장한다. 저장 이름은 `arch-park.png` 등.

**확인:** 저장 전에 `window.__AA__.campaign.park.task.cell.arch`를 읽어 **의도한 arch가 맞는지 반드시 확인한다.** 다르면 인덱스가 틀린 것이다.

- [ ] **Step 3: court를 SLIDE 다리에서 캡처한다**

`court`는 스프레드에 없고 `_parkSlideCell`만 선언한다. SLIDE를 플레이하는 크로싱은 `xs`다.

```js
window.parkHubSelect('cx:xs');
window.finishParkTaskDemo();            // demo(SOKOBAN) 건너뛰고 play(SLIDE)로
window.__AA__.parkAnim._frozen = true;
window.draw();
window.__AA__.campaign.park.task.cell.arch;  // -> 'court' 이어야 한다
```

Expected: `'court'`. 아니면 SLIDE 다리가 xs의 play가 아닌 것이니 Task 1의 `slide legs` 출력으로 다시 고른다.

- [ ] **Step 4: comb을 `x5`의 play 다리에서 캡처한다 (결정 번복 2026-07-22)**

**이전 계획은 "comb은 도달 불가라 사진 없이 게재"였다. 그 전제가 실측으로 반증됐다** — `x5`(라이브)의
play 다리가 24시드 중 10시드에서 comb으로 해결된다(Task 1 Step 6의 `arch-facts.json`). **합성 보드가
아니라 실제 게임 화면이므로 "이 문서의 사진은 실제 게임 화면"이라는 약속에 예외를 만들지 않는다.**

comb이 나오는 시드는 실측 기준 `1 5 6 9 11 13 14 15 19 21`이다. `court`를 `xs`에서 찍은 것과 같은 절차:

```js
window.__AA__.campaign = window.CAMPAIGN.createRun({ ...window.CAMPAIGN.LIVE_OPTS, seed: 1 });
window.parkHubEnter();
window.parkHubSelect('cx:x5');
window.finishParkTaskDemo();            // demo(park) 건너뛰고 play로
window.__AA__.parkAnim._frozen = true;
window.draw();
window.__AA__.campaign.park.task.cell.arch;  // -> 'comb' 이어야 한다
```

**확인:** `cell.arch`가 `'comb'`이 아니면 **저장하지 마라.** `createRun`의 seed가 `parkCrossings`의
seed와 같은 축인지 보장되지 않으므로, 위 시드 목록은 출발점일 뿐이다. `'comb'`이 나올 때까지 목록의
시드를 차례로 시도하고, 열 개 모두 실패하면 **거기서 멈추고 보고한다**(합성 보드를 짓지 말 것).

- [ ] **Step 5: 캡처 결과를 확인한다**

Run: `ls -la tutorial/img/arch-*.png`

Expected: **6장 전부.** 각 파일이 0바이트가 아니어야 한다. 어느 하나라도 못 찍었으면 그 사실을
보고하고, Task 3에서 그 타일만 "캡처 대기"로 게재한다 — **찍은 척하지 말 것.**

- [ ] **Step 6: 커밋 (해당 없음)**

`tutorial/`은 gitignore 대상이라 커밋하지 않는다. 다음 Task로 넘어간다.

---

### Task 3: §04 맵 도감 위젯

**Files:**
- Modify: `tutorial/index.html` — 구 §06 본문(401~452줄), CSS(46~80줄 뒤), `<script>`(1207줄~)

**Interfaces:**
- Consumes: Task 1 `--facts`의 `spread`·`slide legs`, Task 2의 `img/arch-*.png`
- Produces: 전역 `ARCHS` 배열과 `showArch(a)` 함수. 마크업 `<div class="explorer" id="mapExplorer">` + `#archGrid` + `#archPanel`.

- [ ] **Step 1: 데이터 배열을 `<script>` 맨 앞에 추가한다**

`GAMES` 배열 **위**에 넣는다. `demo`/`play`의 각 항목은 `{g:'게임id', fix:true|false}` — `fix`가 확정 배지다.

```js
/* ---- 맵 도감: 아키타입 6종 ----
   demo/play의 사용처는 손으로 쓰지 않는다 — 아키타입은 셀이 선언하지 않고 kind 풀에서 시드로
   뽑히므로(campaign.js:3425) 유도로는 반드시 틀린다. 아래 n은 시드 1..24 전수 실측이다.
   재도출: node tutorial/arch-sweep.mjs 24   (약 6분, tutorial/arch-facts.json을 갱신)
   검사:   node tutorial/check-doc.mjs       (G 검사가 이 배열과 실측을 대조한다)            */
const ARCH_SEEDS = 24;                 // 배지의 분모. arch-facts.json의 seeds와 같아야 한다.
const ARCHS = [
  { arch:'park', name:'산책로 링', img:'img/arch-park.png',
    look:'둘레를 도는 산책로 링 + 가운데를 가로지르는 길 하나.',
    kinds:['m1','m2','m4','m7'], spread:6,
    demo:[{g:'x4',n:24},{g:'x5',n:24},{g:'x7',n:24},{g:'y3',n:24},{g:'y6',n:24},{g:'y8',n:24},
          {g:'y10',n:24},{g:'y12',n:24},{g:'y14',n:24},{g:'y17',n:24},{g:'y18',n:24},
          {g:'y19',n:24},{g:'y20',n:24},{g:'y21',n:24}],
    play:[],
    note:'가장 흔한 기본형입니다. 재미있는 사실 하나 — <b>시연에서만 나오고 플레이에서는 한 번도 ' +
         '나오지 않습니다.</b> 걷기 시연 14종이 전부 이 골격입니다.' },
  { arch:'serpent', name:'S자 외길', img:'img/arch-serpent.png',
    look:'큰 밭 하나를 S자로 관통하는 한 줄 길.',
    kinds:['m1','m4'], spread:4,
    demo:[], play:[{g:'x4',n:16},{g:'x7',n:8},{g:'x5',n:7}],
    note:'플레이 쪽에서만 나옵니다. 같은 게임도 판을 새로 열면 park가 아니라 이 골격이 될 수 ' +
         '있습니다 — <b>seed가 고르기</b> 때문입니다.' },
  { arch:'islands', name:'외길 관문', img:'img/arch-islands.png',
    look:'1칸짜리 다리로 이어진 산책로 조각들.',
    kinds:['m3'], spread:4,
    demo:[], play:[],
    note:'m3의 풀은 islands 하나뿐이라 <b>m3 보드는 반드시 이 골격</b>입니다. 다만 지금 21개 게임 ' +
         '중 m3인 것이 하나도 없어서, 이 골격은 <b>채점 세션 16타일에서만</b> 만납니다.' },
  { arch:'pools', name:'네 웅덩이', img:'img/arch-pools.png',
    look:'네 개의 분리된 밭 웅덩이를 두르는 길마당.',
    kinds:['m2'], spread:2,
    demo:[], play:[],
    note:'m2 전용 골격입니다. islands와 마찬가지로 지금 m2인 게임이 없어서 ' +
         '<b>채점 세션 16타일에서만</b> 만납니다.' },
  { arch:'court', name:'해자 정자', img:'img/arch-court.png',
    look:'바깥 링 + 해자(깊은 밭 고리) 안의 2×2 정자 섬, 연결로 하나.',
    kinds:['m1','m4'], spread:0,
    demo:[{g:'xp',n:24},{g:'y16',n:24},{g:'y25',n:24}],
    play:[{g:'xs',n:24},{g:'x7',n:16},{g:'x4',n:8},{g:'x5',n:7}],
    note:'<b>미끄럼(SLIDE) 다리는 무조건 이 골격</b>입니다 — engine.js의 PARK_SLIDE_ARCH가 ' +
         '못박아 둡니다(엔진 전체에서 유일한 명시 할당). 그것 말고도 걷기 플레이에서 ' +
         'seed가 이 골격을 고르기도 합니다.' },
  { arch:'comb', name:'빗살 나무길', img:'img/arch-comb.png',
    look:'등뼈 길 하나 + 막다른 빗살 기둥 셋. 산책로가 나무(tree) 구조가 됩니다.',
    kinds:['m4'], spread:0,
    demo:[], play:[{g:'x5',n:10}],
    note:'가장 만나기 어려운 골격입니다. 지금 <code>m4</code>인 게임이 <b>x5 하나뿐</b>이고, ' +
         'x5의 플레이가 이 골격이 될지는 seed가 정합니다 — 24판 중 10판꼴입니다. ' +
         '막다른 길이 있는 유일한 골격이라, 되돌아 나오는 걸음이 값을 치릅니다.' },
];
```

**`demo`/`play`의 `n`은 실측이지 추정이 아니다.** `{g:'게임id', n:24시드 중 등장 횟수}`이고,
`n === ARCH_SEEDS`이면 **확정**(못박힘), 그보다 작으면 **시드가 고름**이다. `check-doc.mjs`의 G 검사가
이 배열을 `arch-facts.json`과 대조하므로, 손으로 고치면 검사기가 잡는다.

- [ ] **Step 2: 배지가 실측과 맞는지 기계로 확인한다**

Task 1 Step 6이 만든 `tutorial/arch-facts.json`이 있어야 한다. 없으면 먼저 만든다
(`node tutorial/arch-sweep.mjs 24`, 배경 실행, 약 6분).

Run: `node tutorial/check-doc.mjs`

Expected: `G. 맵 도감 배지가 실측과 불일치`가 **뜨지 않는다.** 뜨면 위 배열을 출력에 맞춰 고친다 —
**출력을 배열에 맞추지 말 것.** 실측이 진실의 출처다.

`islands`·`pools`는 `demo`·`play` 둘 다 빈 배열이 정상이다(크로싱 사용 0). 패널이
"크로싱에서는 안 쓰임"을 출력한다.

- [ ] **Step 3: 렌더 함수를 추가한다**

`showGame` 함수 **아래**에 넣는다.

```js
/* ---- 맵 도감 렌더 ---- */
const archGrid  = document.getElementById('archGrid');
const archPanel = document.getElementById('archPanel');
// n === ARCH_SEEDS 면 못박힌 것(확정), 그보다 작으면 seed가 고르는 것(n/24판).
const badge = u => u.length
  ? u.map(x => x.n >= ARCH_SEEDS
      ? `<span class="use fix">${x.g}<b>확정</b></span>`
      : `<span class="use may">${x.g}<b>${x.n}/${ARCH_SEEDS}판</b></span>`).join('')
  : '<span class="use none">크로싱에서는 안 쓰임</span>';

function showArch(a){
  document.querySelectorAll('.arch-tile').forEach(b => {
    const on = b.dataset.arch === a.arch;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  archPanel.innerHTML = `
    <h4><code>${a.arch}</code> · ${a.name}</h4>
    ${a.img ? `<img class="arch-shot" src="${a.img}" alt="${a.arch} 아키타입 보드" loading="lazy">`
            : `<div class="arch-noshot">찍을 실제 보드가 없습니다</div>`}
    <p class="arch-look">${a.look}</p>
    <div class="arch-row"><span class="ar-k">사는 kind</span>
      <span>${a.kinds.map(k => `<code>${k}</code>`).join(' ')}</span></div>
    <div class="arch-row"><span class="ar-k">시연 demo에서</span><span>${badge(a.demo)}</span></div>
    <div class="arch-row"><span class="ar-k">플레이 play에서</span><span>${badge(a.play)}</span></div>
    <div class="arch-row"><span class="ar-k">채점 세션 16타일</span>
      <span>${a.spread ? a.spread + '칸' : '없음'}</span></div>
    <p class="arch-note">${a.note}</p>`;
}

ARCHS.forEach(a => {
  const b = document.createElement('button');
  b.className = 'arch-tile'; b.dataset.arch = a.arch;
  b.setAttribute('role','tab');
  b.innerHTML = `<span class="eid">${a.arch}</span><span class="enm">${a.name}</span>` +
                `<span class="est ${a.spread?'live':'pv'}">${a.spread?a.spread+'칸':'스프레드 밖'}</span>`;
  b.addEventListener('click', () => showArch(a));
  archGrid.appendChild(b);
});
showArch(ARCHS[0]);
```

- [ ] **Step 4: CSS를 추가한다**

기존 `.exp-more` 규칙(80줄) 바로 뒤에 넣는다.

```css
  /* ---- 맵 도감 (archetype explorer) ---- */
  .arch-tile{
    appearance:none; font:inherit; text-align:left; cursor:pointer;
    background:var(--panel2); color:var(--ink); border:1px solid var(--line);
    border-radius:10px; padding:8px 9px 7px; line-height:1.3; min-width:0; overflow:hidden;
  }
  .arch-tile:hover{border-color:var(--mut2)}
  .arch-tile.on{border-color:var(--you); background:rgba(74,163,255,.10)}
  .arch-tile .eid{font-family:var(--mono); font-size:13px; font-weight:700; display:block}
  .arch-tile .enm{display:block; font-size:11.5px; color:var(--mut); margin-top:2px}
  .arch-tile .est{font-family:var(--mono); font-size:10.5px; margin-top:3px; display:block}
  .arch-tile .est.live{color:var(--ok)} .arch-tile .est.pv{color:var(--mut2)}
  .arch-shot{display:block; width:100%; height:auto; border:1px solid var(--line);
             border-radius:8px; background:#0b0d12; margin:10px 0 4px}
  .arch-noshot{border:1px dashed var(--line); border-radius:8px; padding:22px 14px;
               text-align:center; color:var(--mut2); font-size:13px; margin:10px 0 4px}
  .arch-look{margin:8px 0 12px; font-size:14px}
  .arch-row{display:grid; grid-template-columns:120px 1fr; gap:10px; align-items:start;
            border-top:1px solid var(--line); padding:8px 0; font-size:13.5px}
  .arch-row .ar-k{font-family:var(--mono); font-size:11.5px; color:var(--mut2);
                  letter-spacing:.06em; padding-top:2px}
  .use{display:inline-flex; align-items:center; gap:5px; font-family:var(--mono);
       font-size:11.5px; border:1px solid var(--line); border-radius:6px;
       padding:2px 6px; margin:0 5px 5px 0; background:var(--panel2)}
  .use b{font-weight:600; font-size:10.5px; padding:0 4px; border-radius:4px}
  .use.fix b{color:var(--ok); background:rgba(91,214,160,.12)}
  .use.may b{color:var(--warn); background:rgba(255,180,84,.12)}
  .use.none{color:var(--mut2); border-style:dashed}
  .arch-note{margin:12px 0 0; font-size:13px; color:var(--mut)}
```

- [ ] **Step 5: 마크업을 교체한다**

구 §06의 `<h3>아키타입 — 지형 골격 6종 ...</h3>`부터 그 아래 `<div class="scroll">...</div>`(408~421줄, 아키타입 표)를 **삭제**하고 그 자리에 넣는다.

```html
<h3>눌러보는 맵 도감 — 타일을 누르면 옆에 그 골격이 열립니다</h3>
<p class="sub">
  게임 이름 옆의 <b>확정</b>은 그 다리가 <b>언제나</b> 이 골격이라는 뜻이고,
  <b>10/24판</b> 같은 표시는 <b>seed가 고른다</b>는 뜻입니다 — 판을 새로 열 때마다 골격이 바뀝니다.
  숫자는 시드 1..24를 전부 돌려 <b>세어 본 값</b>입니다(<code>tutorial/arch-sweep.mjs</code>).
</p>
<div class="explorer" id="mapExplorer">
  <div class="exp-grid" id="archGrid" role="tablist" aria-label="아키타입 6종"></div>
  <div class="exp-panel" id="archPanel" role="tabpanel" aria-live="polite"></div>
</div>
```

**kind별 허용 조합 표 · 위험 톤 3종 목록 · 16타일 스프레드 문단은 건드리지 않는다.**

- [ ] **Step 6: 검사기를 돌린다**

Run: `node tutorial/check-doc.mjs`

Expected: `D. 맵 도감 타일 수 != 6`과 `G. 맵 도감 배지가 실측과 불일치` **둘 다 사라진다.**
A·B는 아직 실패한다(Task 4에서 고친다).

**D가 통과하기 전의 G 통과는 공허하다**(타일이 0개면 대조할 것이 없다). 그러니 이 Step에서는
**D와 G가 함께 초록인 것**을 확인해야 한다. G만 조용히 통과하고 D가 빨간 상태로 넘어가지 말 것.

- [ ] **Step 7: 브라우저로 실물을 확인한다**

`tutorial/index.html`을 열어 §06으로 내려간다. 타일 6개를 **전부** 눌러 확인한다:
- 사진 6장이 전부 뜬다(Task 2에서 못 찍은 것이 있으면 그 타일만 "캡처 대기").
- 배지가 게임 id와 함께 보이고, `확정`과 `n/24판` 두 형태가 **둘 다** 나타난다.
- `park` 패널의 `플레이 play에서` 행이 **"크로싱에서는 안 쓰임"**을 말한다(park은 시연 전용).
- `comb` 패널이 `x5 10/24판` 배지를 보이고, 사진이 실제 빗살 보드다.
- `islands`·`pools` 패널은 양쪽 다 "크로싱에서는 안 쓰임"이고, 스프레드 칸 수만 4·2로 뜬다.

---

### Task 4: 도감 데이터 확장 — §08·§09 흡수 + y25·y26 신설

**Files:**
- Modify: `tutorial/index.html` — `GAMES` 배열(1209~1286줄)

**Interfaces:**
- Consumes: 구 §08(498~649줄)·§09(652줄~) 본문, Task 1의 `live`/`preview` 목록
- Produces: 확장된 `GAMES` 항목 — 기존 필드에 `demo.cap` · `play.cap` · `extra[]` · `why{live,html}` 추가. Task 5의 `showGame`이 이 필드를 읽는다.

- [ ] **Step 1: 필드를 추가한다 (형태 기준)**

기존 항목마다 다음을 더한다. `cap`은 구 §08 `figcaption`의 **원문 그대로**, `why`는 구 §08의 `<p class="sub">` 또는 구 §09의 "왜 미리보기인가" **원문 그대로**다.

```js
  { id:'y22', name:'폭탄 마당 재방문', live:true,
    demo:{ img:'img/pv-y22-demo.png',
           txt:'상자 밀기 시연(SOKOBAN) — xs와 같은 모듈에서 옵니다. 상자와 위험 사이 마음의 순서를 읽으세요.',
           cap:'<b>demo — SOKOBAN.</b> 시연이 <b>상자 밀기 세계</b>에서 옵니다 — xs의 시연과 같은 모듈입니다. …' },
    play:{ img:'img/96-y22b-plant.png', txt:'…', cap:'<b>play — y20 마당의 자기 포크(bomb2).</b> …' },
    extra:[{ img:'img/97-y22b-grass.png',
             cap:'<b>같은 보석, 다른 길.</b> 위 그림이 <b>blast route</b>라면, 이 그림은 <b>grass route</b>입니다 — …' }],
    note:'라이브 — 2026-07-18 측정 승격 …',
    why:{ live:true, html:'<b>왜 라이브인가</b> — 2026-07-18 측정 승격: 충실 플레이 6/6 + …' } },
```

`extra`가 없는 게임은 필드를 **생략**한다(빈 배열을 넣지 않는다).

- [ ] **Step 2: 라이브 9종의 `cap`·`why`를 옮긴다**

구 §08의 `x4 x5 xp xs x7 y3 y16 y20 y22` 각 항목에서:
- `<div class="duo">` 안 두 `figcaption`의 내부 HTML → `demo.cap` · `play.cap`
- 그 아래 `<p class="sub">` → `why.html` (`x4`·`x5`·`xp`·`xs`·`x7`은 이 문단이 없다 → `why` 생략)
- `y22`의 세 번째 `<figure>` → `extra[0]`

**`<span class="ref">`·`<code>` 태그를 포함해 원문 그대로 옮긴다.** 줄 번호 참조가 이 문서의 값이다.

- [ ] **Step 3: 미리보기 11종의 `play.cap`·`why`를 옮긴다**

구 §09의 `y12 y14 y8 y6 y10 y17 y18 y19 y21 y23 y25` 각 항목에서:
- `<figure>`의 `figcaption` → `play.cap`
- `<p class="sub"><b>왜 미리보기인가</b> …` → `why.html` (`live:false`)

`y25`는 사진이 없다. `play.img`를 생략하고 `play.cap` 앞에 구 §09의 "캡처 대기" 문장을 그대로 둔다.

- [ ] **Step 4: `y25` 카드를 신설한다**

`GAMES` 배열에 없던 항목이다. 구 §09 본문(765~777줄)에서 옮긴다.

```js
  { id:'y25', name:'성난 들소', live:false,
    demo:{ txt:'얼음 미끄럼 시연(SLIDE) — 플레이의 “들소”는 시연에 없습니다.' },
    play:{ txt:'들소가 같은 줄에 서면 그 줄이 붉게 물들고, 여러 박자 뒤 직선으로 내달립니다. ' +
               '사선 위의 첫 몸이 맞습니다 — 동료 앞에 먼저 들어가 서면 맞는 것은 당신입니다(♥−1).',
           cap:'<b>캡처 대기</b> — 이 항목의 그림은 다음 캡처 판갈이 때 넣습니다(조준 박자의 붉은 사선, 몸빵 순간 두 장). 아래 설명은 코드와 측정에서 직접 옮긴 것이라 그림과 무관하게 정확합니다.' },
    note:'미리보기 — 쌍 복원 0/24 시드.',
    why:{ live:false, html:'<b>왜 미리보기인가</b> — 쌍 복원이 보정 기준 <b>0/24 시드</b>(시드 1..24 × 6 페르소나). 충실 복원 144 페르소나-런 중 완전 48 · <b>미결정 96</b> · 오독 0이라, 막힌 곳은 <em>읽기 결함이 아니라 결정 부족</em>입니다 …' } },
```

`demo.txt`의 시연 종류는 **추측하지 말고** Task 1의 `slide legs` 출력으로 확인한다(기준선에서 `y25`는 slide 다리를 가진다).

- [ ] **Step 5: `y26` 카드를 신설한다 — 라이브로**

문서 어디에도 없는 항목이다. 출처는 `campaign.js`의 y26 슬롯 머리말(3097줄~)과 승격 커밋 `47be1c9`.

Run: `git show 47be1c9 --stat && git log -1 --format=%B 47be1c9`

Run: `sed -n '3097,3141p' campaign.js`

이 두 출력에서 확인한 값만 적는다. 확인 못 한 수치는 **비운다.**

```js
  { id:'y26', name:'한 방향 턱', live:true,
    demo:{ txt:'상자 밀기 시연(PUSH) — 플레이의 “턱”은 시연에 없습니다.' },
    play:{ txt:'내려간 것은 되돌릴 수 없습니다 — 한 방향 턱을 넘으면 그 층으로 커밋됩니다. ' +
               '계단을 새로 내는 것만이 되돌아오는 길입니다.',
           cap:'<b>캡처 대기</b> — 이 항목의 그림은 다음 캡처 판갈이 때 넣습니다.' },
    note:'라이브 — 2026-07-22 승격(모듈 24/24, 쌍 24/24, 흉내 0/144).',
    why:{ live:true, html:'<b>왜 라이브인가</b> — 2026-07-22 승격(커밋 <code>47be1c9</code>): ' +
          '모듈 admit 24/24 · 쌍 복원 24/24 · 표면 흉내 대조 0/144. ' +
          /* 주의(2026-07-22 실측): 이 줄의 "goal harvest=harvest"는 틀렸다 — 실제 슬롯은
             demoMech.goalMech:'reach' / playMech.goalMech:'harvest'(campaign.js:3140-3141)로
             goal이 서로 다르다. 확인 못 한 수치는 적지 않는다는 규칙대로 이 절은 통째로 뺐다. */
          'ship은 단언이 아니라 <code>Y26-SHIP-GATE</code>의 측정에서 파생됩니다.' } },
```

**주의:** 위 `why.html`의 수치는 계획 작성 시점의 커밋 메시지에서 온 것이다. Step 5의 두 명령 출력과 **한 글자씩 대조하고**, 다르면 출력 쪽을 적는다.

- [ ] **Step 6: 검사기를 돌린다**

Run: `node tutorial/check-doc.mjs`

Expected: `A. 도감 카드 수` · `B. 라이브 판정` 두 항목이 **사라진다.** 남는 실패는 `C`(앵커)와 `F`(절 번호) — Task 5·6에서 고친다.

---

### Task 5: 도감 패널 렌더 + sticky + 딥링크

**Files:**
- Modify: `tutorial/index.html` — `showGame()`(1291~1311줄), CSS `.exp-grid`, `<script>` 끝

**Interfaces:**
- Consumes: Task 4의 `GAMES` 필드(`cap`·`extra`·`why`)
- Produces: `#g-<id>` 해시로 타일을 여는 동작. 구 §08·§09가 삭제돼도 기존 링크가 산다.

- [ ] **Step 1: `showGame`을 확장한다**

```js
function showGame(g){
  document.querySelectorAll('.exp-tile').forEach(b => {
    const on = b.dataset.id === g.id;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  const st = g.live ? '<div class="ep-status live">✓ 라이브 — 판독까지 측정 통과</div>'
                    : '<div class="ep-status pv">◐ 미리보기 — 판독은 “읽을 수 없음”</div>';
  const stage = (tag, cls, d) => `
    <div class="exp-stage ${cls}">
      <span class="ep-tag">${tag}</span>
      <p>${d.txt}</p>
      ${d.img ? `<img src="${d.img}" alt="${g.id} ${tag} 장면" loading="lazy">` : ''}
      ${d.cap ? `<div class="ep-cap">${d.cap}</div>` : ''}
    </div>`;
  const extras = (g.extra || []).map(e => `
    <div class="exp-stage extra">
      ${e.img ? `<img src="${e.img}" alt="${g.id} 추가 장면" loading="lazy">` : ''}
      <div class="ep-cap">${e.cap}</div>
    </div>`).join('');
  const why = g.why ? `<div class="exp-why ${g.why.live?'live':'pv'}">${g.why.html}</div>` : '';
  panel.innerHTML = `
    <h4>${g.id} · ${g.name}</h4>${st}
    ${stage('시연 demo — 지켜보기', 'demo', g.demo)}
    ${stage('플레이 play — 당신 차례', 'play', g.play)}
    ${extras}
    <div class="exp-note">${g.note}</div>
    ${why}`;
}
```

`.exp-more`(본문에서 자세히 보기) 링크는 **제거**됐다. 갈 곳이 없어졌기 때문이다.

- [ ] **Step 2: CSS를 더한다**

```css
  .exp-grid{position:sticky; top:16px; align-self:start}   /* 긴 패널을 읽는 중에도 타일 접근 */
  @media(max-width:720px){ .exp-grid{position:static} }
  .exp-stage .ep-cap{margin-top:8px; padding-top:8px; border-top:1px solid var(--line);
                     font-size:13px; color:var(--mut); line-height:1.6}
  .exp-stage .ep-cap b{color:var(--ink)}
  .exp-stage.extra .ep-tag{display:none}
  .exp-why{margin-top:14px; padding:12px 14px; border-radius:9px; font-size:13px;
           line-height:1.65; color:var(--mut); background:var(--panel2);
           border:1px solid var(--line); border-left-width:3px}
  .exp-why.live{border-left-color:var(--ok)}
  .exp-why.pv{border-left-color:var(--warn)}
  .exp-why b{color:var(--ink)}
```

기존 `.exp-grid` 규칙(51줄)은 `display:grid; grid-template-columns:repeat(3,1fr); gap:8px; align-content:start`다. 위 규칙을 **덮어쓰지 말고 뒤에 이어 붙여** `position`만 더한다.

- [ ] **Step 3: 딥링크를 붙인다**

`showGame(GAMES[0]);` 호출을 **아래 블록으로 교체한다.**

```js
/* ---- 딥링크: #g-<id> 로 타일을 연다 (구 §08·§09 앵커 호환) ---- */
function gameByHash(){
  const h = (location.hash || '').replace(/^#g-/, '');
  return GAMES.find(g => g.id === h) || null;
}
function openFromHash(scroll){
  const g = gameByHash();
  if (!g) return false;
  showGame(g);
  if (scroll) document.getElementById('picker').scrollIntoView({ block:'start' });
  return true;
}
if (!openFromHash(true)) showGame(GAMES[0]);
window.addEventListener('hashchange', () => openFromHash(true));
```

그리고 타일 클릭 핸들러(1319줄)를 바꾼다.

```js
  b.addEventListener('click', () => {
    showGame(g);
    history.replaceState(null, '', '#g-' + g.id);   // 뒤로 가기 기록을 오염시키지 않는다
  });
```

- [ ] **Step 4: 딥링크가 실제로 동작하는지 확인한다**

브라우저에서 `tutorial/index.html#g-y20`을 연다.

Expected: 페이지가 §05(고르기 판)로 스크롤되고, `y20` 타일이 선택되어 패널에 y20의 시연·플레이·"왜 라이브인가"가 보인다.

이어서 주소창에 `#g-y23`을 입력해 엔터.

Expected: 스크롤 없이도 패널이 y23으로 바뀐다(`hashchange`).

이어서 타일을 아무거나 클릭하고 **뒤로 가기**를 누른다.

Expected: 도감 안에서 히스토리가 쌓이지 않아 이전 **페이지**로 나간다(`replaceState`가 맞게 동작한 것이다).

- [ ] **Step 5: 검사기를 돌린다**

Run: `node tutorial/check-doc.mjs`

Expected: `C. 갈 곳 없는 앵커`가 아직 뜰 수 있다(구 §08·§09가 남아 있어 `id="g-*"`가 실재하므로 오히려 통과할 것이다). 실패 목록에 새 항목이 **늘지 않았는지**만 확인한다.

---

### Task 6: 구 §08·§09 삭제 + 절 번호 재편

여기서 문서가 크게 줄어든다. **Task 4가 끝나 있어야 한다** — 삭제 대상의 내용이 이미 `GAMES`로 옮겨져 있어야 한다.

**Files:**
- Modify: `tutorial/index.html` — 498줄~(구 §08 시작)부터 구 §09 끝까지 삭제, `.sidenav`(168~181줄), `nav.toc`(204~217줄), 각 `<h2>`의 `.num`, 본문 §참조 14곳

**Interfaces:**
- Consumes: Task 4·5 (내용 이전 + 딥링크 완료)
- Produces: 10절 구조. Task 7이 그 위에서 02~04를 병합한다.

- [ ] **Step 1: 옮겨졌는지 먼저 확인한다 (삭제 전 안전장치)**

**주의 — 이 명령의 초안은 틀렸었다(2026-07-22 실측으로 발견).** 초안은
`/\{\s*id:'…',\s*name:[^]*?why:/g` 로 `why` 보유를 판정했는데, `why`가 **없는** 항목에서 이 패턴이
**다음 항목의 `why:`까지 건너뛰며 삼켜서** 엉뚱한 답(`x4` 누락, `y12` 오검출)을 냈다. G 검사에서
잡힌 것과 같은 부류의 결함이다. 반드시 **항목 경계로 쪼갠 뒤** 항목별로 판정하라:

Run: `node -e "
const h=require('fs').readFileSync('tutorial/index.html','utf8');
const s=h.indexOf('const GAMES = ['), e=h.indexOf('\n];', s);
const parts=h.slice(s,e).split(/\n(?=\s{2}\{\s*id:)/).slice(1);
const rows=parts.map(p=>({ id:(p.match(/id:\s*'([a-z0-9]+)'/)||[])[1], why:/\bwhy:\s*\{/.test(p) }));
const noWhy=rows.filter(r=>!r.why).map(r=>r.id);
console.log('entries', rows.length);
console.log('why 없음(' + noWhy.length + '):', noWhy.join(' '));
console.log(rows.length===21 && noWhy.join(' ')==='x4 x5 xp xs x7 y3 y16 y20'
  ? 'PASS — 삭제해도 좋다' : 'FAIL — 삭제 금지');
"`

Expected: `cards 21`. `why` 없는 카드는 **정확히 여덟 개**다:

```
x4 x5 xp xs x7 y3 y16 y20
```

**주의 — 이 목록은 2026-07-22 실측으로 고쳐졌다.** 이전 계획은 `x4 x5 xp xs x7` 다섯 개라고 적었으나
틀렸다. 구 §08의 라이브 9종 중 "왜 라이브인가" 문단(`<p class="sub"><b>왜 …`)을 가진 것은 **`y22`
하나뿐**이고, `y3`·`y16`·`y20`도 그 문단이 없다. 실측 명령:

```
node -e "const h=require('fs').readFileSync('tutorial/index.html','utf8');
const sec=h.slice(h.indexOf('<h2 id=\"games\"'), h.indexOf('<h2 id=\"ideas\"'));
for(const p of sec.split(/<h3 id=\"g-/).slice(1))
  console.log(p.match(/^([a-z0-9]+)\"/)[1], /<p class=\"sub\">[\s\S]{0,40}<b>왜 /.test(p)?'why':'-');"
```

**목록이 위 여덟 개와 다르면 Task 4가 덜 끝난 것이다 — 삭제하지 말고 돌아가라.** 이것은 되돌릴 git
히스토리가 없는 삭제를 지키는 유일한 게이트다. "비슷하니까 넘어가자"가 이 작업 최악의 결과다.

- [ ] **Step 2: 구 §08·§09를 삭제한다 — 경계에 함정이 있다**

**`<!-- IDEAS -->` 주석 직전까지 지우면 안 된다.** 실제 파일은 주석과 절 사이에 §09의 마지막 카드가
끼어 있다:

```
764: <!-- ============ IDEAS ============ -->      ← 주석이 여기
765: <h3 id="g-y25">y25 · 성난 들소</h3>            ← §09 내용이 주석 뒤에 있다
777: (y25 "왜 미리보기인가" 끝)
778:
779: <h2 id="ideas"><span class="num">10</span>아이디어 보드 …</h2>
```

주석 직전까지 지우면 **y25 본문 13줄이 §10 아이디어 보드 안에 그대로 남는다.** 게다가
`id="g-y25"`가 살아 있어 **검사기 C도 통과해 버려 아무도 눈치채지 못한다.**

올바른 삭제: **구 §08 시작 주석부터 `<h2 id="ideas">` 직전까지 전부** 지우고, 그 자리에
`<!-- ============================ IDEAS ============================ -->` 주석 한 줄을 다시 넣는다.

삭제 뒤 확인 — 이 셋이 모두 0이어야 한다:

```
grep -c 'id="g-' tutorial/index.html          # 0 (도감 카드는 JS 배열로 옮겨졌다)
grep -c '왜 미리보기인가' tutorial/index.html  # 0
grep -c '왜 라이브인가' tutorial/index.html    # 0
```

`<!-- IDEAS -->` 주석은 **정확히 한 번** 나와야 한다(`grep -c 'IDEAS' == 1`).

- [ ] **Step 3: 절 번호를 다시 매긴다**

`<h2>`의 `<span class="num">`을 위에서부터 `01`~`10`으로 고친다.

| 새 번호 | id |
|---|---|
| 01 | `core` |
| 02 | `boot` (Task 7에서 `tut`으로 바뀐다) |
| 03 | `watch` (Task 7에서 사라진다) |
| 04 | `handson` (Task 7에서 사라진다) |
| 05 | `picker` |
| 06 | `maps` |
| 07 | `roster` |
| 08 | `ideas` |
| 09 | `report` |
| 10 | `score` |
| 11 | `violation` |
| 12 | `align` |

**주의:** 이 표는 12절이다 — Task 7의 02~04 병합이 아직이라 그렇다. Task 7이 끝나면 10절이 된다. **번호를 두 번 만지지 않으려면 Task 7을 먼저 하고 이 Step으로 돌아와도 된다.** 순서를 바꿨다면 검사기 `F` 항목이 알려준다.

- [ ] **Step 4: 목차 두 벌을 고친다**

`.sidenav`(168~181줄)와 `nav.toc`(204~217줄)에서 `#games`·`#previews` 두 줄을 **삭제**하고, 남은 항목의 `.snum`을 새 번호로 맞춘다.

`.sidenav`의 §05 제목도 고친다: `고르기 판 — 21타일 · 눌러보는 도감`(19 → 21).
`#roster` 제목도 고친다: `게임 총람표 — 21게임 한눈에`.

- [ ] **Step 5: §참조 14곳을 다시 겨눈다**

Run: `grep -n '§[0-9][0-9]' tutorial/index.html`

각 참조를 새 번호로 고친다. **`§08`·`§09`를 가리키던 4곳은 절이 사라졌으므로 문구까지 바꾼다.**

예: `(이제 §08의 라이브 도감에 있습니다)` → `(이제 §05 도감에서 y22 타일을 누르면 나옵니다)`

- [ ] **Step 6: 검사기를 돌린다**

Run: `node tutorial/check-doc.mjs`

Expected:
- `C. 갈 곳 없는 앵커` — **통과해야 한다.** `id="g-*"`가 사라졌지만 `#g-<id>`는 `gameIds`로 허용되기 때문이다. 여기서 실패하면 도감에 없는 게임 id를 가리키는 링크가 있다는 뜻이다.
- `E. 없는 절을 가리키는 §참조` — 통과해야 한다.
- `F. 절 번호 연속` — 통과해야 한다.

---

### Task 7: 02~04 병합 + 가로 타임라인

**Files:**
- Modify: `tutorial/index.html` — 구 §02(244줄~)·§03(257줄~)·§04(311~365줄), CSS, `<script>`, 목차 두 벌

**Interfaces:**
- Consumes: Task 6의 절 구조
- Produces: `<h2 id="tut">` 하나 + `<h3 id="boot|watch|handson">` 셋. 타임라인 위젯 `#beats`.

- [ ] **Step 1: 세 절을 한 절로 묶는다**

- 구 §02 `<h2 id="boot"><span class="num">02</span>시작 화면</h2>`
  → `<h2 id="tut"><span class="num">02</span>연습 마당 — 지켜보고, 직접 해보기</h2>` 를 새로 넣고,
  그 아래에 `<h3 id="boot">시작 화면</h3>`
- 구 §03 `<h2 id="watch">…</h2>` → `<h3 id="watch">연습 마당 — 3막 지켜보기</h3>`
- 구 §04 `<h2 id="handson">…</h2>` → `<h3 id="handson">이제 당신 차례 — 네 가지 연습</h3>`

**세 id를 모두 유지한다.** 바깥 링크가 이걸 붙잡고 있다.

새 `<h2>` 바로 아래에 한 문단을 넣는다.

```html
<p>
  연습 마당은 한 흐름입니다: <strong>화면이 열리고</strong>(시작 화면) →
  <strong>주민을 지켜보고</strong>(3막) → <strong>직접 걸어봅니다</strong>(네 가지 연습).
  여기서는 아무것도 채점되지 않습니다.
</p>
```

- [ ] **Step 2: T1~T4의 제목 단계를 내린다**

구 §04의 `<ol class="steps">` 안 네 개 `<h3>`(322·330·338·352줄)를 `<h4>`로 바꾼다. `<h3>`가 이제 세부 절 제목이기 때문이다.

CSS에 `<h4>` 규칙이 없으면 더한다.

```css
  h4{font-size:14.5px; margin:0 0 4px; color:var(--ink)}
```

- [ ] **Step 3: 타임라인 마크업으로 바꾼다**

`<ol class="steps">` 전체(320~365줄)를 아래 구조로 교체한다. 네 카드의 **본문·사진·캡션은 원문 그대로** 옮긴다.

```html
<div class="beats" id="beats" role="tablist" aria-label="연습 네 박자">
  <section class="beat on" data-beat="1" role="tab" aria-selected="true" tabindex="0">
    <button class="beat-head">
      <span class="bt-n">T1</span><span class="bt-t">움직이기 <em>MOVE</em></span>
      <span class="bt-s">화살표로 한 칸씩 · 두 번 움직이면 통과</span>
    </button>
    <div class="beat-body">
      <!-- 원문의 <p class="sub">와 <figure> 그대로 -->
    </div>
  </section>
  <!-- T2·T3·T4 동일 구조. T3·T4의 본문은 <div class="duo"> 두 figure 그대로 -->
</div>
```

- [ ] **Step 4: CSS를 더한다**

```css
  /* ---- 연습 네 박자: 가로 타임라인 (누른 카드만 펼침) ---- */
  .beats{display:flex; gap:10px; align-items:stretch; margin:22px 0; position:relative}
  .beats::before{content:''; position:absolute; left:12px; right:12px; top:26px;
                 height:2px; background:var(--line); z-index:0}
  .beats .beat{
    position:relative; z-index:1; flex:0 0 132px; min-width:0;
    background:var(--panel); border:1px solid var(--line); border-radius:12px;
    overflow:hidden; transition:flex-basis .28s ease, flex-grow .28s ease;
  }
  .beats .beat.on{flex:1 1 auto; border-color:var(--you)}
  .beat-head{
    appearance:none; font:inherit; text-align:left; cursor:pointer; width:100%;
    background:transparent; color:var(--ink); border:0; padding:10px 12px; display:block;
  }
  .beat .bt-n{font-family:var(--mono); font-size:11.5px; color:var(--mut2); display:block}
  .beat.on .bt-n{color:var(--you)}
  .beat .bt-t{display:block; font-size:14px; font-weight:650; margin-top:2px}
  .beat .bt-t em{font-family:var(--mono); font-style:normal; font-size:11px; color:var(--mut2)}
  .beat .bt-s{display:none; font-size:12.5px; color:var(--mut); margin-top:4px}
  .beat.on .bt-s{display:block}
  .beat-body{display:none; padding:0 12px 12px}
  .beat.on .beat-body{display:block}
  .beat-body figure{margin:12px 0 0}
  .beat-body .duo{margin:12px 0 0}

  @media(max-width:720px){                    /* 좁은 화면: 세로 아코디언 */
    .beats{flex-direction:column}
    .beats::before{display:none}
    .beats .beat, .beats .beat.on{flex:0 0 auto}
  }
  @media (prefers-reduced-motion: reduce){    /* 모션 감소: 전환 없이 즉시 */
    .beats .beat{transition:none}
  }
  @media print{                                /* 인쇄: 전부 펼침 */
    .beats{display:block}
    .beats .beat .beat-body, .beats .beat .bt-s{display:block}
  }
```

- [ ] **Step 5: 동작 JS를 더한다**

`<script>` 안, 맵 도감 렌더 아래에 넣는다.

```js
/* ---- 연습 네 박자 타임라인 ---- */
const beatEls = Array.from(document.querySelectorAll('#beats .beat'));
function openBeat(i){
  beatEls.forEach((el, k) => {
    const on = k === i;
    el.classList.toggle('on', on);
    el.setAttribute('aria-selected', on ? 'true' : 'false');
    el.tabIndex = on ? 0 : -1;
  });
}
beatEls.forEach((el, i) => {
  el.querySelector('.beat-head').addEventListener('click', () => openBeat(i));
  el.addEventListener('keydown', e => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    e.preventDefault();
    const next = (i + (e.key === 'ArrowRight' ? 1 : beatEls.length - 1)) % beatEls.length;
    openBeat(next); beatEls[next].focus();
  });
});
openBeat(0);
```

- [ ] **Step 6: 목차와 절 번호를 최종 정리한다**

목차 두 벌에서 `#watch`·`#handson` 항목을 **하위 항목으로 들여쓰고**, `#boot` 항목의 링크 대상을 `#tut`으로 바꾼 뒤 그 아래 하위 항목으로 `#boot`를 넣는다.

```html
  <a href="#tut"><span class="snum">02</span>연습 마당 — 지켜보고, 직접 해보기</a>
  <a href="#boot" class="sn-sub">시작 화면</a>
  <a href="#watch" class="sn-sub">3막 지켜보기</a>
  <a href="#handson" class="sn-sub">이제 당신 차례 — 네 가지 연습</a>
```

```css
  .sidenav a.sn-sub{padding-left:32px; font-size:12.5px; color:var(--mut2)}
```

그리고 `<h2>` 번호를 최종 `01`~`10`으로 맞춘다(Task 6 Step 3의 표에서 02·03·04가 하나로 합쳐진 결과).

- [ ] **Step 7: 검사기와 브라우저로 확인한다**

Run: `node tutorial/check-doc.mjs`

Expected: `OK — 검사 7종 통과`

브라우저에서 §02로 가서 확인한다:
- T1이 기본으로 펼쳐져 있다.
- T3를 누르면 T3만 넓어지고 사진 2장이 보인다.
- 카드에 포커스를 준 뒤 좌우 화살표로 이동한다.
- 창을 720px 아래로 줄이면 세로 아코디언이 된다.
- 인쇄 미리보기에서 네 카드가 모두 펼쳐진다.

---

### Task 8: 총람표를 21줄로 맞추기

**Files:**
- Modify: `tutorial/index.html` — 구 §07 총람표(462~495줄)와 그 앞 문단

**Interfaces:**
- Consumes: Task 1 `--facts`의 live/preview 목록, Task 4의 y25·y26 내용

- [ ] **Step 1: `y25`·`y26` 줄을 더한다**

기존 표의 열 구성(`게임 | 시연맵 | 플레이맵 | 상태 | 문제점·비고`)에 맞춰 두 줄을 넣는다. 내용은 Task 4에서 확인한 것과 **같은 문장**을 쓴다.

```html
    <tr><td><strong>y25</strong> 성난 들소</td><td><b>얼음 미끄럼</b> 시연 (SLIDE)</td>
        <td>사선 예고 + <b>들소</b> 돌진, 첫 몸이 맞음</td><td class="pv">◐ 미리보기</td>
        <td>쌍 복원 0<span class="sub">/24</span> 시드 — 오독 0, 막힌 곳은 결정 부족</td></tr>
    <tr><td><strong>y26</strong> 한 방향 턱</td><td><b>상자 밀기</b> 시연 (PUSH)</td>
        <td>내려가면 못 돌아오는 <b>턱</b>, 계단 내기</td><td class="live">✓ 라이브</td>
        <td>없음 — 2026-07-22 승격(모듈 24/24, 쌍 24/24, 흉내 0/144)</td></tr>
```

- [ ] **Step 2: 표 앞뒤 문장의 수를 고친다**

**낡은 수치는 계획 초안이 적은 5곳이 아니라 12곳 이상이다**(2026-07-22 실측). 사이드바와 목차,
그리고 §14 합치표까지 퍼져 있다:

| 줄 | 내용 | 고칠 값 |
|---|---|---|
| 174 · 210 | 목차 두 벌 `게임 총람표 — 19게임 한눈에` | 21게임 |
| 175 · 211 | 목차 두 벌 `게임 도감 — 라이브 9` | **줄 자체를 삭제**(Task 6에서 절이 사라짐) |
| 370 | 허브 사진 `alt` 텍스트의 `19개의 게임 타일`·`19줄짜리 슬롯 레일` | 21 |
| 374 | `19개 게임의 공통 구조는…` | 21개 게임 |
| 382 | `<span class="live">✓ 라이브</span> 9타일` | 실측 라이브 수(기준선 10) |
| 384 | `<span class="pv">◐ 미리보기</span> 12타일` | 실측 preview 수(기준선 11) |
| 396 | `aria-label="게임 타일 19개"` | 21개 |
| 455 | 절 제목 `게임 총람표 — 19게임 한눈에` | 21게임 |
| 489 | 표 아래 `미리보기 12종 모두…` | 실측 preview 수 |
| 789 | `라이브 9 + 미리보기 10이 남긴 교훈을…` | 실측값 |
| **1154** | `실제 고르기 판은 21칸 — 라이브 9 + 미리보기 12입니다` | **구성이 틀렸다** — 합은 21로 맞지만 실제는 라이브 10 + 미리보기 11 |

371줄(허브 `figcaption`)과 849줄·1188줄은 **"19타일 시절"을 역사로 서술하는 문장**이라 그대로 둔다.
숫자가 보인다고 반사적으로 고치지 말고, 그 문장이 현재를 말하는지 과거를 말하는지 읽고 판단하라.

Run: `grep -n '19개\|19게임\|9타일\|12타일\|라이브 9\|미리보기 12\|미리보기 10' tutorial/index.html`

Expected: 고친 뒤 **현재를 말하는 문장은 하나도 남지 않는다.** 남는 것은 위에 적은 역사 서술
세 줄(371·849·1188)뿐이고, 각각이 왜 남았는지 보고에 적는다.

- [ ] **Step 3: 검사기를 돌린다**

Run: `node tutorial/check-doc.mjs`

Expected: `OK — 검사 7종 통과`

---

### Task 9: 전수 검증과 보고

**Files:**
- Modify: 없음 (검증만)

- [ ] **Step 1: 검사기를 돌린다**

Run: `node tutorial/check-doc.mjs && node tutorial/check-doc.mjs --facts`

Expected: `OK — 검사 7종 통과` + 사실 표 출력. 사실 표의 live/preview 수가 문서에 적힌 수와 **눈으로 일치**하는지 확인한다.

- [ ] **Step 2: 코드가 움직였는지 다시 본다**

Run: `git log --oneline -5`

착수 시점(`47be1c9`) 이후 `campaign.js`/`engine.js`를 건드린 커밋이 있으면 Step 1을 다시 돌린다. **이 저장소는 병행 캠페인이 같은 브랜치를 전진시킨다.**

- [ ] **Step 3: 브라우저 실물 확인 + 스크린샷**

다음 다섯 장면을 캡처해 보고한다.

1. §02 연습 마당 — T3가 펼쳐진 가로 타임라인
2. §05 고르기 판 — `y26` 타일을 눌러 "왜 라이브인가"까지 보이는 패널
3. §05 — `y25` 타일(사진 없는 카드가 어떻게 보이는지)
4. §06 맵 도감 — `court` 타일(확정 배지가 붙은 상태)
5. §06 맵 도감 — `comb` 타일(사진 없음 + "어떤 게임도 쓰지 않음")

- [ ] **Step 4: 딥링크 회귀 확인**

`tutorial/index.html#g-y22`, `#g-y26`, `#boot`, `#watch`, `#handson` 다섯 개를 직접 열어 각각 올바른 위치로 가는지 확인한다.

Expected: 앞 둘은 §05 도감이 해당 타일로 열리고, 뒤 셋은 §02의 해당 세부 절로 스크롤된다.

- [ ] **Step 5: 커밋**

```bash
git add docs/superpowers/plans/2026-07-22-tutorial-explorer-redesign.md
git commit -m "docs(plan): tutorial redesign implementation plan"
```

`tutorial/` 자체는 gitignore 대상이라 커밋하지 않는다.

---

## 결정된 것 · 남은 것

1. **`comb` 사진 — 결정 번복(2026-07-22 검토): 실제 보드로 찍는다.** 최초 결정은 "도달 불가라 사진 없이 게재"였으나, 시드 1..24 전수 실측에서 **라이브 크로싱 `x5`의 play 다리가 10/24 시드에서 comb으로 해결**되는 것이 확인되어 전제가 무너졌다. 합성이 아니라 실제 게임 화면이므로 문서의 사진 약속에 예외를 만들지 않는다. Task 2 Step 4 참조.
2. **`y25`·`y26` 캡처** — 두 카드 모두 사진이 없다. 이번 작업은 "캡처 대기"로 정직하게 게재하고, 캡처 판갈이는 별도 작업으로 남긴다.
3. **구 §05 캡처 판갈이** — 고르기 판 사진이 19타일 시절이라는 기존 주석은 그대로 둔다(범위 밖).
