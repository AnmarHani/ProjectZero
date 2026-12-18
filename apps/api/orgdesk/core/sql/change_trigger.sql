-- Every change of a work item becomes one waiting job of kind `items.changed` (design 11.5, TK-307).
--
-- Plane's views raise no event we could listen to, several paths use `bulk_update`, and background tasks change
-- items too. A trigger sees all of them, in the same transaction as the change. It writes one row per item and
-- chain: a second change to the same item while the job still waits merges its columns into that row, so it can
-- neither fail Plane's save nor be lost. Changes of different chains are never merged (automation, FR-17).
--
-- The acting transaction names its chain with `SET LOCAL orgdesk.chain = '<chain id>:<depth>:<rule id>'`
-- (`orgdesk.items.changes.chain`). A change made by a person has none.
--
-- The payload holds IDs and column names only, never content: `issue`, `columns` (sorted names: Plane's columns
-- of `issues`, `assignees`, `labels`, and `field:<field id>` for a custom value), `created`, `deleted`, `chain`,
-- `depth`, `rule`.

CREATE FUNCTION od_change_report(issue uuid, changed text[], created boolean, deleted boolean) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE
    setting text := NULLIF(current_setting('orgdesk.chain', true), '');
    parts text[];
    v_chain uuid;
    v_depth integer := 0;
    v_rule uuid;
BEGIN
    IF issue IS NULL THEN
        RETURN;
    END IF;
    IF setting IS NOT NULL THEN
        parts := string_to_array(setting, ':');
        v_chain := parts[1]::uuid;
        v_depth := COALESCE(NULLIF(parts[2], ''), '0')::integer;
        v_rule := NULLIF(parts[3], '')::uuid;
    END IF;
    INSERT INTO od_core_job AS job (id, created_at, updated_at, kind, payload, run_at, state, attempts, max_attempts,
                                    last_error, dedupe_key, chain_id, depth, rule_id, private)
    VALUES (
        gen_random_uuid(), clock_timestamp(), clock_timestamp(), 'items.changed',
        jsonb_build_object(
            'issue', issue, 'columns', to_jsonb(COALESCE(changed, ARRAY[]::text[])), 'created', created,
            'deleted', deleted, 'chain', v_chain, 'depth', v_depth, 'rule', v_rule
        ),
        clock_timestamp(), 'queued', 0, 6, '',
        'items.changed:' || issue::text || ':' || COALESCE(v_chain::text, 'person'), v_chain, v_depth, v_rule, false
    )
    ON CONFLICT (dedupe_key) WHERE state = 'queued'
    DO UPDATE SET
        payload = job.payload || jsonb_build_object(
            'columns', (
                SELECT COALESCE(jsonb_agg(name ORDER BY name), '[]'::jsonb)
                FROM (
                    SELECT jsonb_array_elements_text(job.payload -> 'columns')
                    UNION
                    SELECT jsonb_array_elements_text(EXCLUDED.payload -> 'columns')
                ) AS names (name)
            ),
            'created', COALESCE((job.payload ->> 'created')::boolean, false) OR created,
            'deleted', COALESCE((job.payload ->> 'deleted')::boolean, false) OR deleted
        ),
        run_at = LEAST(job.run_at, EXCLUDED.run_at),
        updated_at = EXCLUDED.updated_at;
END;
$$;

-- The columns of a row that changed, without the ones Plane touches on every save.
CREATE FUNCTION od_change_columns(old_row jsonb, new_row jsonb) RETURNS text[] LANGUAGE sql IMMUTABLE AS $$
    SELECT array_agg(n.key ORDER BY n.key)
    FROM jsonb_each(new_row) AS n
    LEFT JOIN jsonb_each(old_row) AS o ON o.key = n.key
    WHERE n.value IS DISTINCT FROM o.value AND n.key NOT IN ('updated_at', 'updated_by_id');
$$;

CREATE FUNCTION od_change_issue() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    changed text[];
BEGIN
    IF TG_OP = 'INSERT' THEN
        PERFORM od_change_report(NEW.id, ARRAY[]::text[], true, false);
    ELSIF TG_OP = 'DELETE' THEN
        PERFORM od_change_report(OLD.id, ARRAY[]::text[], false, true);
    ELSE
        changed := od_change_columns(to_jsonb(OLD), to_jsonb(NEW));
        IF changed IS NOT NULL THEN
            PERFORM od_change_report(NEW.id, changed, false, false);
        END IF;
    END IF;
    RETURN NULL;
END;
$$;

-- `issue_assignees`, `issue_labels` and `od_items_value` point at the item with `issue_id`. TG_ARGV[0] names what
-- changed: `assignees`, `labels`, or `field`, which becomes `field:<field id>`.
CREATE FUNCTION od_change_part() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    old_row jsonb := CASE WHEN TG_OP = 'INSERT' THEN NULL ELSE to_jsonb(OLD) END;
    new_row jsonb := CASE WHEN TG_OP = 'DELETE' THEN NULL ELSE to_jsonb(NEW) END;
    names text[];
BEGIN
    IF TG_OP = 'UPDATE' AND od_change_columns(old_row, new_row) IS NULL THEN
        RETURN NULL;
    END IF;
    IF TG_ARGV[0] = 'field' THEN
        names := ARRAY(
            SELECT DISTINCT 'field:' || id FROM unnest(ARRAY[old_row ->> 'field_id', new_row ->> 'field_id']) AS id
            WHERE id IS NOT NULL ORDER BY 1
        );
    ELSE
        names := ARRAY[TG_ARGV[0]];
    END IF;
    PERFORM od_change_report((old_row ->> 'issue_id')::uuid, names, false, false);
    IF (new_row ->> 'issue_id') IS DISTINCT FROM (old_row ->> 'issue_id') THEN
        PERFORM od_change_report((new_row ->> 'issue_id')::uuid, names, false, false);
    END IF;
    RETURN NULL;
END;
$$;

CREATE TRIGGER od_change_issue AFTER INSERT OR UPDATE OR DELETE ON issues
    FOR EACH ROW EXECUTE FUNCTION od_change_issue();
CREATE TRIGGER od_change_assignee AFTER INSERT OR UPDATE OR DELETE ON issue_assignees
    FOR EACH ROW EXECUTE FUNCTION od_change_part('assignees');
CREATE TRIGGER od_change_label AFTER INSERT OR UPDATE OR DELETE ON issue_labels
    FOR EACH ROW EXECUTE FUNCTION od_change_part('labels');
CREATE TRIGGER od_change_value AFTER INSERT OR UPDATE OR DELETE ON od_items_value
    FOR EACH ROW EXECUTE FUNCTION od_change_part('field');

-- down:
DROP TRIGGER IF EXISTS od_change_value ON od_items_value;
DROP TRIGGER IF EXISTS od_change_label ON issue_labels;
DROP TRIGGER IF EXISTS od_change_assignee ON issue_assignees;
DROP TRIGGER IF EXISTS od_change_issue ON issues;
DROP FUNCTION IF EXISTS od_change_part();
DROP FUNCTION IF EXISTS od_change_issue();
DROP FUNCTION IF EXISTS od_change_columns(jsonb, jsonb);
DROP FUNCTION IF EXISTS od_change_report(uuid, text[], boolean, boolean);
