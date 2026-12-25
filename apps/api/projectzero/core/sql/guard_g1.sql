-- Nobody is an admin of the workspace: Plane shows an admin every project and lets them into each one.
ALTER TABLE workspace_members ADD CONSTRAINT pz_g1_no_admin CHECK (role < 20);

-- down:
ALTER TABLE workspace_members DROP CONSTRAINT IF EXISTS pz_g1_no_admin;
