#!/usr/bin/env bash
set -euo pipefail

SQLFILE="/opt/workflow/seed_negotiated_terms_2022_02_28.sql"

echo "=== Writing SQL to: $SQLFILE ==="

cat > "$SQLFILE" <<'SQL'
BEGIN;

-- Ensure ACTIVE Negotiation Set exists
WITH existing AS (
  SELECT id
  FROM er_pricing_negotiationset
  WHERE is_active = TRUE
  ORDER BY valid_from DESC NULLS LAST, id DESC
  LIMIT 1
),
created AS (
  INSERT INTO er_pricing_negotiationset (name, valid_from, is_active)
  SELECT 'Seed 2022-02-28', DATE '2022-02-28', TRUE
  WHERE NOT EXISTS (SELECT 1 FROM existing)
  RETURNING id
),
ns AS (
  SELECT id FROM created
  UNION ALL
  SELECT id FROM existing
),
vals AS (
  VALUES
    -- Ex-Tank Margin (US$/MT)
    ('Camel',            'DAR-Lilongwe',   'ex_tank_margin_usd_mt',  '371.00'),
    ('Oilcom-DAR',       'DAR-Mzuzu',      'ex_tank_margin_usd_mt',  '237.86'),
    ('Oilcom-MCCL',      'DAR-Mzuzu',      'ex_tank_margin_usd_mt',  '240.84'),
    ('Oilcom-MCCL MBEYA','DAR-Mzuzu',      'ex_tank_margin_usd_mt',  '308.56'),
    ('Oilcom-DAR',       'Dar-Lilongwe',   'ex_tank_margin_usd_mt',  '237.86'),
    ('Oilcom-MCCL',      'Dar-Lilongwe',   'ex_tank_margin_usd_mt',  '240.84'),
    ('Oilcom-MCCL MBEYA','Dar-Lilongwe',   'ex_tank_margin_usd_mt',  '308.56'),
    ('LakeOil',          'DAR - LLW',      'ex_tank_margin_usd_mt',  '373.99'),
    ('Lakeoil',          'DAR',            'ex_tank_margin_usd_mt',  '339.99'),
    ('Camel',            'DAR-Mzuzu',      'ex_tank_margin_usd_mt',  '338.00'),
    ('Camel',            'Dar-BT',         'ex_tank_margin_usd_mt',  '411.00'),
    ('Augusta',          'NAC-BT',         'ex_tank_margin_usd_mt',  '229.05'),
    ('Totsa',            'Beira - Bt',     'ex_tank_margin_usd_mt',  '145.00'),
    ('LakeOil',          'BEI-BT',         'ex_tank_margin_usd_mt',  '354.88'),
    ('Alfa',             'BEI-Bt',         'ex_tank_margin_usd_mt',  '120.00'),
    ('Totsa',            'BEI-LLW',        'ex_tank_margin_usd_mt',  '145.00'),
    ('LakeOil',          'BEI-LLW',        'ex_tank_margin_usd_mt',  '297.70'),

    -- Clearing & Handling (TPL)
    ('Oilcom-DAR',       'DAR-Mzuzu',      'clearing_handling_tpl',  '18.7543'),
    ('Oilcom-MCCL',      'DAR-Mzuzu',      'clearing_handling_tpl',  '18.7543'),
    ('Oilcom-MCCL MBEYA','DAR-Mzuzu',      'clearing_handling_tpl',  '18.7543'),
    ('Oilcom-DAR',       'Dar-Lilongwe',   'clearing_handling_tpl',  '18.7543'),
    ('Oilcom-MCCL',      'Dar-Lilongwe',   'clearing_handling_tpl',  '18.7543'),
    ('Oilcom-MCCL MBEYA','Dar-Lilongwe',   'clearing_handling_tpl',  '18.7543'),
    ('Camel',            'Dar-BT',         'clearing_handling_tpl',  '18.7543'),
    ('Augusta',          'NAC-BT',         'clearing_handling_tpl',  '18.7543'),
    ('Totsa',            'Beira - Bt',     'clearing_handling_tpl',  '18.7543'),
    ('LakeOil',          'BEI-BT',         'clearing_handling_tpl',  '18.7543'),
    ('Alfa',             'BEI-Bt',         'clearing_handling_tpl',  '18.7543'),
    ('Totsa',            'BEI-LLW',        'clearing_handling_tpl',  '18.7543'),
    ('LakeOil',          'BEI-LLW',        'clearing_handling_tpl',  '18.7543'),

    -- Road loss (%)
    ('Oilcom-DAR',       'DAR-Mzuzu',      'road_loss_pct',          '0.5'),
    ('Oilcom-MCCL',      'DAR-Mzuzu',      'road_loss_pct',          '0.5'),
    ('Oilcom-MCCL MBEYA','DAR-Mzuzu',      'road_loss_pct',          '0.5'),
    ('Oilcom-DAR',       'Dar-Lilongwe',   'road_loss_pct',          '0.5'),
    ('Oilcom-MCCL',      'Dar-Lilongwe',   'road_loss_pct',          '0.5'),
    ('Oilcom-MCCL MBEYA','Dar-Lilongwe',   'road_loss_pct',          '0.5'),
    ('Camel',            'Dar-BT',         'road_loss_pct',          '0.5'),
    ('LakeOil',          'BEI-BT',         'road_loss_pct',          '0.5'),
    ('Alfa',             'BEI-Bt',         'road_loss_pct',          '0.5'),
    ('Totsa',            'BEI-LLW',        'road_loss_pct',          '0.5'),
    ('LakeOil',          'BEI-LLW',        'road_loss_pct',          '0.5'),

    -- Duty / Excise (TPL)
    ('Camel',            'Dar-BT',         'duty_tpl',               '4466.68'),
    ('Camel',            'Dar-BT',         'excise_duty_tpl',        '4913.34'),
    ('Augusta',          'NAC-BT',         'duty_tpl',               '4466.68'),
    ('Augusta',          'NAC-BT',         'excise_duty_tpl',        '4913.34'),
    ('Totsa',            'Beira - Bt',     'duty_tpl',               '4466.68'),
    ('Totsa',            'Beira - Bt',     'excise_duty_tpl',        '4913.34'),
    ('LakeOil',          'BEI-BT',         'duty_tpl',               '4466.68'),
    ('LakeOil',          'BEI-BT',         'excise_duty_tpl',        '4913.34'),
    ('Alfa',             'BEI-Bt',         'duty_tpl',               '4466.68'),
    ('Alfa',             'BEI-Bt',         'excise_duty_tpl',        '4913.34'),
    ('Totsa',            'BEI-LLW',        'duty_tpl',               '4466.68'),
    ('Totsa',            'BEI-LLW',        'excise_duty_tpl',        '4913.34'),
    ('LakeOil',          'BEI-LLW',        'duty_tpl',               '4466.68'),
    ('LakeOil',          'BEI-LLW',        'excise_duty_tpl',        '4913.34'),

    -- Route Share (%)
    ('Camel',            'Dar-BT',         'route_share_pct',        '17.50'),
    ('LakeOil',          'DAR - LLW',      'route_share_pct',        '4.30'),
    ('Lakeoil',          'DAR',            'route_share_pct',        '4.30'),
    ('Camel',            'DAR-Mzuzu',      'route_share_pct',        '10.00'),
    ('Camel',            'DAR-Lilongwe',   'route_share_pct',        '20.90'),
    ('Oilcom-DAR',       'DAR-Mzuzu',      'route_share_pct',        '3.00'),
    ('Oilcom-MCCL',      'DAR-Mzuzu',      'route_share_pct',        '2.06'),
    ('Oilcom-DAR',       'Dar-Lilongwe',   'route_share_pct',        '7.05'),
    ('Oilcom-MCCL',      'Dar-Lilongwe',   'route_share_pct',        '7.79'),
    ('Totsa',            'Beira - Bt',     'route_share_pct',        '9.00')
),
resolved AS (
  SELECT
    ns.id AS negotiation_set_id,
    r.id  AS route_id,
    v.column3::varchar(64) AS key,
    (v.column4)::numeric(18,6) AS value
  FROM ns
  JOIN vals v ON TRUE
  JOIN er_pricing_supplier s
    ON s.name = v.column1
  JOIN er_pricing_route r
    ON r.supplier_id = s.id
   AND lower(replace(r.route_name, ' ', '')) = lower(replace(v.column2, ' ', ''))
)
INSERT INTO er_pricing_routenegotiatedvalue
  (negotiation_set_id, route_id, key, value, notes, created_at, updated_at)
