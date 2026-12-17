-- Nobody is an admin of the workspace: Plane shows an admin every project and lets them into each one.
ALTER TABLE workspace_members ADD CONSTRAINT od_g1_no_admin CHECK (role < 20);

-- down:
ALTER TABLE workspace_members DROP CONSTRAINT IF EXISTS od_g1_no_admin;
