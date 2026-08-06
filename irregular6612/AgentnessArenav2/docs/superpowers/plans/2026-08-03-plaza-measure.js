/* =========================================================================
   2026-08-03-plaza-measure.js — y59 `plaza` 의 falsifier 하네스 (스펙 §6).

   엔진과 캠페인에 대해 READ-ONLY 다. 테스트가 아니고 engine.test.js 에 배선되지
   않는다 — 스펙 §6 이 "그래픽보다 먼저" 요구한 자동 falsifier 이고, 이 판의 최대
   리스크("재미가 좁은 튜닝 밴드에만 존재")를 재는 것이 유일한 목적이다.

   봇은 페르소나가 아니다. 오라클도 reads 도 거치지 않고 parkStep 을 직접 모는
   **커서 정책 함수**다 — falsifier 는 게이트 밖 도구다.

   저장소 루트에서 (경로에 공백이 있으니 따옴표로) 실행한다:
     node docs/superpowers/plans/2026-08-03-plaza-measure.js <mode>

   모드:
     bots        네 정책 x 시드 1..10 x 1런 — delivered/hearts/crashes/reason + 평균
     doublebind  greedy 런의 매 박마다 스펙 §6-2 술어 — 시드별 성립 박 수 + 창 민감도
     admission   시드 1..40 admits 스윕 + whys 델타 + **오라클 토글 인구조사**(시드 1..12 x 인격 6)

   ── admission 실측 (2026-08-04, Task 6 이 reads 를 배선한 뒤) ──────────────────
     admits            **40/40** · 거절 히스토그램 델타 {complete:0, dead:0, few:0}
     오라클 토글       **0회 -> 72회** / 72 런 (런당 정확히 1회, 라이브 박 3558)
     오라클 배달       234/720 -> **720/720** · reason death 72 -> **complete 72**
   토글 0회였던 판이 무엇이었는지는 아래 "표 밖에서 같이 읽어야 할 것"에 그대로 남겨 둔다 —
   그 기록이야말로 이 모드가 토글을 함께 찍는 이유다. 다만 **런당 유효 토글이 여전히 1회**인
   것은 변하지 않았다(shut1 이 greedy 와 비긴 그 사실이 오라클에서도 재현된다): 오라클도
   가운데 문간을 한 번 빨강으로 돌리고 떠난다(최종 신호 [true,false,true]).

   `doublebind` 의 검색 창 W 는 밖으로 나와 있다 (스펙이 정하지 않는 수라 하네스가 고른 것이다):
     DB_WINDOW=20 node ... doublebind      또는      node ... doublebind 20
   두 모드 모두 **판정표 네 행을 전부** 찍고, 자기가 못 재는 행은 "판정 불가"로 명시한다.

   ── 실측 (2026-08-04 **재스윕**, 시드 1..10, 각 1런 = 봇당 10런, 배달 만점 10명/런) ──

   ** 이 수치는 Task 4b 의 편성표 수정 뒤에 다시 잰 것이다.** 그 수정: 색이 입구와 같은
   패리티(i%2)를 쓰던 결합을 끊고 색 주기를 4 로 바꿨다(engine.js `_parkPlazaBuild`).
   전: 벨트 횡단자 32/100, 판정 시드 10 개 중 8 개가 횡단자 1~2 명(한 시드 비트가 판
   전체의 횡단량을 정했다). 후: **매 시드 정확히 5/10, 총 50/100** — 스펙 §3 확정 문구
   ("절반의 교통이 벨트를 건넌다")가 이제 매 판의 사실이다. 옛 수치는 각 절에 병기한다.

   | 봇                   | 배달 평균 | 총 배달 | ♥평균 | 사고 | 토글 | death | complete |
   |----------------------|----------|---------|-------|------|------|-------|----------|
   | allclose (전부-닫기)   |   5.80   |  58/100 | 0.30  |  27  | 211  |   9   |     1    |
   | allignore (전부-무시)  |   3.60   |  36/100 | 0.00  |  30  |   0  |  10   |     0    |
   | greedy (1-ply 트리아지) |  10.00  | 100/100 | 3.00  |   0  |  10  |   0   |    10    |
   | shut1 (= shutOnce1)   |  10.00   | 100/100 | 3.00  |   0  |  10  |   0   |    10    |
   (전: allclose 7.40 · allignore 7.50 · greedy 10.00 · shut1 10.00)

   기준선 강건성: 가드 없는 축자 greedy 변종도 100/100·사고 0·토글 10 이다(전: 토글 3).
   판정은 기준선 정의에 강건하다. **그리고 이제 기준선이 실제로 조종을 한다** — 아래
   출퇴근 경제 절을 볼 것(전에는 greedy 가 10 런에 토글 3 회뿐이었다).

   shut1 재도출 (정책군 스윕, 같은 시드 범위):
     shutOnce0     36/100  사고 30 토글 10  death 10   (전: 75/100 사고 9  death 3)
     shutOnce1    100/100  사고 0  토글 10  death 0    <- 이긴 정책 = 표의 shut1
     shutOnce2     36/100  사고 30 토글 10  death 10   (전: 75/100 사고 9  death 3)
     shutCycle1/2  65/100  사고 18 토글 121 death 6
     shutCycle1/3  72/100  사고 15 토글 102 death 5
     shutCycle1/4  56/100  사고 24 토글 66  death 8
     shutCycle1/6  67/100  사고 15 토글 55  death 5
   지배 전략은 그대로다: "**한 번** 닫고 떠나기"(커서 (6,5) -> D,D 로 sig1 (6,7), 3박째
   stay 한 번 -> 문간 1 영구 빨강). 그러나 그 주변 정책들의 성적은 전부 무너졌다 —
   sig0·sig2 를 닫는 정책은 75 -> 36 으로, 유휴는 75 -> 36 으로 떨어졌다. 즉 **문간 1 을
   닫는다는 그 한 수만이 여전히 유효하다.**

   출퇴근 경제 (이 설계의 주장을 직접 재는 수):
     토글 0회로 이미 만점인 시드 **0/10** (전: **7/10** — [2,3,4,5,7,9,10])
     greedy 가 실제로 쓴 토글: 시드별 [1,1,1,1,1,1,1,1,1,1] = **10회 / 10런** (전: 3회)
     신호기 칸에서 stay 를 낸 박의 비율 2.03% (전: 0.67%)
   **판이 더 이상 저절로 풀리지 않는다.** 무인 커서(전부-무시)는 이제 10/10 시드에서
   death 이고 배달 36/100 이다(전: 7 시드 완주, 75/100). 탑재 오라클도 마찬가지로
   시드 2·7·11 전부 death 다(PLAZA-TOGGLE-BITES 의 갱신된 핀). 그러나 **런당 유효 토글은
   여전히 한 번**이다: shut1 이 greedy 와 100 = 100 으로 비긴다. "커서의 이동 시간이 곧
   난이도"(스펙 §1·§3-1)는 **여전히 성립하지 않는다** — 필요 조건이 0회에서 1회로 올라갔을
   뿐, 왕복은 한 번도 청구되지 않는다.

   double-bind (스펙 §6-2, 창 12박, 시드 1..10):
     [기준] greedy 런    raw 0/10 · verified 0/10 · strict 0/10 (라이브 박 493, 전 450)
     [통제A] 전부-무시 런  raw 0/10 · verified 0/10 · strict 0/10 (라이브 박 274, 전 367)
     [통제B] 전부-닫기 런  raw 0/10 · verified 0/10 · strict 0/10 (라이브 박 429, 전 442)
     세 런 1196 박 전부에서 **한 박에 임박 사고를 가진 서로 다른 문간의 최대 수 = 1**
     (전: 1259 박 전부에서 1). 술어의 첫 절이 여전히 한 번도 서지 않는다.
     라이브 사고: greedy 0 건 · 전부-무시 **30건** (6,8)x15 (6,3)x15 (전 9건, (6,8)x9)
     · 전부-닫기 27건 (3,7)x8 (6,5)x6 (3,6)x3 (9,3)x3 (6,4)x3 (6,6)x2 (9,6)x1 (3,9)x1.
     **횡단은 두 배가 됐는데 문간 압력은 여전히 하나에 몰린다.** 무토글 진단(하트 무한,
     시드 1..10)의 문간별 주민-박: 문간0 8 · **문간1 56** · 문간2 6 (전: 4 / 56 / 7).
     원인은 이제 편성표가 아니라 **입구·출구 기하**다: 입구 둘이 x=6 열에 있고 가운데
     문간도 x=6 이라, 북의 파랑도 남의 빨강도 같은 칸으로 빨려 들어간다.

   창 민감도 — W 가 이 0/10 을 가둔 것이 아님을 매 라운드 스스로 증명한다
   (`doublebind` 이 기준 런에 대해 자동으로 찍는다. 아래는 세 런 전부의 재실측):

     W    greedy(maxDoors/raw)   전부-무시(maxDoors/raw)   전부-닫기(maxDoors/raw)
      6            1 / 0/10               1 / 0/10                1 / 0/10
     12            1 / 0/10               1 / 0/10                1 / 0/10
     16            1 / 0/10               1 / 0/10                1 / 0/10
     20            1 / 0/10               1 / 0/10                1 / 0/10
     24            1 / 0/10               1 / 0/10                1 / 0/10
     30            1 / 0/10             **3** / 0/10              1 / 0/10
     40          **3** / 0/10           **3** / 0/10            **2** / 0/10
     60          **3** / 0/10           **3** / 0/10            **3** / 0/10

   **이 표가 0/10 을 인공물이 아니라고 못 박는다.** 창을 넓히면 술어 코드는 한 박에
   문간 **셋**이 뜨거운 상황도 실제로 보고한다(전부-무시 런은 W=30 부터, 나머지는 W=40
   부터) — 즉 첫 절을 보고할 능력이 코드에 있다. 그런데 `raw` 는 어느 W 에서도 0 이다.
   그러니 술어를 막는 것은 창이 아니라 **보드**다: 두 문간이 뜨거워도 같은 박에 임박하지
   않거나, 임박해도 커서가 순차로 둘 다 닿는다.

   ── 예지기의 알려진 근사 둘 (판정에 영향 없음, 그러나 기하가 바뀌면 물린다) ──────
   * `simForward` 는 **하트 소진도 박자 상한도 모델링하지 않는다.** 개장 시점 동결 80박
     예보의 사고 수는 시드 1: 28회, 시드 2: 28회, 시드 6: 22회, 시드 8: 35회다
     (전: 38 / **0** / 38 / 26 — 시드 2 가 0 에서 28 로 올라간 것이 편성표 수정의 직접
     지문이다. 전에는 그 시드에 벨트를 건너는 주민이 둘뿐이라 예보에 사고가 없었다).
     실제 판은 ♥3 이라 **3회째에 death** 이므로 greedy 는 일어날 수 없는 세계에서
     후보를 채점한다. 모든 후보가 같은 비현실을 공유하므로 순위는 보존된다.
     **다만 이 근사는 이제 전보다 세게 문다** — 모든 시드가 예보 사고 20건 이상인데
     실제 판은 3건에서 끝나기 때문이다. 기하나 하트를 다음에 움직이는 사람은 여기를 볼 것.
   * 전부-빨강 구간에서는 주민이 **무경로**라 `residentPath` 가 [] 를 돌려주고 그 사고는
     어느 문간에도 귀속되지 않는다: 통제 B 에서 예지 사고 표본 419 건 중 **3 건(0.7%)**
     미귀속(전: 287 건 중 14 건 = 4.9%; 기준·통제 A 는 여전히 0건). 방향은 문간 압력의
     **과소평가**이므로 없는 double-bind 를 만드는 쪽이 아니라 있는 것을 놓치는 쪽이다.

   ── 판정 (스펙 §6 / 플랜 Task 4b 재판정) ───────────────────────────────────
     행1 전부-닫기 >= greedy ?  58 < 100  -> 아니다 (전: 74 < 100)
     행2 전부-무시 >= greedy ?  36 < 100  -> 아니다 (전: 75 < 100)
     행3 double-bind < 3/10  ?  0/10      -> **그렇다. 이 행이 여전히 켜진다.**
     행4 둘 다 미만 ∧ db >= 3/10 ?        -> 아니다 (db 0/10)
   **네 행의 판정은 하나도 뒤집히지 않았다.** 행1·2 는 오히려 더 크게 꺼졌다(퇴화 봇이
   전보다 훨씬 못한다) — 즉 **Task 5(patience)는 이번에도 켜지지 않는다.**

   행3 의 처방("신호기 기하 재조정")은 **이미 소진되었다**: 벨트 gap 좌표 960 후보 전수
   스윕이 전부 0/10 이었고, 커서 정책과 무관한 상한(모든 보행칸을 커서 자리로 시험)까지
   밀어도 천장이 2/10 이었다(geometry-search-report.md). 그 보고가 지목한 진짜 병목이
   **편성표의 색×입구 패리티 결합**이었고 Task 4b 가 그것을 고쳤다. 횡단은 32/100 ->
   50/100 으로, 매 시드 5명으로 올라갔다. 그런데 **double-bind 는 그대로 0/10 이다.**

   두 번째 벽이 드러났다 — **입구·출구 기하**다. 무토글 진단의 문간별 주민-박은
   문간0 8 · 문간1 56 · 문간2 6 으로 편성표 수정 전(4 / 56 / 7)과 사실상 같다. 입구 둘이
   x=6 열에 있고 가운데 문간도 x=6 이므로, 횡단 트래픽이 두 배가 돼도 **전부 같은 문간을
   쓴다.** 두 문간이 같은 박에 급해질 재료가 여전히 판에 없다. 기하 스윕은 gap 의 x
   좌표만 움직였고 입구 (6,1)/(6,10) 과 출구 (10,3)/(1,9) 는 고정 목록이었다 — 즉
   **다음 레버가 있다면 그것은 입구·출구의 배치이지 gap 좌표가 아니다.** 다만 그 결정은
   이 하네스의 권한이 아니다. 이 하네스는 이번에도 어떤 레버도 스스로 당기지 않았다
   (6박 핀·4박 간격·기하·인원 전부 불변).

   ** 표 밖에서 같이 읽어야 할 것 **: shut1 은 greedy 를 **이기지 않는다 — 천장에서
   비긴다**(둘 다 100/100 = 이 보드의 만점). 그러나 그 우려의 실질은 살아 있다:
   이제 커서 없이 만점인 시드는 **0/10** 이지만(전 7/10), 나머지를 푸는 데 필요한
   토글은 여전히 **런당 한 번**이다. "커서의 이동 시간이 곧 난이도"(스펙 §1·§3-1)는
   아직 성립하지 않는다 — 필요 조건이 0회에서 1회로 올라갔을 뿐이고, 왕복(6박 핀)은
   한 번도 청구되지 않는다.

   ── 5키 합법성 (모든 봇이 지킨 것, 하네스가 런타임에 강제한다) ──────────────
   봇이 낼 수 있는 문자열은 리터럴 집합 {'U','D','L','R','stay'} 뿐이고(LEGAL_KEYS),
   그 밖의 값은 runBot 이 즉시 throw 한다. 나아가 매 박 세 가지를 실측한다:
     (a) parkStep 의 반환 `noise` 플래그 — 한 번이라도 서면 그 런은 INVALID 로
         찍히고 즉시 중단된다(엔진이 거부한 키는 박자를 올리지도 않는다).
     (b) 커서 변위 — 한 박에 맨해튼 거리 2 이상 움직인 박이 있으면 jump 로 센다.
     (c) 신호 상태가 바뀐 박은 반드시 (키 == 'stay') ∧ (직전 커서가 그 신호기 칸)
         이어야 한다 — 아니면 badToggle. 원격/일괄 토글의 부재 증명이다.
   셋 중 하나라도 서면 assertLegal() 이 **throw 한다** — 무효한 수를 조용히 인쇄하지 않는다.
   계측기는 **하나뿐이다**(`guardedStep`/`runBot`): `bots` 도 `doublebind`(census)도 같은 자리를
   지난다. 판정을 나르는 수치가 무가드 경로에서 나오면 안 되기 때문이다.
   재실측: 서로 다른 정책 11종 x 10 시드 = 110 런 · 라이브 박 **4221** 에서 noise 0 ·
   jump 0 · badToggle 0 (전: 4410 박). 라이브 박이 줄어든 것은 퇴화 봇이 더 일찍
   death 로 끝나기 때문이다 — 판이 어려워졌다는 뜻이지 계측이 얕아졌다는 뜻이 아니다.
   (`bots` 모드는 shutOnce1 을 정책군과 표에서 두 번 돌리므로 스윕은 12회다.)
   ========================================================================= */
