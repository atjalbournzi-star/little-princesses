-- tests/migration_gate/pg15_bootstrap.sql
-- Ephemeral PostgreSQL 15 Bootstrap: Supabase Role Mocks Only
-- Extensions, 10 base tables, and 22 additive columns now live in schema_postgresql.sql (62 tables).
-- Strictly <= 220 lines | Runs ONLY against isolated local PG15 CI container

DO $$
DECLARE r TEXT;
BEGIN
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated', 'service_role'] LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('CREATE ROLE %I NOLOGIN', r);
        END IF;
    END LOOP;
END $$;
