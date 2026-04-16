#!/usr/bin/env bash
set -euo pipefail

RUN_ID=2

SQL_FILE="/opt/workflow/seed_terms_from_sheet_2022_02_28.sql"

echo "=== Writing SQL to: ${SQL_FILE} ==="

cat > "${SQL_FILE}" <<'SQL'
BEGIN;

-- =========================================================
-- 0) Find ACTIVE negotiation set (must exist)
-- =========================================================
WITH ns AS (
  SELECT id
  FROM er_pricing_negotiationset
  WHERE is_active = true
  ORDER BY valid_from DESC NULLS LAST, id DESC
  LIMIT 1
),

-- =========================================================
-- 1) Values from your sheet (ONLY clearly identifiable)
--    keys we seed now:
--      ex_tank_margin_usd_mt
--      clearing_handling_tpl
--      road_loss_pct
--      duty_tpl
--      excise_duty_tpl
--      route_share_pct
-- =========================================================
vals AS (
  SELECT *
  FROM (VALUES

    -- -----------------------
    -- Ex-Tank Margin (US$/MT)
    -- -----------------------
    ('Camel',             'DAR-Lilongwe',   'ex_tank_margin_usd_mt', '371.00'),
    ('Camel',             'DAR-Mzuzu',      'ex_tank_margin_usd_mt', '338.00'),
    ('Camel',             'Dar-BT',         'ex_tank_margin_usd_mt', '411.00'),

    ('Oilcom-DAR',        'DAR-Mzuzu',      'ex_tank_margin_usd_mt', '237.86'),
    ('Oilcom-MCCL',       'DAR-Mzuzu',      'ex_tank_margin_usd_mt', '240.84'),
    ('Oilcom-MCCL MBEYA', 'DAR-Mzuzu',      'ex_tank_margin_usd_mt', '308.56'),

    ('Oilcom-DAR',        'Dar-Lilongwe',   'ex_tank_margin_usd_mt', '237.86'),
    ('Oilcom-MCCL',       'Dar-Lilongwe',   'ex_tank_margin_usd_mt', '240.84'),
    ('Oilcom-MCCL MBEYA', 'Dar-Lilongwe',   'ex_tank_margin_usd_mt', '308.56'),

    ('LakeOil',           'DAR - LLW',      'ex_tank_margin_usd_mt', '373.99'),
    ('Lakeoil',           'DAR',            'ex_tank_margin_usd_mt', '339.99'),

    ('Augusta',           'NAC-BT',         'ex_tank_margin_usd_mt', '229.05'),

    ('Totsa',             'Beira - Bt',     'ex_tank_margin_usd_mt', '145.00'),
    ('LakeOil',           'BEI-BT',         'ex_tank_margin_usd_mt', '354.88'),
    ('Alfa',              'BEI-Bt',         'ex_tank_margin_usd_mt', '120.00'),
    ('Totsa',             'BEI-LLW',        'ex_tank_margin_usd_mt', '145.00'),
    ('LakeOil',           'BEI-LLW',        'ex_tank_margin_usd_mt', '297.70'),

    -- -----------------------
    -- Clearing & Handling (TPL) (18.7543)
    -- -----------------------
    ('Oilcom-DAR',        'DAR-Mzuzu',      'clearing_handling_tpl', '18.7543'),
    ('Oilcom-MCCL',       'DAR-Mzuzu',      'clearing_handling_tpl', '18.7543'),
    ('Oilcom-MCCL MBEYA', 'DAR-Mzuzu',      'clearing_handling_tpl', '18.7543'),
    ('Oilcom-DAR',        'Dar-Lilongwe',   'clearing_handling_tpl', '18.7543'),
    ('Oilcom-MCCL',       'Dar-Lilongwe',   'clearing_handling_tpl', '18.7543'),
    ('Oilcom-MCCL MBEYA', 'Dar-Lilongwe',   'clearing_handling_tpl', '18.7543'),
    ('Camel',             'Dar-BT',         'clearing_handling_tpl', '18.7543'),
    ('Augusta',           'NAC-BT',         'clearing_handling_tpl', '18.7543'),
    ('Totsa',             'Beira - Bt',     'clearing_handling_tpl', '18.7543'),
    ('LakeOil',           'BEI-BT',         'clearing_handling_tpl', '18.7543'),
    ('Alfa',              'BEI-Bt',         'clearing_handling_tpl', '18.7543'),
    ('Totsa',             'BEI-LLW',        'clearing_handling_tpl', '18.7543'),
    ('LakeOil',           'BEI-LLW',        'clearing_handling_tpl', '18.7543'),

    -- -----------------------
    -- Road loss (%) 0.5 (where shown)
    -- -----------------------
    ('Oilcom-DAR',        'DAR-Mzuzu',      'road_loss_pct', '0.5'),
    ('Oilcom-MCCL',       'DAR-Mzuzu',      'road_loss_pct', '0.5'),
    ('Oilcom-MCCL MBEYA', 'DAR-Mzuzu',      'road_loss_pct', '0.5'),
    ('Oilcom-DAR',        'Dar-Lilongwe',   'road_loss_pct', '0.5'),
    ('Oilcom-MCCL',       'Dar-Lilongwe',   'road_loss_pct', '0.5'),
    ('Oilcom-MCCL MBEYA', 'Dar-Lilongwe',   'road_loss_pct', '0.5'),
    ('Camel',             'Dar-BT',         'road_loss_pct', '0.5'),
    ('LakeOil',           'BEI-BT',         'road_loss_pct', '0.5'),
    ('Alfa',              'BEI-Bt',         'road_loss_pct', '0.5'),
    ('Totsa',             'BEI-LLW',        'road_loss_pct', '0.5'),
    ('LakeOil',           'BEI-LLW',        'road_loss_pct', '0.5'),

    -- -----------------------
    -- Duty / Excise (common)
    -- -----------------------
    ('Camel',   'Dar-BT',     'duty_tpl',        '4466.68'),
    ('Camel',   'Dar-BT',     'excise_duty_tpl', '4913.34'),
    ('Augusta', 'NAC-BT',     'duty_tpl',        '4466.68'),
    ('Augusta', 'NAC-BT',     'excise_duty_tpl', '4913.34'),
    ('Totsa',   'Beira - Bt', 'duty_tpl',        '4466.68'),
    ('Totsa',   'Beira - Bt', 'excise_duty_tpl', '4913.34'),
    ('LakeOil', 'BEI-BT',     'duty_tpl',        '4466.68'),
    ('LakeOil', 'BEI-BT',     'excise_duty_tpl', '4913.34'),
    ('Alfa',    'BEI-Bt',     'duty_tpl',        '4466.68'),
    ('Alfa',    'BEI-Bt',     'excise_duty_tpl', '4913.34'),
    ('Totsa',   'BEI-LLW',    'duty_tpl',        '4466.68'),
    ('Totsa',   'BEI-LLW',    'excise_duty_tpl', '4913.34'),
    ('LakeOil', 'BEI-LLW',    'duty_tpl',        '4466.68'),
    ('LakeOil', 'BEI-LLW',    'excise_duty_tpl', '4913.34'),

    -- -----------------------
    -- Route share (%) where shown
    -- -----------------------
    ('Camel',         'DAR-Lilongwe', 'route_share_pct', '20.90'),
    ('Oilcom-DAR',    'DAR-Mzuzu',    'route_share_pct', '3.00'),
    ('Oilcom-MCCL',   'DAR-Mzuzu',    'route_share_pct', '2.06'),
    ('Oilcom-DAR',    'Dar-Lilongwe', 'route_share_pct', '7.05'),
    ('Oilcom-MCCL',   'Dar-Lilongwe', 'route_share_pct', '7.79'),
    ('LakeOil',       'DAR - LLW',    'route_share_pct', '4.30'),
    ('Lakeoil',       'DAR',          'route_share_pct', '4.30'),
    ('Camel',         'DAR-Mzuzu',    'route_share_pct', '10.00'),
    ('Camel',         'Dar-BT',       'route_share_pct', '17.50'),
    ('Totsa',         'Beira - Bt',   'route_share_pct', '9.00')

  ) AS t(supplier_name, route_name, key, value)
),