SELECT
  negotiation_set_id,
  route_id,
  key,
  value,
  'seed 2022-02-28'::varchar(255) AS notes,
  now() AS created_at,
  now() AS updated_at
FROM resolved
ON CONFLICT (negotiation_set_id, route_id, key)
DO UPDATE SET
  value = EXCLUDED.value,
  notes = EXCLUDED.notes,
  updated_at = now();

COMMIT;
SQL

echo "=== SQL written. Size: ==="
ls -lh "$SQLFILE"

echo "=== Running seed SQL inside db container ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb < "$SQLFILE"

echo "=== Count seeded rows ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb -c "SELECT count(*) AS seeded_rows FROM er_pricing_routenegotiatedvalue;"

echo "=== Sample rows (active negotiation set) ==="
sudo docker compose exec -T db psql -U workflowuser -d workflowdb -c "
SELECT s.name AS supplier, r.route_name, v.key, v.value, v.notes
FROM er_pricing_routenegotiatedvalue v
JOIN er_pricing_negotiationset ns ON ns.id=v.negotiation_set_id
JOIN er_pricing_route r ON r.id=v.route_id
JOIN er_pricing_supplier s ON s.id=r.supplier_id
WHERE ns.is_active = true
ORDER BY s.name, r.route_name, v.key
LIMIT 60;
"