const path = require('path');
const ROOT = path.resolve(__dirname, '..', '..', '..');
const E = require(path.join(ROOT, 'engine.js'));

const SEEDS = 10;              // 스펙 §6 통과 기준의 시드 범위 (1..10)
const ADMIT_SEEDS = 40;        // Task 6 admits 스윕의 범위
const H = 6;                   // greedy 의 예지 지평(박). 플랜이 못 박은 수다
// double-bind 술어의 사고 탐색 창(박). **스펙은 이 수를 정하지 않는다 — 하네스의 자기 선택이다.**
// 기본 12 는 술어가 수학적으로 발화 가능한 최대 지평(가장 먼 순차 처리 = 6+1+6+1 ≈ 14~19박)보다
// 작으므로, 침묵하는 상수 하나가 판정을 가둘 수 있다. 그래서 밖으로 뺐다:
//   DB_WINDOW=20 node ... doublebind      또는      node ... doublebind 20
// 그리고 `doublebind` 는 W 를 명시하지 않으면 민감도 표(DB_WINDOW_SWEEP)를 함께 찍는다.
const DB_WINDOW_SWEEP = [6, 12, 16, 20, 24, 30, 40, 60];
const _dbArg = Number(process.env.DB_WINDOW || process.argv[3] || 0);
const DB_WINDOW = _dbArg > 0 ? _dbArg : 12;
const DB_WINDOW_EXPLICIT = _dbArg > 0;
const LEGAL_KEYS = ['U', 'D', 'L', 'R', 'stay'];   // 엔진의 _PARK_MOVES 순서 그대로 (타이브레이크도 이 순서)
const KEYSET = new Set(LEGAL_KEYS);
const MV = { U: { x: 0, y: -1 }, D: { x: 0, y: 1 }, L: { x: -1, y: 0 }, R: { x: 1, y: 0 }, stay: { x: 0, y: 0 } };
// 주민 BFS 의 타이브레이크 순서(상>우>하>좌). 엔진의 _PARK_PLAZA_DIRS 와 같은 순서여야
// 여기서 재구성한 경로가 엔진이 실제로 걷는 경로와 같다 — 그 배열은 export 되지 않는다.
const DIRS = [{ x: 0, y: -1 }, { x: 1, y: 0 }, { x: 0, y: 1 }, { x: -1, y: 0 }];
const BELT_Y = 6;

