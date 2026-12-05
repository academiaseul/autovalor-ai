"""python -m app.cli migrate | ingest <source> [--cursor N] | ingest-all | days N | value | dq | dealer-csv <file> <dealer>"""
import argparse
import json
import logging

from app import pipeline
from app.core.db import connect, reset_pool
from app.core.migrate import migrate
from app.ingestion.connectors.dealer_csv import DealerCsvConnector
from app.valuation import service


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format='{"level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')
    p = argparse.ArgumentParser(prog="autovalor")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate")
    i = sub.add_parser("ingest"); i.add_argument("source"); i.add_argument("--cursor")
    sub.add_parser("ingest-all")
    d = sub.add_parser("days", help="simulate N more days on all demo sources"); d.add_argument("n", type=int)
    sub.add_parser("value")
    sub.add_parser("dq")
    c = sub.add_parser("dealer-csv"); c.add_argument("file"); c.add_argument("dealer")
    a = p.parse_args(argv)
    if a.cmd == "migrate":
        with connect() as conn:
            print(json.dumps(migrate(conn)))
    elif a.cmd == "ingest":
        print(json.dumps(pipeline.run_source(a.source, a.cursor), default=str))
    elif a.cmd in ("ingest-all", "days"):
        for _ in range(getattr(a, "n", 1)):
            for s in ("demo_a", "demo_b", "demo_c"):
                print(json.dumps(pipeline.run_source(s), default=str))
    elif a.cmd == "value":
        with connect() as conn:
            print(json.dumps(service.recompute(conn))); conn.commit()
    elif a.cmd == "dq":
        print(json.dumps(pipeline.run_quality(), indent=1))
    elif a.cmd == "dealer-csv":
        text = open(a.file, encoding="utf-8").read()
        print(json.dumps(pipeline.run_source("dealer_csv", connector=DealerCsvConnector(text, a.dealer)), default=str))


if __name__ == "__main__":
    try:
        main()
    finally:
        reset_pool()
