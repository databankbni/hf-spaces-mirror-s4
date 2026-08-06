#!/usr/bin/env bash
# tools/g.sh <substring> — TEST_GREP 은 정규식이 아니라 부분문자열이다. 파이프(|)를 쓰면
# 0개 매칭이고 러너는 그것을 "ALL PASS 0" 으로 보고한다. 매칭이 0이면 여기서 실패로 만든다.
# node 프로세스 자체가 죽는 경우(구문 오류·require 실패·시그널)도 텍스트 패턴에 안 걸릴 수
# 있으므로 종료 코드로 별도로 잡는다 — 크래시가 exit 0 으로 새면 이 도구의 존재 이유가 없다.
set -u
[ $# -eq 1 ] || { echo "usage: tools/g.sh <substring>" >&2; exit 2; }
[ -n "$1" ] || { echo "usage: tools/g.sh <substring>  (빈 문자열은 TEST_GREP 무필터라 등록 테스트 전부를 돈다 — 거부)" >&2; exit 2; }
out=$(TEST_GREP="$1" node engine.test.js 2>&1)
rc=$?
echo "$out"
if echo "$out" | grep -qE 'ALL PASS 0 '; then
  echo "!! 매칭 0개 — 부분문자열 '$1' 이 아무 테스트도 안 골랐다. 통과가 아니다." >&2
  exit 1
fi
echo "$out" | grep -qE '^(FAIL|not ok)' && exit 1
if [ "$rc" -ne 0 ]; then
  echo "!! node 가 비정상 종료했다 (exit=$rc) — FAIL/ALL PASS 0 어느 텍스트 패턴에도 안 걸린 크래시다. 구문 오류·require 실패·시그널을 의심할 것." >&2
  exit 1
fi
exit 0
