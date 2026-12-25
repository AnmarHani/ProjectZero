-- The id is stable so PostgreSQL can enforce uniqueness in the index, including concurrent inserts.
UPDATE pz_org_role SET permissions = array_remove(permissions, 'org.admins.manage')
WHERE key IS DISTINCT FROM 'owner' AND permissions @> ARRAY['org.admins.manage'];

INSERT INTO pz_org_role (id, created_at, updated_at, name_en, name_ar, key, permissions, is_builtin)
VALUES ('78fe580f-6360-4c84-9000-71701cb3e775', now(), now(), 'Owner', 'المالك', 'owner',
        array_append(COALESCE((SELECT permissions FROM pz_org_role WHERE key = 'admin'), ARRAY[]::text[]),
                     'org.admins.manage'), true)
ON CONFLICT (key) DO UPDATE SET permissions = EXCLUDED.permissions;

ALTER TABLE pz_org_role ADD CONSTRAINT pz_owner_exclusive_permission CHECK (
    (key IS NOT DISTINCT FROM 'owner') = (id = '78fe580f-6360-4c84-9000-71701cb3e775')
    AND (permissions @> ARRAY['org.admins.manage']) = (key IS NOT DISTINCT FROM 'owner')
);

CREATE UNIQUE INDEX pz_one_live_owner ON pz_org_grant (role_id)
WHERE role_id = '78fe580f-6360-4c84-9000-71701cb3e775' AND revoked_at IS NULL;

CREATE FUNCTION pz_owner_validate() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.role_id = '78fe580f-6360-4c84-9000-71701cb3e775' AND NEW.revoked_at IS NULL THEN
        PERFORM 1 FROM pz_org_audience WHERE id = NEW.audience_id FOR UPDATE;
        PERFORM 1 FROM pz_org_audience_entry e JOIN users u ON u.id = e.user_id
         WHERE e.audience_id = NEW.audience_id AND e.kind = 'person' AND u.is_active AND NOT u.is_bot
         FOR UPDATE OF u;
        IF NOT FOUND OR NEW.place_type <> 'organization'
           OR (SELECT count(*) FROM pz_org_audience_entry WHERE audience_id = NEW.audience_id) <> 1 THEN
            RAISE EXCEPTION 'Owner requires one active person on the organization' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER pz_owner_validate BEFORE INSERT OR UPDATE ON pz_org_grant
FOR EACH ROW EXECUTE FUNCTION pz_owner_validate();

-- An uninitialized installation has no people. Once assigned, ownership survives each transaction.
CREATE FUNCTION pz_owner_remains() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pz_org_grant
                   WHERE role_id = '78fe580f-6360-4c84-9000-71701cb3e775' AND revoked_at IS NULL) THEN
        RAISE EXCEPTION 'Transfer ownership before removing the owner' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END;
$$;
CREATE CONSTRAINT TRIGGER pz_owner_remains AFTER DELETE OR UPDATE ON pz_org_grant
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
WHEN (OLD.role_id = '78fe580f-6360-4c84-9000-71701cb3e775' AND OLD.revoked_at IS NULL)
EXECUTE FUNCTION pz_owner_remains();

CREATE FUNCTION pz_owner_audience() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM pz_org_grant
               WHERE role_id = '78fe580f-6360-4c84-9000-71701cb3e775' AND revoked_at IS NULL
                 AND audience_id IN (OLD.audience_id, NEW.audience_id)) THEN
        RAISE EXCEPTION 'The owner must remain one named person' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER pz_owner_audience AFTER INSERT OR UPDATE OR DELETE ON pz_org_audience_entry
FOR EACH ROW EXECUTE FUNCTION pz_owner_audience();

CREATE FUNCTION pz_owner_active() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (TG_OP = 'DELETE' OR NOT NEW.is_active OR NEW.is_bot) AND EXISTS (
        SELECT 1 FROM pz_org_grant g JOIN pz_org_audience_entry e ON e.audience_id = g.audience_id
        WHERE g.role_id = '78fe580f-6360-4c84-9000-71701cb3e775' AND g.revoked_at IS NULL AND e.user_id = OLD.id
    ) THEN
        RAISE EXCEPTION 'Transfer ownership before closing the account' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER pz_owner_active AFTER UPDATE OF is_active, is_bot OR DELETE ON users
FOR EACH ROW EXECUTE FUNCTION pz_owner_active();

-- Older grants could name groups. Resolve them once using the same active, human membership
-- as org.audience. Keep explicitly named inactive people, but they cannot become Owner.
CREATE TEMPORARY TABLE pz_prior_admins ON COMMIT DROP AS
SELECT g.id AS grant_id, g.created_at AS granted, e.kind = 'person' AS named,
       u.id AS person, u.is_active AND NOT u.is_bot AS eligible,
       COALESCE(member.joined, u.date_joined) AS joined
