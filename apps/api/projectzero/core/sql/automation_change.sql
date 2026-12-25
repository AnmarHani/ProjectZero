-- Keep the original database triggers and their queues in place.
CREATE OR REPLACE FUNCTION pz_change_issue() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    changed text[];
    origin text := COALESCE(NULLIF(split_part(current_setting('projectzero.chain', true), ':', 1), ''), 'person');
BEGIN
    IF TG_OP = 'INSERT' THEN
        PERFORM pz_change_report(NEW.id, ARRAY[]::text[], true, false);
    ELSIF TG_OP = 'DELETE' THEN
        PERFORM pz_change_report(OLD.id, ARRAY[]::text[], false, true);
    ELSE
        changed := pz_change_columns(to_jsonb(OLD), to_jsonb(NEW));
        IF changed IS NOT NULL THEN
            PERFORM pz_change_report(NEW.id, changed, false, false);
            -- Retain the first state in a coalesced transition. Never put issue text into the queue.
            IF OLD.state_id IS DISTINCT FROM NEW.state_id THEN
                UPDATE pz_core_job
                   SET payload = payload || jsonb_build_object('old_state_id', OLD.state_id)
                 WHERE state = 'queued' AND dedupe_key = 'items.changed:' || NEW.id::text || ':' || origin
                   AND NOT (payload ? 'old_state_id');
            END IF;
        END IF;
    END IF;
    RETURN NULL;
EXCEPTION WHEN OTHERS THEN
    RAISE WARNING 'Change report unavailable (SQLSTATE %)', SQLSTATE;
    RETURN NULL;
END;
$$;

-- `issue_assignees`, `issue_labels` and `pz_items_value` point at the item with `issue_id`. TG_ARGV[0] names what
-- changed: `assignees`, `labels`, or `field`, which becomes `field:<field id>`.
CREATE OR REPLACE FUNCTION pz_change_part() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    old_row jsonb := CASE WHEN TG_OP = 'INSERT' THEN NULL ELSE to_jsonb(OLD) END;
    new_row jsonb := CASE WHEN TG_OP = 'DELETE' THEN NULL ELSE to_jsonb(NEW) END;
    names text[];
BEGIN
    IF TG_OP = 'UPDATE' AND pz_change_columns(old_row, new_row) IS NULL THEN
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
    PERFORM pz_change_report((old_row ->> 'issue_id')::uuid, names, false, false);
    IF (new_row ->> 'issue_id') IS DISTINCT FROM (old_row ->> 'issue_id') THEN
        PERFORM pz_change_report((new_row ->> 'issue_id')::uuid, names, false, false);
    END IF;
    RETURN NULL;
EXCEPTION WHEN OTHERS THEN
    RAISE WARNING 'Change report unavailable (SQLSTATE %)', SQLSTATE;
    RETURN NULL;
END;
$$;

-- down:
CREATE OR REPLACE FUNCTION pz_change_issue() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    changed text[];
BEGIN
    IF TG_OP = 'INSERT' THEN
        PERFORM pz_change_report(NEW.id, ARRAY[]::text[], true, false);
    ELSIF TG_OP = 'DELETE' THEN
        PERFORM pz_change_report(OLD.id, ARRAY[]::text[], false, true);
    ELSE
        changed := pz_change_columns(to_jsonb(OLD), to_jsonb(NEW));
        IF changed IS NOT NULL THEN
            PERFORM pz_change_report(NEW.id, changed, false, false);
        END IF;
    END IF;
    RETURN NULL;
END;
$$;

-- `issue_assignees`, `issue_labels` and `pz_items_value` point at the item with `issue_id`. TG_ARGV[0] names what
-- changed: `assignees`, `labels`, or `field`, which becomes `field:<field id>`.
CREATE OR REPLACE FUNCTION pz_change_part() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    old_row jsonb := CASE WHEN TG_OP = 'INSERT' THEN NULL ELSE to_jsonb(OLD) END;
    new_row jsonb := CASE WHEN TG_OP = 'DELETE' THEN NULL ELSE to_jsonb(NEW) END;
    names text[];
BEGIN
    IF TG_OP = 'UPDATE' AND pz_change_columns(old_row, new_row) IS NULL THEN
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
    PERFORM pz_change_report((old_row ->> 'issue_id')::uuid, names, false, false);
    IF (new_row ->> 'issue_id') IS DISTINCT FROM (old_row ->> 'issue_id') THEN
        PERFORM pz_change_report((new_row ->> 'issue_id')::uuid, names, false, false);
    END IF;
    RETURN NULL;
END;
$$;
