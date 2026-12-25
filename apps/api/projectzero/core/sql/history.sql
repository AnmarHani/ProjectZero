-- Take one snapshot under the same writer locks as trigger installation. Readers may continue.
-- Old created_at/completed_at values say nothing about when a task entered its current state or cycle.
LOCK TABLE states, issues, cycle_issues IN SHARE ROW EXCLUSIVE MODE;

INSERT INTO pz_ins_history_start (started_at) VALUES (clock_timestamp());
INSERT INTO pz_ins_status_interval (issue_id, project_id, state_id, completed, entered_at)
SELECT i.id, i.project_id, i.state_id, COALESCE(s."group" = 'completed', false), h.started_at
FROM issues i CROSS JOIN pz_ins_history_start h
LEFT JOIN states s ON s.id = i.state_id AND s.project_id = i.project_id
WHERE i.deleted_at IS NULL AND i.archived_at IS NULL AND NOT i.is_draft AND s."group" IS DISTINCT FROM 'triage';

INSERT INTO pz_ins_cycle_interval (issue_id, project_id, cycle_id, entered_at)
SELECT m.issue_id, m.project_id, m.cycle_id, h.started_at
FROM cycle_issues m CROSS JOIN pz_ins_history_start h
WHERE m.deleted_at IS NULL;

CREATE FUNCTION pz_ins_observe_issue() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    observed timestamptz := clock_timestamp();
    category text;
BEGIN
    IF TG_OP = 'DELETE' THEN
        DELETE FROM pz_ins_status_interval WHERE issue_id = OLD.id;
        DELETE FROM pz_ins_cycle_interval WHERE issue_id = OLD.id;
        RETURN NULL;
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF (OLD.project_id, OLD.state_id, OLD.is_draft, OLD.archived_at, OLD.deleted_at)
            IS NOT DISTINCT FROM (NEW.project_id, NEW.state_id, NEW.is_draft, NEW.archived_at, NEW.deleted_at) THEN
            RETURN NULL;
        END IF;
        UPDATE pz_ins_status_interval SET left_at = observed WHERE issue_id = OLD.id AND left_at IS NULL;
    END IF;
    IF NEW.deleted_at IS NULL AND NEW.archived_at IS NULL AND NOT NEW.is_draft THEN
        SELECT "group" INTO category FROM states WHERE id = NEW.state_id AND project_id = NEW.project_id;
        IF category IS DISTINCT FROM 'triage' THEN
            INSERT INTO pz_ins_status_interval (issue_id, project_id, state_id, completed, entered_at)
            VALUES (NEW.id, NEW.project_id, NEW.state_id, COALESCE(category = 'completed', false), observed);
        END IF;
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER pz_ins_observe_issue
    AFTER INSERT OR DELETE OR UPDATE OF state_id, project_id, is_draft, archived_at, deleted_at ON issues
    FOR EACH ROW EXECUTE FUNCTION pz_ins_observe_issue();

-- A change to a state's completion classification can affect tasks without any write to those tasks.
CREATE FUNCTION pz_ins_observe_group() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    observed timestamptz := clock_timestamp();
BEGIN
    IF (OLD."group" = 'completed') = (NEW."group" = 'completed')
       AND OLD."group" <> 'triage' AND NEW."group" <> 'triage' THEN
        RETURN NULL;
    END IF;
    UPDATE pz_ins_status_interval SET left_at = observed
    WHERE state_id = NEW.id AND project_id = NEW.project_id AND left_at IS NULL;
    IF NEW."group" <> 'triage' THEN
        INSERT INTO pz_ins_status_interval (issue_id, project_id, state_id, completed, entered_at)
        SELECT id, project_id, state_id, NEW."group" = 'completed', observed
        FROM issues WHERE state_id = NEW.id AND project_id = NEW.project_id
            AND deleted_at IS NULL AND archived_at IS NULL AND NOT is_draft;
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER pz_ins_observe_group AFTER UPDATE OF "group" ON states
    FOR EACH ROW WHEN (OLD."group" IS DISTINCT FROM NEW."group") EXECUTE FUNCTION pz_ins_observe_group();

CREATE FUNCTION pz_ins_observe_membership() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    observed timestamptz := clock_timestamp();
BEGIN
    IF TG_OP = 'UPDATE' AND (OLD.issue_id, OLD.project_id, OLD.cycle_id, OLD.deleted_at)
        IS NOT DISTINCT FROM (NEW.issue_id, NEW.project_id, NEW.cycle_id, NEW.deleted_at) THEN
        RETURN NULL;
    END IF;
    IF TG_OP <> 'INSERT' AND OLD.deleted_at IS NULL THEN
        UPDATE pz_ins_cycle_interval SET left_at = observed
        WHERE issue_id = OLD.issue_id AND cycle_id = OLD.cycle_id AND left_at IS NULL;
    END IF;
    IF TG_OP <> 'DELETE' AND NEW.deleted_at IS NULL THEN
        INSERT INTO pz_ins_cycle_interval (issue_id, project_id, cycle_id, entered_at)
        VALUES (NEW.issue_id, NEW.project_id, NEW.cycle_id, observed);
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER pz_ins_observe_membership
    AFTER INSERT OR DELETE OR UPDATE OF issue_id, project_id, cycle_id, deleted_at ON cycle_issues
    FOR EACH ROW EXECUTE FUNCTION pz_ins_observe_membership();

-- One row per observed item and cycle at the last instant of each local day. Generate local dates, not
-- 24-hour steps, so a daylight-saving change cannot shift a membership into a neighbouring day.
CREATE VIEW pz_ins_cycle_day AS
WITH settings AS (
    SELECT COALESCE((SELECT timezone FROM pz_core_org_settings LIMIT 1), 'UTC') AS zone,
           statement_timestamp() AS observed
), boundaries AS (
    SELECT d::date AS day,
           LEAST(((d + interval '1 day') AT TIME ZONE zone) - interval '1 microsecond', observed) AS at_time
    FROM settings CROSS JOIN pz_ins_history_start
    CROSS JOIN LATERAL generate_series(
        date_trunc('day', started_at AT TIME ZONE zone),
        date_trunc('day', observed AT TIME ZONE zone),
        interval '1 day'
    ) d
)
SELECT m.id::text || '/' || (b.day - DATE '2000-01-01')::text AS id, m.issue_id, m.project_id, m.cycle_id,
       b.day AS snapshot_day, s.completed
FROM boundaries b
JOIN pz_ins_cycle_interval m ON m.entered_at <= b.at_time AND (m.left_at IS NULL OR m.left_at > b.at_time)
JOIN pz_ins_status_interval s ON s.issue_id = m.issue_id AND s.project_id = m.project_id
    AND s.entered_at <= b.at_time AND (s.left_at IS NULL OR s.left_at > b.at_time);

-- down:
DROP VIEW IF EXISTS pz_ins_cycle_day;
DROP TRIGGER IF EXISTS pz_ins_observe_membership ON cycle_issues;
DROP TRIGGER IF EXISTS pz_ins_observe_group ON states;
DROP TRIGGER IF EXISTS pz_ins_observe_issue ON issues;
DROP FUNCTION IF EXISTS pz_ins_observe_membership();
DROP FUNCTION IF EXISTS pz_ins_observe_group();
DROP FUNCTION IF EXISTS pz_ins_observe_issue();
-- A later reinstall must start fresh rather than claiming coverage across a gap in observation.
TRUNCATE pz_ins_cycle_interval, pz_ins_status_interval, pz_ins_history_start;
