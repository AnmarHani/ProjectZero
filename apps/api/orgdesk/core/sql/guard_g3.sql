-- Nobody is a member of a department's queue: Plane would show them every request in it. And the queue stays: Plane
-- removes for good, after 60 days, what is marked as deleted.
CREATE FUNCTION od_g3_no_members() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM od_org_department WHERE queue_project_id = NEW.project_id) THEN
        RAISE EXCEPTION 'Guard G3: nobody is a member of a queue' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER od_g3_no_members AFTER INSERT OR UPDATE ON project_members
    FOR EACH ROW EXECUTE FUNCTION od_g3_no_members();

CREATE FUNCTION od_g3_queue_stays() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM od_org_department WHERE queue_project_id = OLD.id) THEN
        RAISE EXCEPTION 'Guard G3: a queue is not deleted or archived' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER od_g3_queue_is_not_marked AFTER UPDATE ON projects
    FOR EACH ROW WHEN (NEW.deleted_at IS NOT NULL OR NEW.archived_at IS NOT NULL)
    EXECUTE FUNCTION od_g3_queue_stays();
CREATE TRIGGER od_g3_queue_is_not_deleted AFTER DELETE ON projects
    FOR EACH ROW EXECUTE FUNCTION od_g3_queue_stays();

-- down:
DROP TRIGGER IF EXISTS od_g3_queue_is_not_deleted ON projects;
DROP TRIGGER IF EXISTS od_g3_queue_is_not_marked ON projects;
DROP FUNCTION IF EXISTS od_g3_queue_stays();
DROP TRIGGER IF EXISTS od_g3_no_members ON project_members;
DROP FUNCTION IF EXISTS od_g3_no_members();
