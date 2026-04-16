#!/usr/bin/env bash
set -euo pipefail

RUN_ID=2
SQL_FILE="/opt/workflow/seed_terms_aliases_2022_02_28.sql"

echo "=== Writing SQL to: ${SQL_FILE} ==="

cat > "${SQL_FILE}" <<'SQL'
BEGIN;

WITH ns AS (
  SELECT id
  FROM er_pricing_negotiationset
  WHERE is_active=true
  ORDER BY valid_from DESC NULLS LAST, id DESC
  LIMIT 1
),

alias_vals AS (
  SELECT *
  FROM (VALUES

    -- ===== Camel =====
    ('Camel', 'DAR - LLW', 'ex_tank_margin_usd_mt', '371.00'),
    ('Camel', 'DAR - LLW', 'route_share_pct',       '20.90'),
    ('Camel', 'DAR - MZ',  'ex_tank_margin_usd_mt', '338.00'),
    ('Camel', 'DAR - MZ',  'route_share_pct',       '10.00'),
    ('Camel', 'DAR - BT',  'ex_tank_margin_usd_mt', '411.00'),
    ('Camel', 'DAR - BT',  'route_share_pct',       '17.50'),
    ('Camel', 'DAR - BT',  'clearing_handling_tpl', '18.7543'),
    ('Camel', 'DAR - BT',  'road_loss_pct',         '0.5'),
    ('Camel', 'DAR - BT',  'duty_tpl',              '4466.68'),
    ('Camel', 'DAR - BT',  'excise_duty_tpl',       '4913.34'),

    -- ===== Augusta =====
    ('Augusta', 'NAC -BT', 'ex_tank_margin_usd_mt', '229.05'),
    ('Augusta', 'NAC -BT', 'clearing_handling_tpl', '18.7543'),
    ('Augusta', 'NAC -BT', 'duty_tpl',              '4466.68'),
    ('Augusta', 'NAC -BT', 'excise_duty_tpl',       '4913.34'),

    -- ===== Totsa =====
    ('Totsa', 'BEI-BT',  'ex_tank_margin_usd_mt', '145.00'),
    ('Totsa', 'BEI-BT',  'clearing_handling_tpl', '18.7543'),
    ('Totsa', 'BEI-BT',  'duty_tpl',              '4466.68'),
    ('Totsa', 'BEI-BT',  'excise_duty_tpl',       '4913.34'),
    ('Totsa', 'BEI-BT',  'route_share_pct',       '9.00'),

    -- ===== Alfa =====
    ('Alfa', 'BEI-BT',   'ex_tank_margin_usd_mt', '120.00'),
    ('Alfa', 'BEI-BT',   'clearing_handling_tpl', '18.7543'),
    ('Alfa', 'BEI-BT',   'road_loss_pct',         '0.5'),
    ('Alfa', 'BEI-BT',   'duty_tpl',              '4466.68'),
    ('Alfa', 'BEI-BT',   'excise_duty_tpl',       '4913.34'),

    -- ===== LakeOil =====
    ('LakeOil',  'BEI-LL',  'ex_tank_margin_usd_mt', '297.70'),
    ('LakeOil',  'BEI-LLW', 'ex_tank_margin_usd_mt', '297.70'),
    ('LakeOil',  'BEI-BT',  'ex_tank_margin_usd_mt', '354.88'),
    ('LakeOil',  'BEI-BT',  'clearing_handling_tpl', '18.7543'),
    ('LakeOil',  'BEI-BT',  'road_loss_pct',         '0.5'),
    ('LakeOil',  'BEI-BT',  'duty_tpl',              '4466.68'),
    ('LakeOil',  'BEI-BT',  'excise_duty_tpl',       '4913.34')

  ) AS t(supplier_name, route_name, key, value)
),

resolved AS (
  SELECT
    ns.id AS negotiation_set_id,
    r.id  AS route_id,
    v.key,
    v.value::numeric AS value
  FROM ns
  JOIN alias_vals v ON true
  JOIN er_pricing_route r ON r.route_name = v.route_name
  JOIN er_pricing_supplier s ON s.id = r.supplier_id AND s.name = v.supplier_name
)

INSERT INTO er_pricing_routenegotiatedvalue
  (negotiation_set_id, route_id, key, value, notes, created_at, updated_at)
SELECT
  negotiation_set_id,
  route_id,
  key,
  value,
  'seed 2022-02-28 (aliases)',
  now(),
  now()
FROM resolved
ON CONFLICT (negotiation_set_id, route_id, key)
DO UPDATE SET
  value = EXCLUDED.value,
  notes = EXCLUDED.notes,
  updated_at = now();

COMMIT;
SQL

echo "=== Running alias seed SQL inside db container ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb < "${SQL_FILE}"

echo "=== Apply negotiated defaults into RUN ${RUN_ID} (again) ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb -c "
WITH ns AS (
  SELECT id
  FROM er_pricing_negotiationset
  WHERE is_active=true
  ORDER BY valid_from DESC NULLS LAST, id DESC
  LIMIT 1
),
nv AS (
  SELECT route_id,
         max(value) FILTER (WHERE key='ex_tank_margin_usd_mt')  AS ex_tank_margin_usd_mt,
         max(value) FILTER (WHERE key='clearing_handling_tpl')  AS clearing_handling_tpl,
         max(value) FILTER (WHERE key='road_loss_pct')          AS road_loss_pct,
         max(value) FILTER (WHERE key='duty_tpl')               AS duty_tpl,
         max(value) FILTER (WHERE key='excise_duty_tpl')        AS excise_duty_tpl,
         max(value) FILTER (WHERE key='route_share_pct')        AS route_share_pct
  FROM er_pricing_routenegotiatedvalue v
  JOIN ns ON ns.id=v.negotiation_set_id
  GROUP BY route_id
)
UPDATE er_pricing_routepricinginput rpi
SET
  ex_tank_margin_usd_mt = COALESCE(nv.ex_tank_margin_usd_mt, rpi.ex_tank_margin_usd_mt),
  clearing_handling_tpl = COALESCE(nv.clearing_handling_tpl, rpi.clearing_handling_tpl),
  road_loss_pct         = COALESCE(nv.road_loss_pct,         rpi.road_loss_pct),
  duty_tpl              = COALESCE(nv.duty_tpl,              rpi.duty_tpl),
  excise_duty_tpl       = COALESCE(nv.excise_duty_tpl,       rpi.excise_duty_tpl),
  route_share_pct       = COALESCE(nv.route_share_pct,       rpi.route_share_pct)
FROM nv
WHERE rpi.run_id = ${RUN_ID}
  AND rpi.route_id = nv.route_id;
"

echo "=== Remaining all-zero rows in Run ${RUN_ID} ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb -c "
SELECT COUNT(*) AS still_zero
FROM er_pricing_routepricinginput
WHERE run_id=${RUN_ID}
  AND ex_tank_margin_usd_mt=0
  AND clearing_handling_tpl=0
  AND duty_tpl=0
  AND excise_duty_tpl=0;
"