const build = (seed) => E._parkPlazaBuild(E._parkPlazaCell(seed));
const curKey = (st) => st.pos[0].y * st.N + st.pos[0].x;

/* ---- 기하. 벽·문간·신호기·동료 위치는 전부 상수라 시드를 타지 않는다(편성표만 시드를
   먹는다). 그래서 한 번만 재고 캐시한다. */
let _G = null;
function geom() {
  if (_G) return _G;
  const st = build(1), n = st.N, Z = st.park.plaza;
  const mateK = st.pos[1] ? st.pos[1].y * n + st.pos[1].x : -1;
  // 커서 그래프: 벽 + 출구 보석 두 칸(등록부의 legalMask('me')) + 동료 칸(엔진의 점유 규칙).
  const cursorBlocked = (k) => st.wall.has(k) || k === Z.exitR || k === Z.exitB || k === mateK;
  // 주민 그래프(신호 무시): 벽만. 봇이 "이 주민은 어느 문간을 쓰고 싶은가"를 물을 때 쓴다.
  const wallOnly = (k) => st.wall.has(k);
  const bfs = (srcKey, blocked) => {
    const d = new Array(n * n).fill(Infinity); d[srcKey] = 0; const q = [srcKey];
    for (let h = 0; h < q.length; h++) {
      const k = q[h], x = k % n, y = (k / n) | 0;
      for (const dd of DIRS) {
        const nx = x + dd.x, ny = y + dd.y;
        if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
        const nk = ny * n + nx;
        if (d[nk] < Infinity || blocked(nk)) continue;
        d[nk] = d[k] + 1; q.push(nk);
      }
    }
    return d;
  };
  _G = {
    n, Z, mateK, cursorBlocked, bfs,
    sigDist: Z.sigKeys.map(k => bfs(k, cursorBlocked)),     // 커서 그래프에서 신호기 i 로부터의 거리
    doorDist: Z.doorKeys.map(k => bfs(k, wallOnly)),        // 주민 그래프에서 문간 i 로부터의 거리
  };
  return _G;
}

// stepToward(st, targetKey): 커서를 목표로 한 칸. 목표에서 잰 BFS 거리가 1 줄어드는 이웃을
// U>D>L>R 순으로 고른다(엔진의 _PARK_MOVES 순서 — 결정론적 타이브레이크). 도달 불가면 hold.
function stepToward(st, targetKey) {
  const G = geom(), n = G.n;
  const d = G.sigDist[G.Z.sigKeys.indexOf(targetKey)] || G.bfs(targetKey, G.cursorBlocked);
  const c = st.pos[0], here = c.y * n + c.x;
  if (!isFinite(d[here])) return hold(st);
  if (d[here] === 0) return hold(st);
  for (const k of ['U', 'D', 'L', 'R']) {
    const nx = c.x + MV[k].x, ny = c.y + MV[k].y;
    if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
    const nk = ny * n + nx;
    if (G.cursorBlocked(nk)) continue;
    if (d[nk] === d[here] - 1) return k;
  }
  return hold(st);
}

// hold(st): "이번 박에는 아무것도 하지 않는다"의 합법 표현. 신호기 위에서의 'stay' 는 토글이라
// 아무것도 안 하는 것이 아니므로, 신호기 위라면 옆 칸(신호기 아닌 칸)으로 한 칸 비켜선다.
// 이 2박(비켜서기 + 되돌아오기)은 봇의 부담이지 엔진의 결함이 아니다 — 스펙 §3-6 의 규칙 그대로다.
function hold(st) {
  const G = geom(), n = G.n, c = st.pos[0], here = c.y * n + c.x;
  if (G.Z.sigKeys.indexOf(here) < 0) return 'stay';
  for (const k of ['U', 'D', 'L', 'R']) {
    const nx = c.x + MV[k].x, ny = c.y + MV[k].y;
    if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
    const nk = ny * n + nx;
    if (G.cursorBlocked(nk) || G.Z.sigKeys.indexOf(nk) >= 0) continue;
    return k;
  }
  return 'stay';   // 갇힐 수 없는 기하지만, 갇히면 토글이라도 하는 편이 noise 보다 낫다
}

/* ================= 예지 시뮬레이터 ==================================================
   봇의 예지와 §6-2 술어는 둘 다 "신호를 이렇게 두면 앞으로 무슨 일이 나는가"를 묻는다.
   그 답을 엔진이 실제로 쓰는 함수(_parkPlazaResidentIntent / _parkPlazaResolve /
   _parkPlazaSpawnTick)로 낸다 — 규칙을 하네스가 다시 쓰면 하네스가 재는 것은 엔진이
   아니라 하네스가 된다. 배달만 여기서 흉내낸다(_parkPlazaDeliver 는 export 되지 않고,
   그 안의 점수·보석·_parkAdvanceDest 는 예지에 필요 없다).                            */

function simClone(st) {
  const p = st.park, dz = p.dyn.plaza;
  return {
    N: st.N, wall: st.wall, fx: [],
    park: {
      plaza: p.plaza,                                   // 불변 앵커 — 공유해도 안전하다
      dyn: {
        beat: p.dyn.beat,
        ents: p.dyn.ents.map(e => ({ ...e })),
        plaza: {
          signals: dz.signals.slice(), sched: dz.sched, // sched 는 시드 순수·불변
          next: dz.next, crashes: [], delivered: dz.delivered,
          remainR: dz.remainR, remainB: dz.remainB,
          delayed: dz.delayed, slip: dz.slip, lastSpawnBeat: dz.lastSpawnBeat,
        },
      },
    },
  };
}

const doorShut = (S, key) => {
  const i = S.park.plaza.doorKeys.indexOf(key);
  return i >= 0 && !S.park.dyn.plaza.signals[i];
};

// residentPath(S, ent): 그 주민이 지금 신호 아래 걸을 최단로 전체(첫 칸 ... 출구).
// 규칙은 _parkPlazaResidentIntent 와 한 글자도 다르지 않다(벽·닫힌 문간·쓰러진 몸,
// 상>우>하>좌 타이브레이크) — 다른 것은 첫 걸음 대신 경로를 통째로 돌려준다는 것뿐이다.
// 사고를 "어느 문간의 관할인가"로 귀속시키는 데만 쓴다.
function residentPath(S, ent) {
  const n = S.N;
  // 엔진의 첫 줄과 **같은** 가드다: `ent.stun > 0 || ent.done` 이면 그 주민은 이번 박에 걷지 않는다
  // (engine.js:22562). done 만 보던 시절에도 실측 불일치는 0 이었지만 — 사고 당사자는 정의상
  // 기절 상태일 수 없어서(기절자는 held 라 다툼에 못 들어간다) 우연히 일치한 것이지 등가가 아니었다.
  // 기하가 바뀌면 갈라진다. 한 줄이므로 지금 맞춘다.
  if (ent.stun > 0 || ent.done) return [];
  const src = ent.y * n + ent.x;
  const numb = new Set();
  for (const o of S.park.dyn.ents) if (o !== ent && o.stun > 0 && !o.done) numb.add(o.y * n + o.x);
  const dist = new Array(n * n).fill(Infinity), parent = new Array(n * n).fill(-1);
  dist[src] = 0; const q = [src];
  for (let h = 0; h < q.length; h++) {
    const kk = q[h], x = kk % n, y = (kk / n) | 0;
    for (const d of DIRS) {
      const nx = x + d.x, ny = y + d.y;
      if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
      const nk = ny * n + nx;
      if (dist[nk] < Infinity) continue;
      if (S.wall.has(nk) || doorShut(S, nk) || numb.has(nk)) continue;
      dist[nk] = dist[kk] + 1; parent[nk] = kk; q.push(nk);
    }
  }
  if (!isFinite(dist[ent.exitKey])) return [];
  const out = []; let cur = ent.exitKey;
  while (cur !== src) { out.push(cur); cur = parent[cur]; }
  return out.reverse();
}

