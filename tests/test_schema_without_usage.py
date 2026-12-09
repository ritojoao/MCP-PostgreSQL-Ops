"""A schema the connected role cannot USE must not break whole-database tools.

Needs a live PostgreSQL on the ports in conftest.PG_VERSIONS; versions that are
not listening are skipped.
"""
import asyncpg
import pytest

import mcp_postgresql_ops.functions as fn
import mcp_postgresql_ops.mcp_main as _mcp_main
from tests.conftest import PG_DB, PG_HOST, PG_PASSWORD, PG_USER

pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("docker_compose_pg")]

ROLE = "usage_probe"


def _fn(name: str):
    tool = getattr(_mcp_main, name)
    return getattr(tool, "fn", tool)


@pytest.fixture
async def limited_role(setup_env):
    """Admin creates a schema the new role has no USAGE on, then the tools run as that role."""
    _, port = setup_env
    admin = await asyncpg.connect(
        host=PG_HOST, port=port, user=PG_USER, password=PG_PASSWORD, database=PG_DB
    )
    try:
        await admin.execute(f"DROP ROLE IF EXISTS {ROLE}")
        await admin.execute("DROP SCHEMA IF EXISTS \"no usage s\" CASCADE")
        await admin.execute("DROP TABLE IF EXISTS public.usage_probe_visible")
        await admin.execute(f"CREATE ROLE {ROLE} LOGIN PASSWORD 'probe'")
        await admin.execute("CREATE SCHEMA \"no usage s\"")
        await admin.execute("CREATE TABLE \"no usage s\".hidden (id int primary key)")
        await admin.execute("CREATE TABLE public.usage_probe_visible (id int primary key)")
        await admin.execute(f"GRANT CONNECT ON DATABASE {PG_DB} TO {ROLE}")
        await admin.execute(f"GRANT USAGE ON SCHEMA public TO {ROLE}")
        await admin.execute("INSERT INTO public.usage_probe_visible VALUES (1)")
        await admin.execute("DELETE FROM public.usage_probe_visible")
        saved = dict(fn.POSTGRES_CONFIG)
        fn.POSTGRES_CONFIG.update(user=ROLE, password="probe")
        try:
            yield
        finally:
            fn.POSTGRES_CONFIG.clear()
            fn.POSTGRES_CONFIG.update(saved)
    finally:
        await admin.execute("DROP TABLE IF EXISTS public.usage_probe_visible")
        await admin.execute("DROP SCHEMA IF EXISTS \"no usage s\" CASCADE")
        await admin.execute(f"REVOKE ALL ON DATABASE {PG_DB} FROM {ROLE}")
        await admin.execute(f"REVOKE ALL ON SCHEMA public FROM {ROLE}")
        await admin.execute(f"DROP ROLE IF EXISTS {ROLE}")
        await admin.close()


CASES = [
    ("get_table_list", {}),
    ("get_database_schema_info", {"database_name": PG_DB}),
    ("get_database_bloat_overview", {}),
    ("get_autovacuum_status", {}),
    ("get_autovacuum_activity", {}),
    ("get_vacuum_effectiveness_analysis", {}),
    ("get_table_bloat_analysis", {}),
    ("get_table_size_info", {"schema_name": "public"}),
    ("get_table_relationships", {"database_name": PG_DB, "table_name": "usage_probe_visible"}),
]


@pytest.mark.parametrize("tool,kwargs", CASES, ids=[c[0] for c in CASES])
async def test_tool_skips_schema_without_usage(limited_role, tool, kwargs):
    out = await _fn(tool)(**kwargs)
    assert "permission denied" not in out, out[:300]
    # the schema name may still be listed (get_database_schema_info), its tables must not
    assert "hidden" not in out


async def test_table_list_keeps_accessible_tables(limited_role):
    out = await _fn("get_table_list")()
    assert "usage_probe_visible" in out
