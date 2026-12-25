-- Nobody sees a project without being a member: Plane shows a public project (network 2) to the whole workspace.
ALTER TABLE projects ADD CONSTRAINT pz_g2_secret CHECK (network = 0);

-- down:
ALTER TABLE projects DROP CONSTRAINT IF EXISTS pz_g2_secret;