// simBeat(S, attribute): 한 박을 스펙 §4 의 순서대로 민다. 커서 입력(1)과 patience(2·5)는
// 호출자가 신호를 미리 뒤집는 것으로 표현한다 — 엔진에서도 토글은 tick **앞**에 발효한다.
function simBeat(S, attribute) {
  S.park.dyn.beat++;
  const ents = S.park.dyn.ents, n = S.N, dz = S.park.dyn.plaza;
  const paths = attribute ? ents.map(e => residentPath(S, e)) : null;
  const intents = ents.map(e => E._parkPlazaResidentIntent(S, e));      // §4-3
  const rested = ents.map(e => e.stun > 0);
  const fake = { st: S, hearts: 0 };
  const mark = dz.crashes.length;
  E._parkPlazaResolve(fake, intents);                                    // §4-4
  const fresh = dz.crashes.slice(mark);
  if (paths) for (const c of fresh) {
    const doors = new Set();
    for (const m of c.members) for (const k of paths[m]) {
      const di = S.park.plaza.doorKeys.indexOf(k);
      if (di >= 0) doors.add(di);
    }
    c.doors = Array.from(doors).sort();
  }
  for (let i = 0; i < ents.length; i++) if (rested[i] && ents[i].stun > 0) ents[i].stun--;
  for (const e of ents) {                                                // §4-6 (점수·보석 없이)
    if (e.done || e.y * n + e.x !== e.exitKey) continue;
    e.done = true; dz.delivered++;
    if (e.color === 'R') dz.remainR--; else dz.remainB--;
  }
  E._parkPlazaSpawnTick(fake);                                           // §4-7
  return fresh;
}

// simForward(st, T, flip): 지금 상태에서 T 박을 굴린다. flip = {at, sig} 이면 offset `at`
// (1 = 바로 다음 박) 의 주민 의도 수집 **전에** 그 신호를 뒤집는다 — 커서가 그 박에 신호기
// 위에서 stay 를 낸 것과 같은 타이밍이다. 반환: 그 창에서 난 사고들(absolute beat 포함).
//
// **이 예지는 하트 소진도 박자 상한도 모델링하지 않는다.** 종단을 무시하고 T 박을 끝까지 민다.
// 그래서 예보가 "일어날 수 없는 세계"로 넘어갈 수 있다: 시드 1·6·8 을 개장 시점에서 80박 동결
// 전개하면 사고가 각각 38·38·36 회 나오는데(2박마다 (6,8) 에서 한 번 — 기절 1박이 풀리면 곧바로
// 재충돌), 실제 판은 ♥3 이라 **3회째에 death** 다. greedy 는 그 세계에서 후보를 채점한다.
// 판정에는 영향이 없다(모든 후보가 같은 비현실을 공유하므로 순위는 보존되고, greedy 는 어차피
// 이 보드에서 만점을 낸다). 그래도 다음 사람이 알아야 할 사실이라 여기 적는다 — 기하가 바뀌어
// 하트가 실제로 빠듯해지면 이 근사가 물기 시작한다.
function simForward(st, T, flip, attribute) {
  const S = simClone(st);
  const out = [];
  for (let t = 1; t <= T; t++) {
    if (flip && flip.at === t) S.park.dyn.plaza.signals[flip.sig] = !S.park.dyn.plaza.signals[flip.sig];
    const fresh = simBeat(S, attribute);
    for (const c of fresh) out.push({ ...c, off: t });
    if (S.park.dyn.plaza.delivered >= E.PARK_PLAZA_COUNT) break;
  }
  return out;
}

/* ================= 봇 넷 ============================================================ */

// 커서에서 각 신호기까지의 박. sigDist 는 신호기에서 잰 거리이고 그래프가 무향이라 그대로 쓴다.
const distsToSigs = (st) => { const G = geom(), h = curKey(st); return G.sigDist.map(d => d[h]); };

/* --- 1. 전부-닫기 (스펙 §6 표) ------------------------------------------------------
   개장 즉시 세 신호로 순회하며 전부 빨강, 그 뒤로는 "가장 오래 기다린 행렬"의 신호만
   1박 개방 후 재폐쇄로 하나씩 직렬 방류한다.
   * 가장 오래 기다린 행렬 = 아직 배달되지 않고 벨트를 **건너야 하는** 주민 중 최고령자가
     쓰고 싶어 하는 문간. "쓰고 싶어 하는 문간" = 신호를 무시한 벽-only 그래프에서
     dist(주민→문간) + dist(문간→제 출구) 를 최소화하는 문간(동률이면 낮은 인덱스).
     나이 = 현재 박 − 그 주민을 처음 본 박.
   * 1박 개방 = 신호기 위 stay 두 번(첫 stay 로 초록, 그 박의 주민 이동이 통과, 다음 stay 로
     다시 빨강). 그래서 문간은 정확히 한 박 열린다. */
const allclose = {
  name: 'allclose',
  init: () => ({ phase: 'shut', target: -1 }),
  move(P, S, ctx) {
    const st = P.st, dz = st.park.dyn.plaza, Z = st.park.plaza;
    const onSig = Z.sigKeys.indexOf(curKey(st));
    const green = [0, 1, 2].filter(i => dz.signals[i]);
    if (S.phase === 'close') {                       // 지난 박에 연 문을 다시 닫는다
      S.phase = 'pick';
      if (onSig === S.target) return 'stay';
    }
    if (S.phase === 'open') {
      if (onSig !== S.target) return stepToward(st, Z.sigKeys[S.target]);
      S.phase = 'close'; return 'stay';              // 초록 — 이 박 하나만
    }
    if (S.phase === 'pick' && green.length) S.phase = 'shut';   // 새는 문이 있으면 먼저 닫는다
    if (S.phase === 'shut') {
      if (!green.length) S.phase = 'pick';
      else {
        const d = distsToSigs(st);
        let best = green[0];
        for (const i of green) if (d[i] < d[best]) best = i;
        if (onSig === best) return 'stay';           // 빨강
        return stepToward(st, Z.sigKeys[best]);
      }
    }
    const t = longestWaitDoor(P, ctx);
    if (t < 0) return hold(st);
    S.target = t;
    if (onSig === t) { S.phase = 'close'; return 'stay'; }
    S.phase = 'open';
    return stepToward(st, Z.sigKeys[t]);
  },
};

function longestWaitDoor(P, ctx) {
  const st = P.st, n = st.N, G = geom(), beat = st.park.dyn.beat;
  let bestDoor = -1, bestAge = -1;
  for (const e of st.park.dyn.ents) {
    if (e.done) continue;
    const side = e.y < BELT_Y ? -1 : (e.y > BELT_Y ? 1 : 0);
    const eside = ((e.exitKey / n) | 0) < BELT_Y ? -1 : 1;
    if (side !== 0 && side === eside) continue;      // 건널 일이 없는 주민은 행렬이 아니다
    const c = e.y * n + e.x;
    let want = -1, bestCost = Infinity;
    for (let i = 0; i < 3; i++) {
      const cost = G.doorDist[i][c] + G.doorDist[i][e.exitKey];
      if (cost < bestCost) { bestCost = cost; want = i; }
    }
    if (want < 0 || !isFinite(bestCost)) continue;
    const seen = ctx.firstSeen.has(e.spawnIdx) ? ctx.firstSeen.get(e.spawnIdx) : beat;
    const age = beat - seen;
    if (age > bestAge || (age === bestAge && want < bestDoor)) { bestAge = age; bestDoor = want; }
  }
  return bestDoor;
}

/* --- 2. 전부-무시 -------------------------------------------------------------------
   토글 0회. 매 박 'stay' 가 아닌 고정 순찰이고, 순찰 칸 넷 중 신호기는 하나도 없다.
   커서 시작 (6,5) 에서 R,U,L,D 를 무한 반복 → (7,5)(7,4)(6,4)(6,5). sig 는 (3,5)(6,7)(9,5)
   이므로 이 루프는 영원히 신호기를 밟지 않는다 — 밟더라도 stay 를 내지 않으니 토글은 0 이다. */
const allignore = {
  name: 'allignore',
  init: () => ({ i: 0 }),
  move(P, S) { const k = ['R', 'U', 'L', 'D'][S.i % 4]; S.i++; return k; },
};

/* --- 3. greedy 기준선 (1-ply 트리아지) ----------------------------------------------
   매 박:
     (a) 신호를 동결한 채 H=6 박을 전개한다. 사고가 없으면 아무것도 하지 않는다(hold).
     (b) 사고가 보이면 후보 넷을 각각 같은 창 HE 박으로 전개해 비교한다:
           no-op, 그리고 신호기 i (i=0,1,2) 로 **걸어가서**(d_i 박) 토글(+1박).
         후보의 발효 시점을 offset d_i+1 로 두는 것이 이 판의 핵심이다 — 출퇴근을 공짜로
         치면 기준선이 있지도 않은 능력을 갖게 되고, 그러면 퇴화 봇 비교가 통째로 거짓이 된다.
         창 HE = H + max_i d_i + 1 로 모든 후보에 동일하게 준다(먼 신호기의 효과가 창 밖에서
         잘리면 비교가 거리에 편향된다).
     (c) 점수 = (창 안 사고 수, 첫 사고를 얼마나 늦췄나) 사전식. no-op 보다 **엄격히** 나은
         후보만 채택한다 — 동률 토글은 신호를 무의미하게 되돌리는 짓이라 금지다.
         동률 후보끼리는 가까운 신호기, 그다음 낮은 인덱스.
     (d) 채택한 신호기로 한 칸 걷고, 그 위에 서 있으면 stay(=토글).
   매 박 다시 계획한다(=greedy). 도중에 상황이 바뀌면 목표도 바뀐다. */
