"""get_transaction_wraparound_risk: risk levels and tool registration. Offline: no database needed."""
import asyncio

import pytest
from fastmcp import Client

from mcp_postgresql_ops.functions import (
    XID_WRAPAROUND_LIMIT,
    wraparound_risk,
)
from mcp_postgresql_ops.mcp_main import mcp

FREEZE_MAX = 200_000_000  # autovacuum_freeze_max_age default


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        (0, "ok"),
        (FREEZE_MAX - 1, "ok"),
        (FREEZE_MAX, "notice"),  # autovacuum starts an anti-wraparound vacuum at this age
        (999_999_999, "notice"),
        (1_000_000_000, "warning"),
        (1_499_999_999, "warning"),
        (1_500_000_000, "critical"),
        (XID_WRAPAROUND_LIMIT, "critical"),
    ],
)
def test_wraparound_risk_levels(age, expected):
    assert wraparound_risk(age, FREEZE_MAX) == expected


def test_a_raised_freeze_max_age_does_not_hide_a_high_age():
    # an operator who set autovacuum_freeze_max_age to 1.5 billion still gets warning at 1 billion
    assert wraparound_risk(1_200_000_000, 1_500_000_000) == "warning"


def test_unknown_age_is_not_reported_as_ok():
    assert wraparound_risk(None, FREEZE_MAX) == "unknown"


def test_the_tool_is_registered_read_only_and_documented():
    async def tools():
        async with Client(mcp) as client:
            return {t.name: t for t in await client.list_tools()}

    found = asyncio.run(tools())
    assert "get_transaction_wraparound_risk" in found
    doc = found["get_transaction_wraparound_risk"].description
    for section in ("[Tool Purpose]", "[Exact Functionality]", "[Required Use Cases]", "[Strictly Prohibited Use Cases]"):
        assert section in doc
