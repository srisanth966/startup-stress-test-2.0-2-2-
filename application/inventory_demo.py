import json
from pathlib import Path

from ollama_research import supported_report


def inventory_demo():
    sources = json.loads((Path(__file__).resolve().parents[1] / "data" / "inventory_research_sample.json").read_text(encoding="utf-8"))
    report = {
        "customer_hypothesis": "Independent retailers may value simple stock alerts and GST invoicing in one subscription.",
        "open_question": "Which tool do retailers use now, and what would make them change?",
        "competitors": [
            {
                "name": "Vyapar", "product": "GST billing and inventory", "customer": "Small businesses",
                "market": "India", "features": "Stock inventory and tax reports", "source_id": 1,
                "quote": "Manage full stock inventory. Generate critical business and tax reports.",
                "price_source_id": 0, "price_quote": "", "price_unit": "",
            },
            {
                "name": "Zoho Inventory", "product": "Standard", "customer": "Businesses managing stock and orders",
                "market": "India", "features": "Backordering and customer portal", "source_id": 2,
                "quote": "Backordering. Customer portal.", "price_source_id": 2,
                "price_quote": "₹999 per organization / month billed annually",
                "price_unit": "Per organization per month, billed annually",
            },
            {
                "name": "myBillBook", "product": "Diamond", "customer": "Small businesses", "market": "India",
                "features": "Inventory management and invoicing", "source_id": 3,
                "quote": "Includes inventory management and unlimited invoices.", "price_source_id": 3,
                "price_quote": "₹349 /month. Billed monthly.", "price_unit": "Per month, billed monthly",
            },
        ],
        "stress_test": {
            "competitor": "myBillBook", "move": "Price cut or discount", "source_id": 3,
            "quote": "Includes inventory management and unlimited invoices.",
            "rationale": "The plans overlap on inventory and invoicing. Test how a hypothetical rival promotion could pressure sales.",
        },
    }
    return supported_report(report, dict(enumerate(sources, 1)))
