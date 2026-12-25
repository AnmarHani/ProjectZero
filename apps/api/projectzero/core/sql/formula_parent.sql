-- When a sub-item leaves its parent (moved to another parent, detached, or deleted), the old parent ID is no longer
-- on the row after commit, so this trigger queues recalculation for the old parent directly.

CREATE FUNCTION pz_formula_old_parent() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.parent_id IS NOT NULL
       AND (TG_OP = 'DELETE' OR OLD.parent_id IS DISTINCT FROM NEW.parent_id)
       AND EXISTS (
           SELECT 1
           FROM pz_items_formula_dep d
           JOIN pz_items_field f ON f.id = d.formula_field_id
           WHERE d.via_children = true AND f.hidden_at IS NULL
       )
    THEN
        INSERT INTO pz_core_job (id, created_at, updated_at, kind, payload, run_at, state, attempts,
                                 max_attempts, last_error, dedupe_key, depth, private)
        VALUES (
            gen_random_uuid(), clock_timestamp(), clock_timestamp(), 'items.recalculate',
            jsonb_build_object('issue_ids', jsonb_build_array(OLD.parent_id::text), 'level', 1),
            clock_timestamp(), 'queued', 0, 6, '',
            'recalculate:' || OLD.parent_id::text, 0, false
        )
        ON CONFLICT (dedupe_key) WHERE state = 'queued'
        DO UPDATE SET run_at = LEAST(pz_core_job.run_at, EXCLUDED.run_at), updated_at = EXCLUDED.updated_at;
    END IF;
    RETURN NULL;
END;
$$;

CREATE TRIGGER pz_formula_old_parent AFTER UPDATE OF parent_id OR DELETE ON issues
    FOR EACH ROW EXECUTE FUNCTION pz_formula_old_parent();

-- down:
DROP TRIGGER IF EXISTS pz_formula_old_parent ON issues;
DROP FUNCTION IF EXISTS pz_formula_old_parent();
