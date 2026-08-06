#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "usage: $0 [redis] [elastic] -- command..." >&2
  exit 2
}

wait_for_redis() {
  echo "Waiting for Redis on localhost:6379..."
  for attempt in $(seq 1 180); do
    if redis-cli -h localhost -p 6379 ping 2>/dev/null | grep -q PONG; then
      echo "Redis is ready."
      return 0
    fi
    sleep 2
  done
  echo "Timed out waiting for Redis." >&2
  return 1
}

wait_for_elastic() {
  echo "Waiting for Elasticsearch on localhost:9200..."
  for attempt in $(seq 1 240); do
    if curl -fsS http://localhost:9200 >/dev/null 2>&1; then
      echo "Elasticsearch is ready."
      return 0
    fi
    sleep 2
  done
  echo "Timed out waiting for Elasticsearch." >&2
  return 1
}

services=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --)
      shift
      break
      ;;
    redis|elastic)
      services+=("$1")
      shift
      ;;
    *)
      usage
      ;;
  esac
done

[[ $# -gt 0 ]] || usage

for service in "${services[@]}"; do
  case "$service" in
    redis) wait_for_redis ;;
    elastic) wait_for_elastic ;;
  esac
done

exec "$@"