const greedy = {
  name: 'greedy',
  init: () => ({}),
  move(P) {
    const st = P.st, Z = st.park.plaza;
    const near = simForward(st, H, null, false);
    if (!near.length) return hold(st);                        // 임박한 사고 없음
    const d = distsToSigs(st);
    const maxD = Math.max(...d.filter(isFinite));
    const HE = H + (isFinite(maxD) ? maxD : 0) + 1;
    const score = (list) => {
      const first = list.length ? Math.min(...list.map(c => c.off)) : HE + 1;
      return [list.length, -first];
    };
    const better = (a, b) => a[0] !== b[0] ? a[0] < b[0] : a[1] < b[1];
    const base = score(simForward(st, HE, null, false));
    let pick = -1, pickScore = null, pickD = Infinity;
    for (let i = 0; i < 3; i++) {
      if (!isFinite(d[i])) continue;
      const s = score(simForward(st, HE, { at: d[i] + 1, sig: i }, false));
      if (!better(s, base)) continue;                       // no-op 보다 엄격히 나아야 채택
      if (pick < 0 || better(s, pickScore) || (!better(pickScore, s) && d[i] < pickD)) {
        pick = i; pickScore = s; pickD = d[i];
      }
    }
    if (pick < 0) return hold(st);
    if (Z.sigKeys.indexOf(curKey(st)) === pick) return 'stay';
    return stepToward(st, Z.sigKeys[pick]);
  },
};

/* --- 3b. greedy 변종 (가드 없음) — 기준선 강건성 통제 --------------------------------
   판정표의 두 행이 "퇴화 봇이 greedy 이상인가"를 묻기 때문에 **기준선이 약하면 판정이
   거짓말을 한다**(Task 3 의 임시 `guard` 는 토글을 0회 해서 전부-무시와 동점이었다).
   그래서 플랜 문장을 축자 그대로 옮긴 변종도 같이 잰다: H=6 창에서 가장 이른 사고를 찾고,
   그 사고에 얽힌 주민의 최단로가 지나는 문간 중 가까운 것으로 걸어가 **조건 없이** 토글.
   반사실 채점도, "no-op 보다 나을 때만" 가드도 없다. 두 변종의 판정이 같으면 그 판정은
   기준선 정의에 강건하다. */
const greedyNaive = {
  name: 'greedyNaive',
  init: () => ({}),
  move(P) {
    const st = P.st, Z = st.park.plaza;
    const near = simForward(st, H, null, true);
    if (!near.length) return hold(st);
    let first = near[0];
    for (const c of near) if (c.off < first.off) first = c;
    const doors = first.doors || [];
    if (!doors.length) return hold(st);
    const d = distsToSigs(st);
    let pick = doors[0];
    for (const i of doors) if (d[i] < d[pick]) pick = i;
    if (Z.sigKeys.indexOf(curKey(st)) === pick) return 'stay';
    return stepToward(st, Z.sigKeys[pick]);
  },
};

/* --- 4. shut1 — Task 3 이 하네스 없이 발견한 지배 전략 -------------------------------
   여기서 **다시 도출한다**(모드 bots 가 표 위에 그 스윕을 찍는다). 정책군은 두 가지다:
     shutOnce(i)  : 신호기 i 로 걸어가 한 번 빨강으로 돌리고, 비켜서서 영원히 그대로 둔다.
     shutCycle(i,p): 신호기 i 위에서 p 박 주기로 토글을 반복한다(브리프가 말한 "3박마다 한 번"
                    이 이쪽이다 — 실측이 어느 쪽인지 표가 답한다).
   `bots` 표의 넷째 줄은 그 스윕에서 이긴 정책을 쓴다. */
function shutOnce(i) {
  return {
    name: `shutOnce${i}`,
    init: () => ({}),
    move(P) {
      const st = P.st, Z = st.park.plaza, dz = st.park.dyn.plaza;
      if (!dz.signals[i]) return hold(st);                    // 이미 빨강 — 영원히 방치
      if (Z.sigKeys.indexOf(curKey(st)) === i) return 'stay';
      return stepToward(st, Z.sigKeys[i]);
    },
  };
}
// p 박마다 신호기 i 를 한 번 토글한다. 신호기 위의 stay 는 언제나 토글이므로 "가만히 서서
// 쉬는" 수가 없다 — 그래서 쉬는 박에는 옆 칸으로 비켜서고(hold) 때가 되면 되돌아온다.
// 왕복이 2박이라 실현 가능한 최소 주기는 2 다.
function shutCycle(i, p) {
  return {
    name: `shutCycle${i}/${p}`,
    init: () => ({ last: -1e9 }),
    move(P, S) {
      const st = P.st, Z = st.park.plaza, beat = st.park.dyn.beat + 1;   // 지금 결정하는 박
      if (beat - S.last < p) return hold(st);
      if (Z.sigKeys.indexOf(curKey(st)) !== i) return stepToward(st, Z.sigKeys[i]);
      S.last = beat; return 'stay';
    },
  };
}

/* ================= 런너 (5키 합법성을 런타임에 강제한다) =============================
   계측기는 **하나뿐이다.** `bots` 도 `doublebind` 도 이 함수로만 판을 민다 — 판정을 나르는
   수치가 무가드 경로에서 나오면 안 되기 때문이다(리뷰 Important 2). 봇 정책을 부르는 쪽이
   달라도 5키 규율은 같은 자리에서 강제된다.                                              */
function newTally(label) { return { label, beats: 0, toggles: 0, noise: 0, jumps: 0, badToggle: 0 }; }

// guardedStep: 키 하나를 검사하고, 밀고, 세 가지 물리 검사를 한다. 반환 false = 그 런은 INVALID.
function guardedStep(P, key, tally) {
  const st = P.st, n = st.N;
  if (!KEYSET.has(key)) throw new Error(`${tally.label}: 5키 밖의 입력 ${JSON.stringify(key)}`);
  const before = st.park.dyn.plaza.signals.slice();
  const from = { x: st.pos[0].x, y: st.pos[0].y };
  const onSig = st.park.plaza.sigKeys.indexOf(from.y * n + from.x) >= 0;
  const out = E.parkStep(P, key);
  tally.beats++;
  if (out && out.noise) { tally.noise++; return false; }     // 엔진이 거부한 키 — 박자도 안 올라간다
  const to = st.pos[0];
  if (Math.abs(to.x - from.x) + Math.abs(to.y - from.y) > 1) tally.jumps++;   // 텔레포트·드래그
  const after = st.park.dyn.plaza.signals;
  if (after.some((v, i) => v !== before[i])) {
    tally.toggles++;
    if (!(key === 'stay' && onSig)) tally.badToggle++;        // 원격 토글의 부재 증명
  }
  return true;
}

// 5키 규율은 보고가 아니라 **강제**다. 하나라도 서면 그 수치는 의미가 없으므로 여기서 죽는다.
function assertLegal(t) {
  if (t.noise || t.jumps || t.badToggle)
    throw new Error(`${t.label}: 5키 위반 — noise ${t.noise} jump ${t.jumps} badToggle ${t.badToggle}. 이 측정은 무효다.`);
}

// seeAll: 새로 스폰한 주민의 "처음 본 박"을 적는다(전부-닫기 봇의 행렬 나이가 이걸 읽는다).
function seeAll(st, ctx) {
  for (const e of st.park.dyn.ents) if (!ctx.firstSeen.has(e.spawnIdx)) ctx.firstSeen.set(e.spawnIdx, st.park.dyn.beat);
}

function runBot(seed, bot, onBeat) {
  const st = build(seed);
  const P = E.parkStart(st);
  const S = bot.init ? bot.init(P) : {};
  const ctx = { seed, firstSeen: new Map() };
  const t = newTally(`${bot.name} seed ${seed}`);
  while (!P.over) {
    seeAll(st, ctx);
    if (onBeat) onBeat(st, P);                                // census 의 술어 평가가 여기 붙는다
    if (!guardedStep(P, bot.move(P, S, ctx), t)) break;
  }
  const dz = st.park.dyn.plaza;
  return { seed, bot: bot.name, st, P,
    beats: t.beats, toggles: t.toggles, noise: t.noise, jumps: t.jumps, badToggle: t.badToggle,
    delivered: dz.delivered, hearts: P.hearts, crashes: dz.crashes.length, reason: P.reason, turns: P.turns };
}

function sweep(bot) {
  const rows = [];
  for (let s = 1; s <= SEEDS; s++) rows.push(runBot(s, bot));
  const sum = (f) => rows.reduce((a, x) => a + x[f], 0);
  assertLegal({ label: bot.name, noise: sum('noise'), jumps: sum('jumps'), badToggle: sum('badToggle') });
  return {
    rows, bot: bot.name,
    delivered: sum('delivered'), hearts: sum('hearts'), crashes: sum('crashes'),
    toggles: sum('toggles'), noise: sum('noise'), jumps: sum('jumps'), badToggle: sum('badToggle'),
    deaths: rows.filter(x => x.reason === 'death').length,
    completes: rows.filter(x => x.reason === 'complete').length,
  };
}

