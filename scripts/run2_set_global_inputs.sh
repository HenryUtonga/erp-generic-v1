#!/usr/bin/env bash
set -euo pipefail

RUN_ID=2
USD_MWK_RATE="1036.2494"
FINANCE_FACTOR="1.00"

echo "=== Setting Run ${RUN_ID} global inputs: usd_mwk_rate=${USD_MWK_RATE}, finance_factor=${FINANCE_FACTOR} ==="

sudo docker compose exec -T db psql -U workflowuser -d workflowdb -v RUN_ID="${RUN_ID}" -v USD="${USD_MWK_RATE}" -v FF="${FINANCE_FACTOR}" <<'SQL'
BEGIN;

UPDATE er_pricing_routepricinginput
SET
  usd_mwk_rate = :USD,
  finance_factor = :FF
WHERE run_id = :RUN_ID;

COMMIT;
SQL

echo "=== DONE ==="
