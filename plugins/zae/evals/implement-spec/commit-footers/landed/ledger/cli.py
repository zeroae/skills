"""ledger: a small bookkeeping command line."""
import argparse

from ledger import entries, importer, report


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ledger")
    sub = parser.add_subparsers(dest="cmd", required=True)
    rep = sub.add_parser("report", help="monthly totals")
    rep.add_argument("file")
    rep.add_argument("--json", action="store_true", help="print JSON, keyed by month as YYYY-MM")
    rep.add_argument("--year", type=int, metavar="YYYY", help="count only this year's entries")
    imp = sub.add_parser("import", help="convert a bank export into a ledger file")
    imp.add_argument("bank_file")
    imp.add_argument("out_file")
    args = parser.parse_args(argv)
    if args.cmd == "report":
        totals = report.monthly_totals(entries.read(args.file), args.year)
        print(report.render_json(totals) if args.json else report.render_text(totals))
    else:
        importer.convert(args.bank_file, args.out_file)
    return 0
