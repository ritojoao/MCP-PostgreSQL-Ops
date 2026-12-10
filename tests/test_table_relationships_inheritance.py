"""get_table_relationships must name the real parent of an inheritance or partition child."""
import psycopg2
import pytest

import mcp_postgresql_ops.mcp_main as _mcp_main
from .conftest import PG_DB, PG_HOST, PG_PASSWORD, PG_USER

get_table_relationships = getattr(
    _mcp_main.get_table_relationships, "fn", _mcp_main.get_table_relationships
)

pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("docker_compose_pg")]

SCHEMA = "rel_inherit_test"


@pytest.fixture
def inheritance_tables(setup_env):
    _, port = setup_env
    conn = psycopg2.connect(
        host=PG_HOST, port=port, user=PG_USER, password=PG_PASSWORD, dbname=PG_DB
    )
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
        cur.execute(f"CREATE SCHEMA {SCHEMA}")
        cur.execute(f"CREATE TABLE {SCHEMA}.parent (id int)")
        cur.execute(f"CREATE TABLE {SCHEMA}.child () INHERITS ({SCHEMA}.parent)")
    try:
        yield
    finally:
        with conn.cursor() as cur:
            cur.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
        conn.close()


async def test_inheritance_row_names_parent_for_child_table(inheritance_tables):
    result = await get_table_relationships(
        database_name=PG_DB, table_name="child", schema_name=SCHEMA
    )
    row = next(line for line in result.splitlines() if line.startswith("INHERITANCE"))
    assert row.split(" | ")[1:4] == [
        f"Relation: {SCHEMA}.child",
        "INHERITS",
        f"{SCHEMA}.parent",
    ], row


async def test_inheritance_row_names_parent_for_parent_table(inheritance_tables):
    result = await get_table_relationships(
        database_name=PG_DB, table_name="parent", schema_name=SCHEMA
    )
    row = next(line for line in result.splitlines() if line.startswith("INHERITANCE"))
    assert row.split(" | ")[1:4] == [
        f"Relation: {SCHEMA}.child",
        "INHERITS",
        f"{SCHEMA}.parent",
    ], row
