def test_water_budget_endpoint(client):
    """Verify that /api/v1/reports/water-budget returns all required fields and items."""
    res = client.get("/api/v1/reports/water-budget?financial_year=2024-2025")
    assert res.status_code == 200
    data = res.json()
    assert "panchayat_name" in data
    assert "financial_year" in data
    assert "total_annual_demand_ml" in data
    assert "total_annual_supply_ml" in data
    assert "net_surplus_deficit_ml" in data
    assert "is_balanced" in data
    assert "items" in data
    assert len(data["items"]) > 0

    # Verify both demand and supply types exist in items
    demand_items = [i for i in data["items"] if i["demand_supply_type"] == "demand"]
    supply_items = [i for i in data["items"] if i["demand_supply_type"] == "supply"]
    assert len(demand_items) > 0
    assert len(supply_items) > 0

    for item in data["items"]:
        assert "category" in item
        assert "quantity_million_litres" in item
        assert "percentage" in item
        assert "remarks" in item
