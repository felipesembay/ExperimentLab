-- Run once per cluster as a role administrator before `alembic upgrade head`.
-- No login or password is created. Grant membership to a dedicated runtime LOGIN
-- separately; the migration/owner login must never be used by the API or worker.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'experimentlab_app') THEN
        CREATE ROLE experimentlab_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOREPLICATION NOBYPASSRLS;
    END IF;
    IF EXISTS (
        SELECT FROM pg_roles WHERE rolname = 'experimentlab_app'
          AND (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication
               OR rolbypassrls)
    ) OR EXISTS (
        SELECT FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.member
        WHERE r.rolname = 'experimentlab_app'
    ) THEN
        RAISE EXCEPTION 'experimentlab_app must be a restricted NOLOGIN role without memberships';
    END IF;
END
$$;