FROM pz_org_grant g JOIN pz_org_role r ON r.id = g.role_id
JOIN pz_org_audience_entry e ON e.audience_id = g.audience_id
CROSS JOIN LATERAL (
    SELECT e.user_id, NULL::timestamptz AS joined WHERE e.kind = 'person'
    UNION ALL SELECT id, date_joined FROM users WHERE e.kind = 'everyone'
    UNION ALL SELECT user_id, created_at FROM pz_org_team_member WHERE team_id = e.team_id
    UNION ALL SELECT user_id, created_at FROM pz_org_department_member WHERE department_id = e.department_id
) member
JOIN users u ON u.id = member.user_id
WHERE r.key = 'admin' AND g.place_type = 'organization' AND g.revoked_at IS NULL
      AND (e.kind = 'person' OR (u.is_active AND NOT u.is_bot));

DO $$
DECLARE
    promoted uuid;
    named_audience uuid;
    rest uuid;
    old_grant record;
BEGIN
    SELECT person INTO promoted FROM pz_prior_admins WHERE eligible
    ORDER BY granted, named DESC, joined, person LIMIT 1;

    -- Replace only Admin audiences that would confer rights on future members or still name
    -- the new Owner. Other grants can share the original audience, so never edit its entries.
    FOR old_grant IN
        SELECT g.id FROM pz_org_grant g JOIN pz_org_role r ON r.id = g.role_id
        WHERE r.key = 'admin' AND g.place_type = 'organization' AND g.revoked_at IS NULL
          AND EXISTS (SELECT 1 FROM pz_org_audience_entry e WHERE e.audience_id = g.audience_id
                      AND (e.user_id = promoted OR e.kind <> 'person'))
    LOOP
        IF EXISTS (SELECT 1 FROM pz_prior_admins
                   WHERE grant_id = old_grant.id AND person IS DISTINCT FROM promoted) THEN
            rest := gen_random_uuid();
            INSERT INTO pz_org_audience (id, created_at, updated_at) VALUES (rest, now(), now());
            INSERT INTO pz_org_audience_entry (id, created_at, updated_at, kind, user_id, audience_id)
            SELECT gen_random_uuid(), now(), now(), 'person', person, rest FROM pz_prior_admins
            WHERE grant_id = old_grant.id AND person IS DISTINCT FROM promoted GROUP BY person;
            UPDATE pz_org_grant SET audience_id = rest, updated_at = now() WHERE id = old_grant.id;
        ELSE
            UPDATE pz_org_grant SET revoked_at = now(), updated_at = now() WHERE id = old_grant.id;
        END IF;
    END LOOP;

    -- No active Admin on a new installation. Bootstrap or the recovery command assigns the first Owner.
    IF promoted IS NULL THEN RETURN; END IF;
    named_audience := gen_random_uuid();
    INSERT INTO pz_org_audience (id, created_at, updated_at) VALUES (named_audience, now(), now());
    INSERT INTO pz_org_audience_entry (id, created_at, updated_at, kind, user_id, audience_id)
    VALUES (gen_random_uuid(), now(), now(), 'person', promoted, named_audience);
    INSERT INTO pz_org_grant (id, created_at, updated_at, role_id, place_type, audience_id)
    VALUES (gen_random_uuid(), now(), now(), '78fe580f-6360-4c84-9000-71701cb3e775', 'organization', named_audience);
END;
$$;
DROP TABLE pz_prior_admins;

-- down:
DROP TRIGGER pz_owner_active ON users;
DROP FUNCTION pz_owner_active();
DROP TRIGGER pz_owner_audience ON pz_org_audience_entry;
DROP FUNCTION pz_owner_audience();
DROP TRIGGER pz_owner_remains ON pz_org_grant;
DROP FUNCTION pz_owner_remains();
DROP TRIGGER pz_owner_validate ON pz_org_grant;
DROP FUNCTION pz_owner_validate();
DROP INDEX pz_one_live_owner;
ALTER TABLE pz_org_role DROP CONSTRAINT pz_owner_exclusive_permission;
UPDATE pz_org_grant SET role_id = (SELECT id FROM pz_org_role WHERE key = 'admin')
WHERE role_id = '78fe580f-6360-4c84-9000-71701cb3e775';
-- Removing a field's last restriction would open it to everyone. Retain an unassignable
-- built-in role only while a field references it. Reapplying restores its permissions.
DELETE FROM pz_org_role r WHERE key = 'owner'
AND NOT EXISTS (SELECT 1 FROM pz_items_field_role WHERE role_id = r.id);
UPDATE pz_org_role SET permissions = ARRAY[]::text[] WHERE key = 'owner';
