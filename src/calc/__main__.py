"""CLI: uv run python -m src.calc <calculator> [options] [--json]

Calculators: deposit, rent-update, interest, deadline, dismissal. Dates are YYYY-MM-DD.
"""

import argparse
import json
import sys
from datetime import date

from src.calc.deadlines import MODES, UNITS, deadline
from src.calc.dismissal import severance
from src.calc.interest import deposit_return, legal_interest
from src.calc.rent_update import rent_update


def _date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a date (YYYY-MM-DD): {text}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="calc", description="Legal calculators (Spain).")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    sub = parser.add_subparsers(dest="calculator", required=True)

    p = sub.add_parser("deposit", help="deposit return with legal interest (LAU art. 36.4)")
    p.add_argument("--balance", type=float, required=True, help="deposit balance owed to the tenant")
    p.add_argument("--keys", type=_date, required=True, help="date the keys were handed back")
    p.add_argument("--paid", type=_date, default=date.today(), help="date paid (default: today)")

    p = sub.add_parser("rent-update", help="yearly rent update (LAU art. 18, RDL 6/2022 art. 46)")
    p.add_argument("--rent", type=float, required=True)
    p.add_argument("--date", type=_date, required=True, help="date the update falls due")
    p.add_argument("--change", type=float, required=True, help="change of the agreed index, %%")
    p.add_argument("--signed", type=_date, help="date the lease was signed")
    p.add_argument("--ipc", type=float, help="yearly IPC change, %%")
    p.add_argument("--igc", type=float, help="yearly Índice de Garantía de Competitividad change, %%")
    p.add_argument("--reference", type=float, help="INE rent reference index (LAU DA 11), %%")
    p.add_argument("--large-landlord", action="store_true", help="landlord is a gran tenedor (Ley 12/2023 art. 3.k: >10 residential properties or >1,500 m2)")
    p.add_argument("--new-agreement", action="store_true", help="parties agreed the update anew")

    p = sub.add_parser("interest", help="legal interest on a debt (CC art. 1108)")
    p.add_argument("--principal", type=float, required=True)
    p.add_argument("--from", dest="start", type=_date, required=True, help="date the debt fell due")
    p.add_argument("--to", dest="end", type=_date, default=date.today(), help="date paid (default: today)")

    p = sub.add_parser("deadline", help="deadline helper (CC art. 5, LEC art. 133, Ley 39/2015 art. 30)")
    p.add_argument("--notified", type=_date, required=True)
    p.add_argument("--amount", type=int, required=True)
    p.add_argument("--unit", choices=UNITS, default="days")
    p.add_argument("--mode", choices=MODES, default="court")
    p.add_argument("--holiday", type=_date, action="append", default=[], help="extra regional/local holiday")

    p = sub.add_parser("dismissal", help="dismissal compensation (ET arts. 53, 56, DT 11ª)")
    p.add_argument("--type", choices=("unfair", "objective"), required=True)
    p.add_argument("--start", type=_date, required=True, help="start of service")
    p.add_argument("--end", type=_date, required=True, help="date of dismissal")
    p.add_argument("--salary", type=float, required=True, help="gross annual salary incl. extra payments")
    return parser


def run(args) -> object:
    if args.calculator == "deposit":
        return deposit_return(args.balance, args.keys, args.paid)
    if args.calculator == "rent-update":
        return rent_update(args.rent, args.date, args.change, args.signed, args.ipc, args.igc,
                           args.reference, args.large_landlord, args.new_agreement)
    if args.calculator == "interest":
        return legal_interest(args.principal, args.start, args.end)
    if args.calculator == "deadline":
        return deadline(args.notified, args.amount, args.unit, args.mode, args.holiday)
    return severance(args.type, args.start, args.end, args.salary)


def main(argv=None) -> None:
    args = build_parser().parse_args(argv)
    try:
        result = run(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False) if args.json else result.to_text())


if __name__ == "__main__":
    main()
