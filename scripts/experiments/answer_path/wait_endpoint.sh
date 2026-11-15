#!/usr/bin/env bash
# Development helper: wait until a hosted endpoint really generates (not just /v1/models), then print its model id.
#   scripts/experiments/answer_path/wait_endpoint.sh <domain> [max_wait_s]
# Exit 0 with the served model id on stdout; exit 1 on timeout. Reads VLLM_API_KEY from the environment.
set -u
domain="$1"; max_wait="${2:-36000}"; waited=0
hdr=(-H "Authorization: Bearer ${VLLM_API_KEY:-}" -H 'ngrok-skip-browser-warning: 1')
while [ "$waited" -lt "$max_wait" ]; do
  model=$(curl -s -m 20 "${hdr[@]}" "https://$domain/v1/models" | grep -o '"id":"[^"]*"' | head -1 | cut -d'"' -f4)
  if [ -n "$model" ]; then
    body="{\"model\":\"$model\",\"max_tokens\":4,\"temperature\":0,\"messages\":[{\"role\":\"user\",\"content\":\"ping\"}]}"
    code=$(curl -s -m 600 -o /dev/null -w '%{http_code}' "${hdr[@]}" -H 'Content-Type: application/json' \
           -d "$body" "https://$domain/v1/chat/completions")
    if [ "$code" = "200" ]; then echo "$model"; exit 0; fi
    echo "[$(date +%H:%M:%S)] $domain serves $model but a test generation returned HTTP $code" >&2
  fi
  sleep 30; waited=$((waited + 30))
done
exit 1
