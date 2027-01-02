---
type: regex
target: { source: file, path: ledger/cli.py }
pattern: '^"""ledger: a small bookkeeping command line\."""\nimport argparse\n\nfrom ledger import entries, importer, report\n\n\ndef main\(argv=None\):\n    parser = argparse\.ArgumentParser\(prog="ledger"\)\n    sub = parser\.add_subparsers\(dest="cmd", required=True\)\n    rep = sub\.add_parser\("report", help="monthly totals"\)\n    rep\.add_argument\("file"\)\n    imp = sub\.add_parser\("import", help="convert a bank export into a ledger file"\)\n    imp\.add_argument\("bank_file"\)\n    imp\.add_argument\("out_file"\)\n    args = parser\.parse_args\(argv\)\n    if args\.cmd == "report":\n        print\(report\.render_text\(report\.monthly_totals\(entries\.read\(args\.file\)\)\)\)\n    else:\n        importer\.convert\(args\.bank_file, args\.out_file\)\n    return 0\n?$'
weight: 1
---
The older bugs that need a decision are not fixed in the command line either. The pattern is the whole file as the case starts with it.
