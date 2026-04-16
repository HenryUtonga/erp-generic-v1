from pathlib import Path

sql = r"""
BEGIN;

-- =========================================================
-- 0) Ensure we have an ACTIVE Negotiation Set
-- =========================================================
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

-- =========================================================
-- 1) Values to seed (match supplier name + route_name EXACTLY)
-- =========================================================
v AS (
  SELECT * FROM (VALUES
    ('Camel',  'DAR-Lilongwe', 'ex_tank_margin_usd_mt', '371.00'),
    ('Camel',  'DAR-Mzuzu',    'ex_tank_margin_usd_mt', '338.00'),
    ('Camel',  'Dar-BT',       'ex_tank_margin_usd_mt', '411.00'),

    ('Oilcom-DAR',  'DAR-Mzuzu',     'ex_tank_margin_usd_mt', '237.86'),
    ('Oilcom-DAR',  'Dar-Lilongwe',  'ex_tank_margin_usd_mt', '237.86'),
    ('Oilcom-MCCL', 'DAR-Mzuzu',     'ex_tank_margin_usd_mt', '240.84'),
    ('Oilcom-MCCL', 'Dar-Lilongwe',  'ex_tank_margin_usd_mt', '240.84'),

    ('Augusta', 'NAC-BT',      'ex_tank_margin_usd_mt', '229.05'),

    ('LakeOil', 'DAR - LLW',   'ex_tank_margin_usd_mt', '373.99'),
    ('LakeOil', 'BEI-BT',      'ex_tank_margin_usd_mt', '354.88'),
    ('LakeOil', 'BEI-LLW',     'ex_tank_margin_usd_mt', '297.70'),

    ('Alfa',    'BEI-Bt',      'ex_tank_margin_usd_mt', '120.00'),
    ('Totsa',   'Beira - Bt',  'ex_tank_margin_usd_mt', '145.00'),
    ('Totsa',   'BEI-LLW',     'ex_tank_margin_usd_mt', '145.00'),

    ('Oilcom-DAR',  'DAR-Mzuzu',     'clearing_handling_tpl', '18.7543'),
    ('Oilcom-DAR',  'Dar-Lilongwe',  'clearing_handling_tpl', '18.7543'),
    ('Oilcom-MCCL', 'DAR-Mzuzu',     'clearing_handling_tpl', '18.7543'),
    ('Oilcom-MCCL', 'Dar-Lilongwe',  'clearing_handling_tpl', '18.7543'),
    ('Camel',       'Dar-BT',        'clearing_handling_tpl', '18.7543'),
    ('Augusta',     'NAC-BT',        'clearing_handling_tpl', '18.7543'),
    ('LakeOil',     'BEI-BT',        'clearing_handling_tpl', '18.7543'),
    ('LakeOil',     'BEI-LLW',       'clearing_handling_tpl', '18.7543'),
    ('Alfa',        'BEI-Bt',        'clearing_handling_tpl', '18.7543'),
    ('Totsa',       'Beira - Bt',    'clearing_handling_tpl', '18.7543'),
    ('Totsa',       'BEI-LLW',       'clearing_handling_tpl', '18.7543'),

    ('Oilcom-DAR',  'DAR-Mzuzu',     'road_loss_pct', '0.5'),
    ('Oilcom-DAR',  'Dar-Lilongwe',  'road_loss_pct', '0.5'),
    ('Oilcom-MCCL', 'DAR-Mzuzu',     'road_loss_pct', '0.5'),
    ('Oilcom-MCCL', 'Dar-Lilongwe',  'road_loss_pct', '0.5'),
    ('Camel',       'Dar-BT',        'road_loss_pct', '0.5'),
    ('LakeOil',     'BEI-BT',        'road_loss_pct', '0.5'),
    ('LakeOil',     'BEI-LLW',       'road_loss_pct', '0.5'),
    ('Alfa',        'BEI-Bt',        'road_loss_pct', '0.5'),
    ('Totsa',       'Beira - Bt',    'road_loss_pct', '0.5'),
    ('Totsa',       'BEI-LLW',       'road_loss_pct', '0.5'),

    ('Camel',   'Dar-BT',       'duty_tpl',        '4466.68'),
    ('Camel',   'Dar-BT',       'excise_duty_tpl', '4913.34'),
    ('Augusta', 'NAC-BT',       'duty_tpl',        '4466.68'),
    ('Augusta', 'NAC-BT',       'excise_duty_tpl', '4913.34'),
    ('LakeOil', 'BEI-BT',       'duty_tpl',        '4466.68'),
    ('LakeOil', 'BEI-BT',       'excise_duty_tpl', '4913.34'),
    ('LakeOil', 'BEI-LLW',      'duty_tpl',        '4466.68'),
    ('LakeOil', 'BEI-LLW',      'excise_duty_tpl', '4913.34'),
    ('Alfa',    'BEI-Bt',       'duty_tpl',        '4466.68'),
    ('Alfa',    'BEI-Bt',       'excise_duty_tpl', '4913.34'),
    ('Totsa',   'Beira - Bt',   'duty_tpl',        '4466.68'),
    ('Totsa',   'Beira - Bt',   'excise_duty_tpl', '4913.34'),
    ('Totsa',   'BEI-LLW',      'duty_tpl',        '4466.68'),
    ('Totsa',   'BEI-LLW',      'excise_duty_tpl', '4913.34'),

    ('Camel',      'DAR-Lilongwe', 'route_share_pct', '20.90'),
    ('Oilcom-DAR', 'DAR-Mzuzu',    'route_share_pct', '3.00'),
    ('Oilcom-MCCL','DAR-Mzuzu',    'route_share_pct', '2.06'),
    ('Oilcom-DAR', 'Dar-Lilongwe', 'route_share_pct', '7.05'),
    ('Oilcom-MCCL','Dar-Lilongwe', 'route_share_pct', '7.79'),
    ('LakeOil',    'DAR - LLW',    'route_share_pct', '4.30'),
    ('Camel',      'DAR-Mzuzu',    'route_share_pct', '10.00'),
    ('Camel',      'Dar-BT',       'route_share_pct', '17.50'),
    ('Totsa',      'Beira - Bt',   'route_share_pct', '9.00')
  ) AS t(supplier_name, route_name, k, val)
),

-- =========================================================
-- 2) Resolve Route IDs (join supplier + route_name)
-- =========================================================
resolved AS (
  SELECT
    ns.id AS negotiation_set_id,
    r.id  AS route_id,
    v.k   AS key,
    v.val::numeric AS value
  FROM ns
  JOIN v ON TRUE
  JOIN er_pricing_supplier s ON s.name = v.supplier_name
  JOIN er_pricing_route r ON r.supplier_id = s.id AND r.route_name = v.route_name
)

-- =========================================================
-- 3) Delete existing rows for these exact keys, then insert
-- =========================================================
DELETE FROM er_pricing_routenegotiatedvalue x
USING resolved z
WHERE x.negotiation_set_id = z.negotiation_set_id
  AND x.route_id = z.route_id
  AND x.key = z.key;

INSERT INTO er_pricing_routenegotiatedvalue (negotiation_set_id, route_id, key, value)
SELECT negotiation_set_id, route_id, key, value
FROM resolved;

COMMIT;
"""

out = Path("/opt/workflow/seed_negotiated_terms_2022_02_28.sql")
out.write_text(sql.strip() + "\n")
print(f"OK: wrote {out} ({out.stat().st_size} bytes)")
