import pytest
from handler import execute_action, handle_webhook

def test_calculate_net_margin_sample_payload():
    """Test the provided sample payload for margin calculation."""
    payload = {
        "sale_price_brl": 150.0,
        "cost_of_goods_sold": 85.0,
        "is_fss_enabled": True,
        "ads_spend_allocation": 12.5,
        "fixed_tax_per_item": 3.0
    }
    result = execute_action("calculate_net_margin_per_sku", payload, {})
    
    # Commission (150 * 0.14 = 21.0) + FSS (150 * 0.06 = 9.0) + Tax (3.0) + Ads (12.5) = 45.5
    # Net Profit = 150 - 85 - 45.5 = 19.5
    # Margin = 19.5 / 150 = 0.13 (13%)
    assert result["gross_revenue"] == 150.0
    assert result["marketplace_fees"] == 30.0
    assert result["net_profit"] == 19.5
    assert result["margin_percentage"] == 13.0
    assert result["is_profitable"] is True

def test_sync_order_financials_actions():
    """Test sync_order_financials with and without tenant context."""
    payload = {"order_sn": "240512ABC12345"}
    
    # Case: Offline mode
    res_offline = execute_action("sync_order_financials", payload, {})
    assert res_offline["status"] == "offline_mode"
    
    # Case: Synced mode
    res_synced = execute_action("sync_order_financials", payload, {"access_token": "secret_123"})
    assert res_synced["status"] == "synced"
    assert res_synced["order_sn"] == "240512ABC12345"

def test_reconcile_payout_variance_edge_cases():
    """Test reconciliation logic for balanced and discrepant payouts."""
    # Balanced case
    res_bal = execute_action("reconcile_payout_variance", {"expected_payout": 100.0, "actual_payout": 100.04}, {})
    assert res_bal["reconciled"] is True
    assert res_bal["status"] == "balanced"
    
    # Discrepancy case
    res_disc = execute_action("reconcile_payout_variance", {"expected_payout": 100.0, "actual_payout": 100.06}, {})
    assert res_disc["reconciled"] is False
    assert res_disc["status"] == "discrepancy_detected"
    assert res_disc["variance"] == 0.06

def test_handle_webhook_logic():
    """Test webhook classification and routing."""
    # Valid event
    res = handle_webhook("order.paid", {"order_sn": "123"}, {"access_token": "abc"})
    assert res["handled"] is True
    assert res["event_type"] == "order.paid"
    assert res["action_output"]["status"] == "synced"
    
    # Invalid event
    res_invalid = handle_webhook("order.cancelled", {}, {})
    assert res_invalid["handled"] is False
    assert res_invalid["reason"] == "unsupported_event"

def test_boundary_and_zero_resilience():
    """Test resilience against zero values and invalid actions."""
    # Zero price margin calculation
    res = execute_action("calculate_net_margin_per_sku", {"sale_price_brl": 0}, {})
    assert res["margin_percentage"] == 0.0
    assert res["is_profitable"] is False
    
    # Unsupported action
    with pytest.raises(ValueError, match="Unsupported action"):
        execute_action("delete_database", {}, {})

def test_precision_rounding():
    """Ensure financial calculations handle floating point precision correctly."""
    # 10.005 should round to 10.01
    payload = {
        "sale_price_brl": 10.005,
        "cost_of_goods_sold": 0,
        "is_fss_enabled": False,
        "ads_spend_allocation": 0,
        "fixed_tax_per_item": 0
    }
    result = execute_action("calculate_net_margin_per_sku", payload, {})
    assert result["gross_revenue"] == 10.01
    assert result["marketplace_fees"] == 1.40 # 10.01 * 0.14 = 1.4014 -> 1.40