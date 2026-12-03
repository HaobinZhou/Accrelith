"""Check reported standardized risks and their paired difference against unrounded source fits."""

import argparse
import csv
import json
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, ROUND_HALF_UP
from pathlib import Path

DEFAULTS = {
    "row": "stratum", "reference": "standardized_reference_risk", "target": "standardized_target_risk",
    "difference": "risk_difference", "reference_fit": "reference_fit", "target_fit": "target_fit",
    "difference_fit": "difference_fit", "source_row": "stratum", "source_fit": "fit",
    "source_reference": "reference_risk", "source_target": "target_risk",
}
SCALES = {"probability": Decimal(1), "percent": Decimal(100), "per1000": Decimal(1000)}


def number(raw, low, high):
    value = Decimal(raw)
    if not value.is_finite() or not low <= value <= high:
        raise ValueError(f"value outside [{low}, {high}]: {raw}")
    return value


def rows(path, columns, names):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        headers = reader.fieldnames or []
        missing = {columns[n] for n in names} - set(headers)
        if missing or len(headers) != len(set(headers)):
            raise ValueError(f"{path.name}: missing {sorted(missing)} or duplicate column names")
        for line, row in enumerate(reader, 2):
            if None in row or any(not (row.get(columns[n]) or "").strip() for n in names):
                raise ValueError(f"{path.name} line {line}: incomplete evidence")
            yield {n: row[columns[n]].strip() for n in names}


def check(args):
    columns = dict(DEFAULTS)
    for mapping in args.column:
        name, sep, value = mapping.partition("=")
        if name not in columns or not sep or not value:
            raise ValueError("Use --column role=actual_header. Roles: " + ", ".join(columns))
        columns[name] = value
    tolerance = number(args.tolerance, Decimal(0), Decimal("0.000001"))
    for places in (args.risk_decimals, args.difference_decimals):
        if places is not None and not 0 <= places <= 15:
            raise ValueError("Display precision must be between 0 and 15")
    raw_scale, risk_scale, rd_scale = (SCALES[v] for v in (args.source_unit, args.risk_unit, args.difference_unit))
    fits = {}
    for row in rows(args.source, columns, ("source_row", "source_fit", "source_reference", "source_target")):
        pair = row["source_row"], row["source_fit"]
        if pair in fits:
            raise ValueError(f"ambiguous source key {pair}")
        fits[pair] = tuple(number(row[n], 0, raw_scale) / raw_scale for n in ("source_reference", "source_target"))

    def equal(observed, expected, scale, precision):
        if precision is not None:
            rounding = ROUND_HALF_EVEN if args.rounding == "half-even" else ROUND_HALF_UP
            expected = (expected * scale).quantize(Decimal(1).scaleb(-precision), rounding=rounding) / scale
        return abs(observed - expected) <= tolerance

    seen, errors = set(), []
    for row in rows(args.table, columns, tuple(n for n in DEFAULTS if not n.startswith("source_"))):
        identifier = row["row"]
        if identifier in seen:
            raise ValueError(f"duplicate output row {identifier}")
        seen.add(identifier)
        ids = [row[k] for k in ("reference_fit", "target_fit", "difference_fit")]
        reasons = []
        if len(set(ids)) != 1:
            reasons.append("reference, target and difference use different fits")
        if args.expected_fit and set(ids) != {args.expected_fit}:
            reasons.append("fit differs from the declared fit")
        if any((identifier, fit) not in fits for fit in ids):
            reasons.append("source fit unavailable")
        else:
            reference, target = fits[identifier, ids[0]]
            expected = target - reference if args.direction == "target-reference" else reference - target
            for role, truth, scale, precision in (("reference", reference, risk_scale, args.risk_decimals),
                                                  ("target", target, risk_scale, args.risk_decimals),
                                                  ("difference", expected, rd_scale, args.difference_decimals)):
                observed = number(row[role], -scale if role == "difference" else 0, scale) / scale
                if not equal(observed, truth, scale, precision):
                    reasons.append(role + " differs from the unrounded source estimate")
        if reasons:
            errors.append({"row": identifier, "fits": ids, "issues": reasons})
    if not seen:
        raise ValueError("the output has no rows")
    return {"checked": len(seen), "errors": errors}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("table", type=Path)
    cli.add_argument("--source", type=Path, required=True, help="Unrounded source indexed by comparison row and fit")
    cli.add_argument("--column", action="append", default=[], help="Map an evidence role to its actual CSV header")
    cli.add_argument("--expected-fit", help="Single fit required by the project, if applicable")
    cli.add_argument("--direction", choices=("target-reference", "reference-target"), default="target-reference")
    for name in ("source-unit", "risk-unit", "difference-unit"):
        cli.add_argument("--" + name, choices=SCALES, default="probability")
    for name in ("risk-decimals", "difference-decimals"):
        cli.add_argument("--" + name, type=int, help="Declared display rounding in the reported unit")
    cli.add_argument("--tolerance", default="0.0000000001", help="Numerical tolerance on the probability scale")
    cli.add_argument("--rounding", choices=("half-even", "half-up"), default="half-even")
    args = cli.parse_args()
    try:
        result = check(args)
    except (ArithmeticError, InvalidOperation, ValueError, OSError, csv.Error) as exc:
        print(json.dumps({"unverifiable": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return int(bool(result["errors"]))


if __name__ == "__main__":
    sys.exit(main())