-- =========================================================
-- 2) Resolve route IDs in your DB (supplier+route_name).
--    NOTE: if duplicates exist, all matching route rows get seeded.
-- =========================================================
resolved AS (
  SELECT
    ns.id AS negotiation_set_id,
    r.id  AS route_id,
    v.key,
    v.value::numeric AS value
  FROM ns
  JOIN vals v ON true
  JOIN er_pricing_route r ON r.route_name = v.route_name
  JOIN er_pricing_supplier s ON s.id = r.supplier_id AND s.name = v.supplier_name
)

-- =========================================================
-- 3) Upsert into route negotiated values
--    (notes + timestamps are REQUIRED columns in your table)
-- =========================================================
INSERT INTO er_pricing_routenegotiatedvalue
  (negotiation_set_id, route_id, key, value, notes, created_at, updated_at)
SELECT
  negotiation_set_id,
  route_id,
  key,
  value,
  'seed 2022-02-28',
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

echo "=== Running seed SQL inside db container ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb < "${SQL_FILE}"

echo "=== Count negotiated rows in active negotiation set (after seed) ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb -c "
SELECT count(*) AS negotiated_rows
FROM er_pricing_routenegotiatedvalue v
JOIN er_pricing_negotiationset ns ON ns.id=v.negotiation_set_id
WHERE ns.is_active=true;
"

echo "=== Apply negotiated defaults into RUN ${RUN_ID} for the seeded keys ==="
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
         max(value) FILTER (WHERE key='duty_tpl')              AS duty_tpl,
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

echo "=== Remaining all-zero rows in Run ${RUN_ID} (these have NO negotiated data yet) ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb -c "
SELECT COUNT(*) AS still_zero
FROM er_pricing_routepricinginput
WHERE run_id=${RUN_ID}
  AND ex_tank_margin_usd_mt=0
  AND clearing_handling_tpl=0
  AND duty_tpl=0
  AND excise_duty_tpl=0;
"
