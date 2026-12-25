-- What has been recorded stays as it was. Only the purge command may remove old entries, after
-- SET LOCAL projectzero.purge = 'on' in its own transaction.
CREATE FUNCTION pz_g5_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF current_setting('projectzero.purge', true) IS DISTINCT FROM 'on' THEN
        RAISE EXCEPTION 'Guard G5: % is never changed', TG_TABLE_NAME USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$;
CREATE FUNCTION pz_g5_protect(table_name text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    EXECUTE format(
        'CREATE TRIGGER pz_g5_immutable BEFORE UPDATE OR DELETE ON %I
         FOR EACH STATEMENT EXECUTE FUNCTION pz_g5_immutable()', table_name);
END;
$$;
SELECT pz_g5_protect('pz_core_audit');

-- down:
DROP FUNCTION IF EXISTS pz_g5_protect(text);
DROP FUNCTION IF EXISTS pz_g5_immutable() CASCADE;
