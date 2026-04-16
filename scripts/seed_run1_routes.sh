#!/bin/bash

sudo docker compose exec -T db psql -U workflowuser -d workflowdb << 'SQL'

UPDATE er_pricing_routepricingresult
SET
    fob_tpl = CASE id
        WHEN 592 THEN 160120.40
        WHEN 596 THEN 163744.30
        WHEN 594 THEN 149576.82
        ELSE fob_tpl
    END,
    rail_tpl = CASE id
        WHEN 592 THEN 266.07
        WHEN 596 THEN 305.62
        WHEN 594 THEN 0.00
        ELSE rail_tpl
    END,
    road_tpl = CASE id
        WHEN 592 THEN 37362.85
        WHEN 596 THEN 35202.91
        WHEN 594 THEN 25056.83
        ELSE road_tpl
    END,
    clearing_handling_tpl = CASE id
        WHEN 592 THEN 3963.28
        WHEN 596 THEN 762.66
        WHEN 594 THEN 1267.94
        ELSE clearing_handling_tpl
    END,
    broker_commission_tpl = 0.00,
    git_ins_tpl = 0.00,
    road_loss_tpl = 0.00,
    storage_loss_tpl = CASE id
        WHEN 592 THEN 280.99
        WHEN 596 THEN 2254.21
        WHEN 594 THEN 876.39
        ELSE storage_loss_tpl
    END,
    rail_loss_tpl = 0.00,
    rail_storage_loss_tpl = 0.00,
    iblc_llw_tpl = CASE id
        WHEN 592 THEN 216056.59
        WHEN 596 THEN 216332.70
        WHEN 594 THEN 190840.98
        ELSE iblc_llw_tpl
    END
WHERE id IN (592,594,596);

SQL