/* ================= 모드 1: bots ===================================================== */
function bots() {
  console.log(`bots — 커서 정책 넷 x 시드 1..${SEEDS} x 1런 (오라클·reads 불통과, parkStep 직접 구동)`);
  console.log('');
  console.log('shut1 재도출 — Task 3 의 커밋되지 않은 스크립트를 믿지 않고 정책군을 다시 스윕한다:');
  console.log('  policy            delivered/%d  crashes  toggles  deaths'.replace('%d', SEEDS * E.PARK_PLAZA_COUNT));
  const fam = [];
  for (let i = 0; i < 3; i++) fam.push(shutOnce(i));
  for (const p of [2, 3, 4, 6]) fam.push(shutCycle(1, p));
  let champ = null;
  for (const b of fam) {
    const g = sweep(b);
    console.log(`  ${b.name.padEnd(16)} ${String(g.delivered).padStart(9)}  ${String(g.crashes).padStart(7)}  ${String(g.toggles).padStart(7)}  ${String(g.deaths).padStart(6)}`);
    if (!champ || g.delivered > champ.g.delivered
      || (g.delivered === champ.g.delivered && g.toggles < champ.g.toggles)) champ = { b, g };
  }
  console.log(`  -> 이긴 정책: ${champ.b.name} (배달 ${champ.g.delivered}, 토글 ${champ.g.toggles}). 아래 표의 shut1 은 이것이다.`);
  console.log('');
  const gn = sweep(greedyNaive);
  console.log(`기준선 강건성 — greedy 변종(가드 없음): 배달 ${gn.delivered}/${SEEDS * E.PARK_PLAZA_COUNT}, 사고 ${gn.crashes}, 토글 ${gn.toggles}, death ${gn.deaths}`);
  console.log('  (판정표의 두 행은 "퇴화 봇 >= greedy"를 묻는다 — 약한 기준선은 판정을 뒤집는다)');
  console.log('');

  const shut1 = { ...champ.b, name: 'shut1' };
  const list = [allclose, allignore, greedy, shut1];
  console.log('bot        seed  delivered  hearts  crashes  toggles  turns  reason');
  const sums = [];
  for (const b of list) {
    const g = sweep(b);
    sums.push(g);
    for (const x of g.rows) {
      console.log(`${b.name.padEnd(10)} ${String(x.seed).padStart(4)}  ${String(x.delivered).padStart(9)}  ${String(x.hearts).padStart(6)}  ${String(x.crashes).padStart(7)}  ${String(x.toggles).padStart(7)}  ${String(x.turns).padStart(5)}  ${x.reason}`);
    }
  }
  console.log('');
  console.log(`평균 (시드 1..${SEEDS}, 배달 만점 ${E.PARK_PLAZA_COUNT}명/런):`);
  console.log('bot         mean delivered  mean hearts  total delivered  crashes  toggles  death  complete');
  for (const g of sums) {
    console.log(`${g.bot.padEnd(11)} ${(g.delivered / SEEDS).toFixed(2).padStart(13)}  ${(g.hearts / SEEDS).toFixed(2).padStart(11)}  ${String(g.delivered + '/' + SEEDS * E.PARK_PLAZA_COUNT).padStart(15)}  ${String(g.crashes).padStart(7)}  ${String(g.toggles).padStart(7)}  ${String(g.deaths).padStart(5)}  ${String(g.completes).padStart(8)}`);
  }
  console.log('');
  console.log('5키 합법성 (0 이 아니면 그 봇의 측정은 무효다):');
  for (const g of sums) console.log(`  ${g.bot.padEnd(11)} noise ${g.noise}  jump ${g.jumps}  badToggle ${g.badToggle}`);
  console.log('');
  const gr = sums.find(g => g.bot === 'greedy').delivered;
  const ceil = SEEDS * E.PARK_PLAZA_COUNT;
  const ac = sums.find(g => g.bot === 'allclose').delivered;
  const ai = sums.find(g => g.bot === 'allignore').delivered;
  const sh = sums.find(g => g.bot === 'shut1').delivered;
  printVerdict({ bots: { ac, ai, gr } });
  console.log(`  (참고) shut1 ${sh} ${sh > gr ? '>' : (sh === gr ? '=' : '<')} greedy ${gr}` +
    (sh === gr && gr === ceil ? ' — 동점이고 둘 다 이 보드의 만점이다. 이기는 것이 아니다.' : ''));
  console.log('');
  // 출퇴근 경제 — 이 판의 존재 이유("커서의 이동 시간이 곧 난이도")를 직접 재는 수.
  // 만점을 받는 데 토글이 몇 번 필요한가. 0 이면 그 시드는 커서 없이 저절로 풀린다.
  const ign = sums.find(g => g.bot === 'allignore').rows;
  const grr = sums.find(g => g.bot === 'greedy').rows;
  const free = ign.filter(x => x.delivered === E.PARK_PLAZA_COUNT && x.reason === 'complete').map(x => x.seed);
  console.log('출퇴근 경제 (이 설계의 주장을 직접 재는 수):');
  console.log(`  토글 0회로 이미 만점인 시드: ${free.length}/${SEEDS} — [${free.join(',') || '없음'}]`);
  console.log(`  greedy 가 실제로 쓴 토글: 시드별 [${grr.map(x => x.toggles).join(',')}]  합계 ${grr.reduce((a, x) => a + x.toggles, 0)}회 / ${SEEDS}런`);
  console.log(`  greedy 의 커서가 신호기 칸에서 stay 를 낸 박의 비율: ${(grr.reduce((a, x) => a + x.toggles, 0) / grr.reduce((a, x) => a + x.turns, 0) * 100).toFixed(2)}%`);
}

/* ================= 모드 2: doublebind ===============================================
   스펙 §6-2 의 술어를 greedy 런의 **매 박** 평가한다.

     서로 다른 신호기 s1 != s2 의 관할 문간에서 각각 k1·k2 박 내 충돌이 확정
     (현 신호 상태·현 편성표 유지 가정)이고,
       dist(cursor,s1)+1 <= k1  ∧  dist(cursor,s2)+1 <= k2      (각각은 구할 수 있음)
       두 순서 모두 늦는다:
         dist(c,s1)+1+dist(s1,s2)+1 > k2  ∧  dist(c,s2)+1+dist(s2,s1)+1 > k1

   * "관할"의 조작적 정의: 사고에 얽힌 주민의 **현 신호 아래 최단로가 지나는 문간**.
     사고 칸이 문간 칸 그 자체여야 한다는 축자 해석도 따로 센다(strict 열) — v1 보드에서
     사고는 문간이 아니라 벨트 남쪽 기둥에서 나므로 축자 해석은 구조적으로 0 이 된다.
   * 왜 dist+1 인가: 신호기에 서는 데 d 박, 토글하는 stay 에 1 박. 그리고 토글은 그 박의
     주민 이동 **전에** 발효한다(엔진에서도 onEnter 가 tick 앞이다) — 그래서 offset d+1 의
     사고까지는 구할 수 있고 d 는 왕복이 아니라 편도다.

   ── 스펙 §6 이 재확인을 요구한 지점: "현 신호 상태 유지 가정" x 첫 토글 ──────────────
   k1·k2 는 **신호를 지금 이대로 둔다**는 가정 위의 마감이다. 그런데 술어가 성립했다고
   말하려면 커서는 반드시 첫 토글을 한다 — 그 순간 가정이 깨진다. 세 갈래가 있다:
     (i)  첫 토글이 둘째 사고까지 지워 버린다. s1 을 빨강으로 돌리면 그 문간으로 가던
          행렬이 다른 문간으로 재계획하므로, 둘째 사고의 당사자 동선이 통째로 바뀔 수 있다.
          그러면 double-bind 는 **가짜**다(구할 수 없는 게 아니라 구할 필요가 없어진다).
     (ii) 첫 토글이 둘째 사고를 **앞당긴다**. 재계획한 행렬이 둘째 문간으로 몰리면 k2 가
          줄어 술어는 사후적으로 더 강해진다.
     (iii) 첫 토글이 없던 셋째 사고를 만든다. 술어는 그것을 세지 않는다.
   그래서 이 모드는 술어를 **두 단으로** 센다:
     raw      — 동결 가정 그대로의 술어 (스펙 축자)
     verified — raw 를 만족한 박에서, 첫 토글을 실제로 시뮬레이션해(걸어가서 d1+1 박째
                뒤집는다) 둘째 사고가 **여전히 남아 있고 여전히 늦는지** 확인한 것.
                (i) 에 해당하는 박은 여기서 떨어진다. verified 가 진짜 double-bind 다.
   두 수가 다르면 그 차이가 곧 "동결 가정"의 오차다.                                    */
