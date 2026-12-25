-- Nothing is published: a deploy board opens a project to anyone with its link.
CREATE FUNCTION pz_g4_no_deploy_boards() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Guard G4: projects are not published' USING ERRCODE = 'check_violation';
END;
$$;
CREATE TRIGGER pz_g4_no_deploy_boards BEFORE INSERT ON deploy_boards
    FOR EACH STATEMENT EXECUTE FUNCTION pz_g4_no_deploy_boards();

-- down:
DROP TRIGGER IF EXISTS pz_g4_no_deploy_boards ON deploy_boards;
DROP FUNCTION IF EXISTS pz_g4_no_deploy_boards();
