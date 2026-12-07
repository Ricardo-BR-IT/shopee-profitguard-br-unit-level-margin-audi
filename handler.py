import json
import hmac
import hashlib
import re
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime
from urllib.parse import urlparse

# Constants for Shopee BR Marketplace
COMMISSION_RATE = Decimal("0.14")
FSS_RATE = Decimal("0.06")
TAX_FIXED = Decimal("3.00")
CURRENCY_PRECISION = Decimal("0.01")

def _round(val: Decimal) -> Decimal:
    return val.quantize(CURRENCY_PRECISION, rounding=ROUND_HALF_UP)

def calculate_unit_margin(price: float, cogs: float, fss: bool, ads: float, fixed_tax: float) -> dict:
    """Calculates net margin waterfall for Shopee BR unit-level analysis."""
    p = Decimal(str(price))
    c = Decimal(str(cogs))
    a = Decimal(str(ads))
    t = Decimal(str(fixed_tax))
    
    comm = p * COMMISSION_RATE
    fss_fee = (p * FSS_RATE) if fss else Decimal("0.00")
    total_deductions = comm + fss_fee + t + a
    net_profit = p - c - total_deductions
    margin_pct = (net_profit / p) * 100 if p > 0 else Decimal("0")
    
    return {
        "gross_revenue": float(_round(p)),
        "cogs": float(_round(c)),
        "marketplace_fees": float(_round(comm + fss_fee)),
        "fixed_tax": float(_round(t)),
        "ads_spend": float(_round(a)),
        "net_profit": float(_round(net_profit)),
        "margin_percentage": float(_round(margin_pct)),
        "is_profitable": net_profit > 0,
        "timestamp": datetime.utcnow().isoformat()
    }

def execute_action(action: str, payload: dict, tenant_ctx: dict) -> dict:
    """Executes core financial reconciliation and margin auditing logic."""
    if action == "calculate_net_margin_per_sku":
        return calculate_unit_margin(
            payload.get("sale_price_brl", 0),
            payload.get("cost_of_goods_sold", 0),
            payload.get("is_fss_enabled", False),
            payload.get("ads_spend_allocation", 0),
            payload.get("fixed_tax_per_item", 3.0)
        )
    
    elif action == "sync_order_financials":
        # Mocking API sync structure for Shopee Open Platform
        token = tenant_ctx.get("access_token")
        return {
            "status": "synced" if token else "offline_mode",
            "order_sn": payload.get("order_sn"),
            "sync_time": datetime.utcnow().isoformat(),
            "provider": "shopee_br_api"
        }
        
    elif action == "reconcile_payout_variance":
        expected = Decimal(str(payload.get("expected_payout", 0)))
        actual = Decimal(str(payload.get("actual_payout", 0)))
        variance = actual - expected
        return {
            "variance": float(_round(variance)),
            "reconciled": abs(variance) < 0.05,
            "status": "balanced" if abs(variance) < 0.05 else "discrepancy_detected"
        }
    
    raise ValueError(f"Unsupported action: {action}")

def handle_webhook(event_type: str, payload: dict, tenant_ctx: dict) -> dict:
    """Classifies and processes Shopee incoming webhooks."""
    valid_events = ["order.paid", "order.created", "invoice.payment_failed"]
    if event_type not in valid_events:
        return {"handled": False, "reason": "unsupported_event"}
    
    # Deterministic logic for event processing
    result = {
        "handled": True,
        "event_type": event_type,
        "processed_at": datetime.utcnow().isoformat(),
        "action_output": {}
    }
    
    if event_type == "order.paid":
        result["action_output"] = execute_action("sync_order_financials", payload, tenant_ctx)
    
    return result

def verify_shopee_signature(payload_str: str, signature: str, secret: str) -> bool:
    """Verifies HMAC-SHA256 signature for Shopee webhook security."""
    expected = hmac.new(secret.encode(), payload_str.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)

# Default Sample Payload Execution
if __name__ == "__main__":
    sample_payload = {
        "order_sn": "240512ABC12345", 
        "item_id": 987654321, 
        "sale_price_brl": 150.0, 
        "cost_of_goods_sold": 85.0, 
        "is_fss_enabled": True, 
        "ads_spend_allocation": 12.5, 
        "fixed_tax_per_item": 3.0
    }
    print(json.dumps(execute_action("calculate_net_margin_per_sku", sample_payload, {}), indent=2))