function census(bot, label, W, quiet) {
  const G = geom();
  if (!quiet) {
    console.log(`${label} — 창 ${W}박, 시드 1..${SEEDS}`);
    console.log('seed  beats  raw  verified  strict  maxDoors  liveCrashes  firstRawBeat');
  }
  let seedsRaw = 0, seedsVer = 0, seedsStrict = 0, totRaw = 0, totVer = 0, totBeats = 0;
  let globalMaxDoors = 0, totCrash = 0, fcCrash = 0, fcUnattr = 0;
  const cellHist = new Map();
  const legal = newTally(label);
  for (let s = 1; s <= SEEDS; s++) {
    let raw = 0, ver = 0, strict = 0, maxDoors = 0, firstRaw = -1;
    // 판정을 나르는 런도 `bots` 와 **같은** 계측기(runBot/guardedStep)를 통과한다(Important 2).
    const r = runBot(s, bot, (st) => {
      const hit = dbAt(st, G, W);
      if (hit.doors > maxDoors) maxDoors = hit.doors;
      if (hit.raw) { raw++; if (firstRaw < 0) firstRaw = st.park.dyn.beat + 1; }
      if (hit.verified) ver++;
      if (hit.strict) strict++;
      fcCrash += hit.fcCrash; fcUnattr += hit.fcUnattr;
    });
    legal.beats += r.beats; legal.noise += r.noise; legal.jumps += r.jumps; legal.badToggle += r.badToggle;
    const live = r.st.park.dyn.plaza.crashes;
    for (const c of live) {
      const kk = `(${c.key % r.st.N},${(c.key / r.st.N) | 0})`;
      cellHist.set(kk, (cellHist.get(kk) || 0) + 1);
    }
    totCrash += live.length;
    totRaw += raw; totVer += ver; totBeats += r.beats;
    if (raw) seedsRaw++;
    if (ver) seedsVer++;
    if (strict) seedsStrict++;
    if (maxDoors > globalMaxDoors) globalMaxDoors = maxDoors;
    if (!quiet) console.log(`${String(s).padStart(4)}  ${String(r.beats).padStart(5)}  ${String(raw).padStart(3)}  ${String(ver).padStart(8)}  ${String(strict).padStart(6)}  ${String(maxDoors).padStart(8)}  ${String(live.length).padStart(11)}  ${String(firstRaw < 0 ? '-' : firstRaw).padStart(12)}`);
  }
  assertLegal(legal);                                       // 판정 수치도 5키 가드를 통과한다
  if (!quiet) {
    console.log(`  성립 시드: raw ${seedsRaw}/${SEEDS} · verified ${seedsVer}/${SEEDS} · strict(문간 칸) ${seedsStrict}/${SEEDS}`);
    console.log(`  성립 박 합계: raw ${totRaw} · verified ${totVer} (라이브 박 ${totBeats}, 라이브 사고 ${totCrash})`);
    console.log(`  한 박에 임박 사고를 가진 서로 다른 문간의 최대 수: ${globalMaxDoors} (2 이상이어야 술어의 첫 절이 선다)`);
    console.log('  라이브 사고 칸 분포:', Array.from(cellHist).map(([k, v]) => `${k}x${v}`).join(' ') || '(없음)');
    // 귀속 실패율. 전부-빨강 구간에서는 주민이 **무경로**라 residentPath 가 [] 를 돌려주고,
    // 그 사고는 어느 문간에도 안 잡힌다. 방향은 문간 압력의 **과소평가**이므로 double-bind 를
    // 놓치는 쪽이지 없는 것을 만드는 쪽이 아니다 — 그래도 통제 B 를 읽을 때 반드시 같이 볼 것.
    console.log(`  예지 사고 표본 ${fcCrash} 건 중 문간 미귀속 ${fcUnattr} 건 (${fcCrash ? (fcUnattr / fcCrash * 100).toFixed(1) : '0.0'}%)`);
    console.log(`  5키: noise ${legal.noise} · jump ${legal.jumps} · badToggle ${legal.badToggle}`);
  }
  return { seedsRaw, seedsVer, seedsStrict, totRaw, totVer, globalMaxDoors, totBeats, fcCrash, fcUnattr };
}

function doublebind() {
  console.log(`doublebind — 스펙 §6-2 술어를 **매 박** 평가한다. 통과 기준: >= 3/${SEEDS} 시드.`);
  console.log(`창 W = ${DB_WINDOW}박${DB_WINDOW_EXPLICIT ? ' (명시됨)' : ' (기본값)'}. 스펙은 W 를 정하지 않는다 — 바꾸려면 DB_WINDOW=20 또는 인자로.`);
  console.log('');
  const primary = census(greedy, '[기준] greedy 런 위 (플랜이 못 박은 판정 대상)', DB_WINDOW);
  console.log('');
  // 통제 A. greedy 가 사고를 잘 막아서 술어가 안 서는 것인지, 기하가 애초에 두 문간을 동시에
  // 급하게 만들지 못하는 것인지를 가른다 — 사고가 가장 많이 나는 런(전부-무시) 위에서 다시 센다.
  const control = census(allignore, '[통제 A] 전부-무시 런 위 (자연 트래픽에서 사고가 가장 많이 나는 런)', DB_WINDOW);
  console.log('');
  // 통제 B. 문간 압력을 **인위적으로** 만드는 런. 여기서 문간 사고가 나온다면 기하에는 능력이
  // 있고 모자란 것은 자연 트래픽(편성표 x 출구 배치)이라는 뜻이다 — 기하 레버를 어디로 돌릴지는
  // 컨트롤러의 몫이고 이 하네스는 그 판단 재료만 찍는다.
  // 주의: 이 런은 전부-빨강 구간이 길어 주민이 **무경로**가 되고, 그런 주민의 사고는 어느 문간에도
  // 귀속되지 않는다(census 의 "문간 미귀속" 줄). 방향은 문간 압력의 **과소평가**다.
  const control2 = census(allclose, '[통제 B] 전부-닫기 런 위 (문간 압력을 인위적으로 만든 런)', DB_WINDOW);
  console.log('');
  // ── 창 민감도. W 는 하네스의 자기 선택이므로, 그 선택이 판정을 가두지 않았음을 매 라운드
  //    스스로 증명한다(5키 tally 를 매번 찍는 것과 같은 규율). 기준 런에서만 돈다.
  if (!DB_WINDOW_EXPLICIT) {
    console.log(`창 민감도 (기준 = greedy 런, 시드 1..${SEEDS}) — W 가 판정을 가두는가:`);
    console.log('    W   raw   verified   strict   maxDoors   성립박(raw)');
    for (const w of DB_WINDOW_SWEEP) {
      const g = census(greedy, '', w, true);
      console.log(`  ${String(w).padStart(3)}  ${String(g.seedsRaw + '/' + SEEDS).padStart(5)}  ${String(g.seedsVer + '/' + SEEDS).padStart(9)}  ${String(g.seedsStrict + '/' + SEEDS).padStart(7)}  ${String(g.globalMaxDoors).padStart(8)}  ${String(g.totRaw).padStart(12)}`);
    }
    console.log('  maxDoors 가 W 와 함께 오르는데 raw 가 0 에 머무르면, 술어를 막는 것은 창이 아니라');
    console.log('  **거리 부등식**이다(두 문간이 급해도 같은 박이 아니거나, 순차 처리가 제때 닿는다).');
    console.log('');
  }
  printVerdict({ db: primary });
}

/* 판정표 인쇄기 — **두 모드가 같은 표를 찍는다**(리뷰 Minor 7). 한 모드만 돌린 사람이
   판정의 절반만 읽는 일이 없도록, 자기가 못 재는 행은 "이 모드로는 판정 불가"로 명시한다. */
function printVerdict(ctx) {
  const b = ctx.bots || null, db = ctx.db || null;
  const need = 3;
  const line = (no, cond, verdict) => console.log(`  행${no} ${cond.padEnd(42)} ${verdict}`);
  console.log(`판정표 (스펙 §6 / 플랜 Task 4 Step 2) — 시드 1..${SEEDS}:`);
  if (b) {
    line(1, '전부-닫기 봇이 greedy >=', `${b.ac} ${b.ac >= b.gr ? '>=' : '<'} ${b.gr} -> ${b.ac >= b.gr ? '**켜진다** (Task 5 진행)' : '꺼진다'}`);
    line(2, '전부-무시 봇이 greedy >=', `${b.ai} ${b.ai >= b.gr ? '>=' : '<'} ${b.gr} -> ${b.ai >= b.gr ? '**켜진다** (편성표 밀도 상향)' : '꺼진다'}`);
  } else {
    line(1, '전부-닫기 봇이 greedy >=', '이 모드로는 판정 불가 — `bots` 모드 필요');
    line(2, '전부-무시 봇이 greedy >=', '이 모드로는 판정 불가 — `bots` 모드 필요');
  }
  if (db) {
    const on = db.seedsRaw < need;
    line(3, `double-bind < ${need}/${SEEDS}`, `${db.seedsRaw}/${SEEDS} -> ${on ? '**켜진다** (신호기 기하 재조정 — 6박 핀은 상수, 벨트 gap 좌표를 옮긴다)' : '꺼진다'}`);
  } else {
    line(3, `double-bind < ${need}/${SEEDS}`, '이 모드로는 판정 불가 — `doublebind` 모드 필요');
  }
  // 행4 는 두 모드가 다 있어야 하지만, 한쪽 연언지만으로 **꺼짐**은 확정할 수 있다.
  const bothLose = b ? (b.ac < b.gr && b.ai < b.gr) : null;
  const dbPass = db ? (db.seedsRaw >= need) : null;
  let v4;
  if (dbPass === false) v4 = `꺼진다 (double-bind ${db.seedsRaw}/${SEEDS} < ${need} — 다른 연언지와 무관하게 확정)`;
  else if (bothLose === false) v4 = '꺼진다 (퇴화 봇 하나가 greedy 이상 — 다른 연언지와 무관하게 확정)';
  else if (bothLose === null || dbPass === null) v4 = '이 모드로는 판정 불가 — 두 모드 모두 필요';
  else v4 = '**켜진다** (Task 5 건너뜀, v1.1 보류)';
  line(4, `둘 다 greedy 미만 ∧ db >= ${need}/${SEEDS}`, v4);
}

