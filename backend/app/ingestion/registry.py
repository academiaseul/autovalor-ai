from app.ingestion.connectors.demo_synthetic import DemoSyntheticConnector

SCHEDULED = {code: (lambda c=code: DemoSyntheticConnector(c)) for code in ("demo_a", "demo_b", "demo_c")}


def get(code: str):
    if code not in SCHEDULED:
        raise KeyError(f"no scheduled connector '{code}'")
    return SCHEDULED[code]()
