"""Static guard: every tenant-scoped table in the migration must have forced RLS."""
import re
from pathlib import Path

SRC = Path(__file__).parent.parent.joinpath("alembic/versions/0001_foundation.py").read_text()


def test_all_tenant_id_tables_have_rls():
    created = re.findall(r"CREATE TABLE (\w+) \((.*?)\);", SRC, re.S)
    tenant_tables = {n for n, body in created if "tenant_id" in body}
    listed = set(re.search(r"TENANT_TABLES = \[(.*?)\]", SRC).group(1).replace('"', "").replace(" ", "").split(","))
    assert tenant_tables == listed
    assert "FORCE ROW LEVEL SECURITY" in SRC