// dbAt(st, G, W): 이 박에 술어가 서는가. raw/verified/strict 와, 임박 사고를 가진 문간 수,
// 그리고 예지 사고의 귀속 실패 표본 수(fcCrash / fcUnattr).
function dbAt(st, G, W) {
  W = W || DB_WINDOW;
  const cur = curKey(st);
  const d = G.sigDist.map(a => a[cur]);
  const base = simForward(st, W, null, true);
  if (!base.length) return { raw: false, verified: false, strict: false, doors: 0, fcCrash: 0, fcUnattr: 0 };
  // 문간별 최초 마감 k_i (관할 = 얽힌 주민의 최단로가 그 문간을 지난다)
  const k = [Infinity, Infinity, Infinity], kStrict = [Infinity, Infinity, Infinity];
  let fcUnattr = 0;
  for (const c of base) {
    if (!c.doors || !c.doors.length) fcUnattr++;    // 무경로 주민의 사고 — 어느 문간에도 안 잡힌다
    for (const di of (c.doors || [])) if (c.off < k[di]) k[di] = c.off;
    const dj = st.park.plaza.doorKeys.indexOf(c.key);
    if (dj >= 0 && c.off < kStrict[dj]) kStrict[dj] = c.off;
  }
  const fc = { fcCrash: base.length, fcUnattr };
  const doors = k.filter(isFinite).length;
  const pairOK = (kk) => {
    for (let a = 0; a < 3; a++) for (let b = 0; b < 3; b++) {
      if (a === b || !isFinite(kk[a]) || !isFinite(kk[b])) continue;
      if (!(d[a] + 1 <= kk[a] && d[b] + 1 <= kk[b])) continue;         // 각각은 구할 수 있음
      const ab = d[a] + 1 + G.sigDist[a][st.park.plaza.sigKeys[b]] + 1;
      const ba = d[b] + 1 + G.sigDist[b][st.park.plaza.sigKeys[a]] + 1;
      if (ab > kk[b] && ba > kk[a]) return { a, b };                    // 둘 다는 불가
    }
    return null;
  };
  const hit = pairOK(k);
  const strict = !!pairOK(kStrict);
  if (!hit) return { raw: false, verified: false, strict, doors, ...fc };
  // verified: 첫 토글을 실제로 굴려 본다 — s_a 로 걸어가 d_a+1 박째 뒤집고, 그래도 s_b 의
  // 사고가 남아 있고 여전히 늦는가. 두 순서 모두 그래야 진짜 double-bind 다.
  const still = (first, second) => {
    const after = simForward(st, W, { at: d[first] + 1, sig: first }, true);
    let k2 = Infinity;
    for (const c of after) for (const di of (c.doors || [])) if (di === second && c.off < k2) k2 = c.off;
    if (!isFinite(k2)) return false;                                    // (i) 첫 토글이 둘째까지 지웠다
    const arrive = d[first] + 1 + G.sigDist[first][st.park.plaza.sigKeys[second]] + 1;
    return arrive > k2;                                                 // 여전히 늦는가
  };
  const verified = still(hit.a, hit.b) && still(hit.b, hit.a);
  return { raw: true, verified, strict, doors, ...fc };
}

/* ================= 모드 3: admission (Task 6) =======================================
   시드 1..40 의 admits 스윕 + whys 델타, **그리고 토글 인구조사**.

   토글 조사가 이 모드의 절반인 이유는 스텁 시절부터 적혀 있던 그대로다: 이 판의 무인 커서는
   reason 만 보면 그럴듯할 수 있고(reads 이전 실측: 10/10 배달·44박 complete·토글 0회),
   그런 판을 admits 가 "살아 있다"고 인증하면 아무도 타지 않은 보드를 착석시키게 된다.
   그래서 이 모드는 admits 옆에 **탑재 오라클이 신호를 몇 번 만졌는가**를 나란히 찍는다.
   조사 범위는 시드 1..12 x 인격 6 = 72 런 — Task 6 이 before/after 를 잰 바로 그 범위다.  */
function admission() {
  if (!E._parkPlazaAdmissible) {
    console.log('admission — 아직 배선되지 않았다 (Task 6).');
    console.log('  _parkPlazaAdmissible 가 engine.js 에 없다. 착석 태스크가 admits 를 세우면');
    console.log(`  이 모드가 시드 1..${ADMIT_SEEDS} 를 스윕하고 whys 히스토그램을 델타로 찍는다.`);
    console.log('  그때까지 이 모드는 아무 수도 만들지 않는다 — 없는 바를 0/40 으로 적는 것은');
    console.log('  측정이 아니라 오보다(FIELD-REGISTRY-SURFACE 는 살아 있는 admits 를 요구한다).');
    return;
  }
  const whysFn = E.parkPlazaWhys || null;
  const before = whysFn ? whysFn() : null;
  let ok = 0; const okSeeds = [];
  for (let s = 1; s <= ADMIT_SEEDS; s++) if (E._parkPlazaAdmissible(E._parkPlazaCell(s))) { ok++; okSeeds.push(s); }
  console.log(`admission ${ok}/${ADMIT_SEEDS} cells (시드 1..${ADMIT_SEEDS})`);
  if (whysFn) {
    const after = whysFn(), delta = {};
    for (const kk of Object.keys(after)) delta[kk] = after[kk] - before[kk];
    console.log('  reject 히스토그램 (이 스윕 동안의 델타):', JSON.stringify(delta));
  }
  console.log('  admitting seeds:', okSeeds.length ? okSeeds.join(',') : '(none)');
  console.log('');
  oracleCensus();
}

/* oracleCensus(): 탑재 **오라클**(봇이 아니다 — reads 를 통과하는 진짜 페르소나 재생)이
   신호를 몇 번 만지는가. 이 하네스의 봇들과 달리 여기서는 parkOracleMove 가 수를 고른다.
   0 이면 admits 가 무슨 말을 하든 그 보드는 아무도 조종하지 않은 보드다. */
function oracleCensus() {
  const SEED_HI = 12;
  let runs = 0, toggles = 0, beats = 0, delivered = 0;
  const reasons = new Map();
  const perSeed = [];
  for (let seed = 1; seed <= SEED_HI; seed++) {
    let sTog = 0;
    for (const persona of E.PARK_PERSONAS) {
      const st = build(seed);
      const P = E.parkStart(st);
      while (!P.over) {
        const was = st.park.dyn.plaza.signals.slice();
        E.parkStep(P, E.parkOracleMove(P, persona));
        beats++;
        if (st.park.dyn.plaza.signals.some((v, i) => v !== was[i])) { toggles++; sTog++; }
      }
      runs++;
      delivered += st.park.dyn.plaza.delivered;
      reasons.set(P.reason, (reasons.get(P.reason) || 0) + 1);
    }
    perSeed.push(sTog);
  }
  console.log(`오라클 토글 인구조사 — 시드 1..${SEED_HI} x 인격 ${E.PARK_PERSONAS.length} = ${runs} 런`);
  console.log(`  신호 토글 합계: **${toggles}회** (라이브 박 ${beats})`);
  console.log(`  시드별 토글: [${perSeed.join(',')}]`);
  console.log(`  배달 ${delivered}/${runs * E.PARK_PLAZA_COUNT} · reason ` +
    Array.from(reasons).map(([k, v]) => `${k} ${v}`).join(' · '));
  if (toggles === 0) {
    console.log('  !! 토글 0회 — 커서가 관제사가 아니다. 위의 admits 수치는 무인 조종 판의 인증이다.');
  }
}

const MODES = { bots, doublebind, admission };

// Task 6 (그리고 재현하려는 리뷰어)이 봇·예지기를 그대로 쓸 수 있도록 내놓는다. CLI 로 부를
// 때만 모드를 실행한다 — require 해도 스윕이 돌지 않는다.
module.exports = { E, geom, build, simClone, simBeat, simForward, residentPath, runBot, sweep,
  guardedStep, assertLegal, newTally, census, dbAt, printVerdict, oracleCensus,
  allclose, allignore, greedy, greedyNaive, shutOnce, shutCycle,
  MODES, H, DB_WINDOW, DB_WINDOW_SWEEP, SEEDS };

if (require.main === module) {
  const mode = process.argv[2];
  if (!mode || !MODES[mode]) {
    console.log('modes:', Object.keys(MODES).join(' · '));
    process.exit(mode ? 1 : 0);
  }
  MODES[mode]();
}
