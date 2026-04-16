#!/usr/bin/env bash
set -euo pipefail

SQL="/opt/workflow/seed_negotiated_terms_2022_02_28.sql"

echo "=== sanity: file exists ==="
ls -lh "$SQL"

echo "=== running seed SQL ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb < "$SQL"

echo "=== count seeded rows ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb -c "SELECT count(*) FROM er_pricing_routenegotiatedvalue;"

echo "=== sample rows (active negotiation set) ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb -c "
SELECT s.name AS supplier, r.route_name, v.key, v.value
FROM er_pricing_routenegotiatedvalue v
JOIN er_pricing_negotiationset ns ON ns.id=v.negotiation_set_id
JOIN er_pricing_route r ON r.id=v.route_id
JOIN er_pricing_supplier s ON s.id=r.supplier_id
WHERE ns.is_active = TRUE
ORDER BY s.name, r.route_name, v.key
LIMIT 80;
"
