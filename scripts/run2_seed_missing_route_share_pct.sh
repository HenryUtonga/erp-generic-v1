#!/usr/bin/env bash
set -euo pipefail

CSV="/opt/workflow/run2_missing_route_share_pct.csv"
SQL="/opt/workflow/run2_seed_missing_route_share_pct.sql"
RUN_ID=2
PLACEHOLDER="1.00"

echo "=== Sanity check CSV ==="
test -f "$CSV"
wc -l "$CSV"

echo "=== Building SQL file: $SQL ==="

# Extract route_ids (skip header), build VALUES list: (route_id, value)
VALUES=$(awk -F',' 'NR>1 {print "(" $2 "," v ")"}' v="$PLACEHOLDER" "$CSV" | paste -sd, -)

# Create SQL
cat > "$SQL" <<SQL
BEGIN;

WITH ns AS (
  SELECT id
  FROM er_pricing_negotiationset
  WHERE is_active=true
  ORDER BY valid_from DESC NULLS LAST, id DESC
  LIMIT 1
),
vals(route_id, v) AS (
  VALUES
    $VALUES
)
INSERT INTO er_pricing_routenegotiatedvalue
  (negotiation_set_id, route_id, key, value, notes, created_at, updated_at)
SELECT
  ns.id,
  vals.route_id,
  'route_share_pct',
  vals.v::numeric,
  'AUTO placeholder (run2) - replace with negotiated route share',
  now(),
  now()
FROM ns
JOIN vals ON true
ON CONFLICT (negotiation_set_id, route_id, key)
DO UPDATE SET
  value = EXCLUDED.value,
  notes = EXCLUDED.notes,
  updated_at = now();

-- Apply to Run 2 inputs
WITH ns2 AS (
  SELECT id
  FROM er_pricing_negotiationset
  WHERE is_active=true
  ORDER BY valid_from DESC NULLS LAST, id DESC
  LIMIT 1
)
UPDATE er_pricing_routepricinginput rpi
SET route_share_pct = v.value
FROM er_pricing_routenegotiatedvalue v
JOIN ns2 ON ns2.id=v.negotiation_set_id
WHERE rpi.run_id = $RUN_ID
  AND rpi.route_id = v.route_id
  AND v.key = 'route_share_pct';

COMMIT;
SQL

echo "=== Running SQL inside db container ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb < "$SQL"

echo "=== Verify: remaining route_share_pct=0 in Run $RUN_ID ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb -c "
SELECT COUNT(*) AS still_zero_route_share
FROM er_pricing_routepricinginput
WHERE run_id=$RUN_ID AND route_share_pct=0;
"

echo "=== DONE ==="
