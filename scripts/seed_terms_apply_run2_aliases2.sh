#!/usr/bin/env bash
set -euo pipefail

RUN_ID=2
SQL_FILE="/opt/workflow/seed_terms_aliases2_2022_02_28.sql"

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
vals AS (
  SELECT *
  FROM (VALUES

    -- ======================================================
    -- Oilcom "Dar-" is a truncated route label in your DB.
    -- In Run2 list it shows transport_mode = Mzuzu.
    -- So we seed it with DAR-Mzuzu terms from your sheet.
    -- ======================================================

    -- Oilcom-DAR: DAR-Mzuzu (ex margin 237.86, clearing 18.7543, road loss 0.5, share 3.00)
    ('Oilcom-DAR',  'Dar-',   'ex_tank_margin_usd_mt', '237.86'),
    ('Oilcom-DAR',  'Dar-',   'clearing_handling_tpl', '18.7543'),
    ('Oilcom-DAR',  'Dar-',   'road_loss_pct',         '0.5'),
    ('Oilcom-DAR',  'Dar-',   'route_share_pct',       '3.00'),

    -- Oilcom-MCCL: DAR-Mzuzu (240.84, 18.7543, 0.5, share 2.06)
    ('Oilcom-MCCL', 'Dar-',   'ex_tank_margin_usd_mt', '240.84'),
    ('Oilcom-MCCL', 'Dar-',   'clearing_handling_tpl', '18.7543'),
    ('Oilcom-MCCL', 'Dar-',   'road_loss_pct',         '0.5'),
    ('Oilcom-MCCL', 'Dar-',   'route_share_pct',       '2.06'),

    -- Oilcom-MCCL MBEYA: DAR-Mzuzu (308.56, 18.7543, 0.5) (no share shown clearly)
    ('Oilcom-MCCL MBEYA', 'Dar-', 'ex_tank_margin_usd_mt', '308.56'),
    ('Oilcom-MCCL MBEYA', 'Dar-', 'clearing_handling_tpl', '18.7543'),
    ('Oilcom-MCCL MBEYA', 'Dar-', 'road_loss_pct',         '0.5'),

    -- ======================================================
    -- Oilcom DAR-LL is another label variant for LLW leg.
    -- Seed it with Dar-Lilongwe terms from your sheet.
    -- ======================================================

    -- Oilcom-DAR: Dar-Lilongwe (237.86, 18.7543, 0.5, share 7.05)
    ('Oilcom-DAR',  'DAR-LL', 'ex_tank_margin_usd_mt', '237.86'),
    ('Oilcom-DAR',  'DAR-LL', 'clearing_handling_tpl', '18.7543'),
    ('Oilcom-DAR',  'DAR-LL', 'road_loss_pct',         '0.5'),
    ('Oilcom-DAR',  'DAR-LL', 'route_share_pct',       '7.05'),

    -- Oilcom-MCCL: Dar-Lilongwe (240.84, 18.7543, 0.5, share 7.79)
    ('Oilcom-MCCL', 'DAR-LL', 'ex_tank_margin_usd_mt', '240.84'),
    ('Oilcom-MCCL', 'DAR-LL', 'clearing_handling_tpl', '18.7543'),
    ('Oilcom-MCCL', 'DAR-LL', 'road_loss_pct',         '0.5'),
    ('Oilcom-MCCL', 'DAR-LL', 'route_share_pct',       '7.79'),

    -- Oilcom-MCCL MBEYA: Dar-Lilongwe (308.56, 18.7543, 0.5) (no share shown clearly)
    ('Oilcom-MCCL MBEYA', 'DAR-LL', 'ex_tank_margin_usd_mt', '308.56'),
    ('Oilcom-MCCL MBEYA', 'DAR-LL', 'clearing_handling_tpl', '18.7543'),
    ('Oilcom-MCCL MBEYA', 'DAR-LL', 'road_loss_pct',         '0.5'),

    -- ======================================================
    -- Supplier name variants / typos
    -- ======================================================

    -- Augusta-NOCMA NAC-BT should use Augusta NAC-BT terms (229.05 etc.)
    ('Augusta-NOCMA', 'NAC-BT', 'ex_tank_margin_usd_mt', '229.05'),
    ('Augusta-NOCMA', 'NAC-BT', 'clearing_handling_tpl', '18.7543'),
    ('Augusta-NOCMA', 'NAC-BT', 'duty_tpl',              '4466.68'),
    ('Augusta-NOCMA', 'NAC-BT', 'excise_duty_tpl',       '4913.34'),

    -- LAkeOil (typo) BEI-BT should use LakeOil BEI-BT terms (354.88 etc.)
    ('LAkeOil', 'BEI-BT', 'ex_tank_margin_usd_mt', '354.88'),
    ('LAkeOil', 'BEI-BT', 'clearing_handling_tpl', '18.7543'),
    ('LAkeOil', 'BEI-BT', 'road_loss_pct',         '0.5'),
    ('LAkeOil', 'BEI-BT', 'duty_tpl',              '4466.68'),
    ('LAkeOil', 'BEI-BT', 'excise_duty_tpl',       '4913.34')

  ) AS t(supplier_name, route_name, key, value)
),
resolved AS (
  SELECT
    ns.id AS negotiation_set_id,
    r.id  AS route_id,
    v.key,
    v.value::numeric AS value
  FROM ns
  JOIN vals v ON true
  JOIN er_pricing_route r ON r.route_name = v.route_name
  JOIN er_pricing_supplier s ON s.id=r.supplier_id AND s.name=v.supplier_name
)
INSERT INTO er_pricing_routenegotiatedvalue
  (negotiation_set_id, route_id, key, value, notes, created_at, updated_at)
SELECT
  negotiation_set_id,
  route_id,
  key,
  value,
  'seed aliases2 2022-02-28',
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

echo "=== Running alias2 seed SQL inside db container ==="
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
