"""Synthetic HA sensor tests. No network or account required."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.cults3d import sensor
from custom_components.cults3d.coordinator import Cults3DCoordinator


SALES = ("total_sales_amount", "total_sales_count", "monthly_sales_amount", "monthly_sales_count")


@pytest.mark.parametrize("failure", [
    {"errors": [{"message": "temporarily unavailable"}]},
    {"data": {"myself": None}},
    {"data": {"myself": {"salesBatch": {}}}},
])
def test_sales_availability_is_independent_and_recovers(failure):
    async def run():
        # Substitute only the network boundary and bypass client construction.
        coordinator = object.__new__(Cults3DCoordinator)
        coordinator._username = "sample"
        coordinator.config_entry = SimpleNamespace(options={})
        coordinator.last_update_success = True

        async def refresh(sales):
            coordinator._async_execute_query = AsyncMock(side_effect=[
                {"data": {"user": {"nick": "sample", "followersCount": 5}}},
                {"data": {"user": {"latestCreation": []}}},
                sales,
            ])
            coordinator.data = await coordinator._async_update_data()

        await refresh(failure)
        entities = []
        entry = SimpleNamespace(entry_id="sample", runtime_data=coordinator)
        await sensor.async_setup_entry(None, entry, entities.extend)
        by_key = {entity.entity_description.key: entity for entity in entities}
        assert by_key["followers"].available
        assert by_key["followers"].native_value == 5
        for key in SALES:
            assert not by_key[key].available
            assert by_key[key].native_value is None

        await refresh({"data": {"myself": {"salesBatch": {"total": 0, "results": []}}}})
        for key in SALES:
            assert by_key[key].available
            assert by_key[key].native_value == 0

        await refresh({"data": {"myself": {"salesBatch": {
            "total": 201, "results": [{"income": {"value": "2.25"}}],
        }}}})
        assert by_key["total_sales_count"].native_value == 201
        assert by_key["total_sales_amount"].native_value == 2.25
        coordinator.last_update_success = False
        assert all(not entity.available for entity in entities)

    asyncio.run(run())
