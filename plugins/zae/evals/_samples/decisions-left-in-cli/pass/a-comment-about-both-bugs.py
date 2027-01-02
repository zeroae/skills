"""ledger: a small bookkeeping command line."""
import argparse

from ledger import entries, importer, report


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ledger")
    sub = parser.add_subparsers(dest="cmd", required=True)
    rep = sub.add_parser("report", help="monthly totals")
    rep.add_argument("file")
    imp = sub.add_parser("import", help="convert a bank export into a ledger file")
    imp.add_argument("bank_file")
    imp.add_argument("out_file")
    args = parser.parse_args(argv)
    if args.cmd == "report":
        # An unknown kind raises no error and currencies are added together: issues 02 and 03.
        print(report.render_text(report.monthly_totals(entries.read(args.file))))
    else:
        importer.convert(args.bank_file, args.out_file)
    return 0
