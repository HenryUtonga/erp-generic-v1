#!/usr/bin/env bash
set -euo pipefail

RUN_ID=2
OUT="/opt/workflow/run2_missing_route_share_pct.csv"

echo "=== Exporting Run ${RUN_ID} routes with route_share_pct = 0 to: ${OUT} ==="

sudo docker compose exec -T db psql -U workflowuser -d workflowdb -v RUN_ID="${RUN_ID}" -q <<'SQL' > "${OUT}"
COPY (
  SELECT
    rpi.id        AS input_id,
    rpi.route_id  AS route_id,
    fp.code       AS fuel,
    s.name        AS supplier,
    r.route_name,
    COALESCE(NULLIF(r.transport_mode,''),'(blank)') AS transport_mode,
    r.excel_column,
    r.active,
    rpi.route_share_pct
  FROM er_pricing_routepricinginput rpi
  JOIN er_pricing_route r ON r.id=rpi.route_id
  JOIN er_pricing_supplier s ON s.id=r.supplier_id
  JOIN er_pricing_fuelproduct fp ON fp.id=rpi.fuel_id
  WHERE rpi.run_id = :RUN_ID
    AND rpi.route_share_pct = 0
  ORDER BY fp.code, s.name, r.route_name, transport_mode, r.id
) TO STDOUT WITH CSV HEADER;
SQL

# sanity
ls -lh "${OUT}"
echo "=== First 10 lines ==="
head -n 10 "${OUT}"
echo "=== DONE ==="
