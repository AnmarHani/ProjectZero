-- Nobody sees a project without being a member: Plane shows a public project (network 2) to the whole workspace.
ALTER TABLE projects ADD CONSTRAINT od_g2_secret CHECK (network = 0);

-- down:
ALTER TABLE projects DROP CONSTRAINT IF EXISTS od_g2_secret;
