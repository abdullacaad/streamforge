#!/usr/bin/env bash
# Post a sample order and wait for its order.completed event.
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck source=/dev/null
if [ -f .env ]; then set -a; . ./.env; set +a; fi

API_URL="${API_URL:-http://localhost:${API_PORT:-8000}}"
WAIT="${SMOKE_TIMEOUT:-60}"
fail() {
  echo "SMOKE FAILED: $1" >&2
  echo "Check: docker compose ps -a; docker compose logs api worker topic-init" >&2
  exit 1
}

deadline=$((SECONDS + WAIT))
until curl -fsS --max-time 3 "$API_URL/health" >/dev/null 2>&1; do
  [ "$SECONDS" -lt "$deadline" ] || fail "API not healthy at $API_URL after ${WAIT}s"
  sleep 2
done

response=$(curl -fsS --max-time 15 -X POST "$API_URL/orders" \
  -H 'content-type: application/json' \
  -d '{"customer_id":"smoke","items":[{"sku":"A","quantity":2,"unit_price":"9.99"}]}') ||
  fail "POST /orders was not accepted"
order_id=$(printf '%s' "$response" | sed -n 's/.*"order_id":"\([^"]*\)".*/\1/p')
[ -n "$order_id" ] || fail "no order_id in response: $response"
echo "Posted order $order_id"

limit=()
if command -v timeout >/dev/null; then limit=(timeout 10); fi

deadline=$((SECONDS + WAIT))
while true; do
  # ':end' reads what is in the topic now, then exits. Records are keyed by order_id.
  keys=$(${limit[@]+"${limit[@]}"} docker compose exec -T redpanda \
    rpk topic consume order.completed -X brokers=redpanda:9092 -o :end -f '%k\n' 2>/dev/null) || true
  if grep -Fxq "$order_id" <<<"$keys"; then
    echo "SMOKE PASSED: order.completed found for $order_id"
    exit 0
  fi
  [ "$SECONDS" -lt "$deadline" ] || fail "no order.completed for $order_id after ${WAIT}s"
  sleep 2
done
