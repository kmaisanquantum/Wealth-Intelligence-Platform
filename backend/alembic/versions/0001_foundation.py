"""Foundation: tenants, users, memberships, accounts, journals, audit log, RLS.

Reviewed as non-destructive: creates new objects only.
Application role must NOT own tables and must NOT have BYPASSRLS.
"""
from alembic import op

revision = "0001"
down_revision = None

TENANT_TABLES = ["organisation_memberships", "accounts", "journal_entries", "journal_lines", "audit_logs"]


def upgrade():
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')
    op.execute("""
    CREATE TABLE tenants (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      name text NOT NULL, country text NOT NULL, base_currency char(3) NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now());
    CREATE TABLE users (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      idp_subject text NOT NULL UNIQUE, email text,
      created_at timestamptz NOT NULL DEFAULT now());
    CREATE TABLE organisation_memberships (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id uuid NOT NULL REFERENCES tenants(id),
      user_id uuid NOT NULL REFERENCES users(id),
      roles text[] NOT NULL DEFAULT '{}',
      created_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE (tenant_id, user_id));
    CREATE TABLE accounts (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id uuid NOT NULL REFERENCES tenants(id),
      code text NOT NULL, name text NOT NULL, type text NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE (tenant_id, code));
    CREATE TABLE journal_entries (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id uuid NOT NULL REFERENCES tenants(id),
      base_currency char(3) NOT NULL,
      status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','posted')),
      reversal_of uuid REFERENCES journal_entries(id),
      posted_by uuid REFERENCES users(id), posted_at timestamptz,
      created_at timestamptz NOT NULL DEFAULT now());
    CREATE TABLE journal_lines (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id uuid NOT NULL REFERENCES tenants(id),
      entry_id uuid NOT NULL REFERENCES journal_entries(id),
      account_id uuid NOT NULL REFERENCES accounts(id),
      currency char(3) NOT NULL,
      debit numeric(24,6) NOT NULL DEFAULT 0 CHECK (debit >= 0),
      credit numeric(24,6) NOT NULL DEFAULT 0 CHECK (credit >= 0),
      fx_rate numeric(24,10) NOT NULL DEFAULT 1 CHECK (fx_rate > 0),
      CHECK ((debit > 0) <> (credit > 0)));
    CREATE TABLE audit_logs (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id uuid NOT NULL REFERENCES tenants(id),
      actor_id uuid, action text NOT NULL, entity text, entity_id uuid, detail jsonb,
      created_at timestamptz NOT NULL DEFAULT now());
    CREATE INDEX ON journal_lines (tenant_id, entry_id);
    CREATE INDEX ON journal_entries (tenant_id, status);
    CREATE INDEX ON audit_logs (tenant_id, created_at);
    """)
    for t in TENANT_TABLES:
        op.execute(f"""
        ALTER TABLE {t} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {t} FORCE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation ON {t}
          USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
          WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid);
        """)
    # Posted journals are immutable at the database level too.
    op.execute("""
    CREATE FUNCTION forbid_posted_change() RETURNS trigger AS $$
    BEGIN
      IF TG_TABLE_NAME = 'journal_entries' AND OLD.status = 'posted' THEN
        RAISE EXCEPTION 'posted journals are immutable; use a reversing entry';
      ELSIF TG_TABLE_NAME = 'journal_lines' AND
        (SELECT status FROM journal_entries WHERE id = OLD.entry_id) = 'posted' THEN
        RAISE EXCEPTION 'lines of posted journals are immutable';
      END IF;
      RETURN COALESCE(NEW, OLD);
    END $$ LANGUAGE plpgsql;
    CREATE TRIGGER entries_immutable BEFORE UPDATE OR DELETE ON journal_entries
      FOR EACH ROW EXECUTE FUNCTION forbid_posted_change();
    CREATE TRIGGER lines_immutable BEFORE UPDATE OR DELETE ON journal_lines
      FOR EACH ROW EXECUTE FUNCTION forbid_posted_change();
    -- audit log is append-only
    CREATE FUNCTION forbid_audit_change() RETURNS trigger AS $$
    BEGIN RAISE EXCEPTION 'audit_logs is append-only'; END $$ LANGUAGE plpgsql;
    CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE ON audit_logs
      FOR EACH ROW EXECUTE FUNCTION forbid_audit_change();
    """)


def downgrade():
    raise RuntimeError("Destructive downgrade requires manual review")
