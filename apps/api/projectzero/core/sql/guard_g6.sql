-- No work item is related to a request: Plane shows the item at the other end of a relation with its name.
CREATE FUNCTION pz_g6_no_relations() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM issues JOIN pz_org_department ON queue_project_id = issues.project_id
        WHERE issues.id IN (NEW.issue_id, NEW.related_issue_id)
    ) THEN
        RAISE EXCEPTION 'Guard G6: a request has no relations' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER pz_g6_no_relations AFTER INSERT OR UPDATE ON issue_relations
    FOR EACH ROW EXECUTE FUNCTION pz_g6_no_relations();

-- down:
DROP TRIGGER IF EXISTS pz_g6_no_relations ON issue_relations;
DROP FUNCTION IF EXISTS pz_g6_no_relations();
