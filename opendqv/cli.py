#!/usr/bin/env python3
"""
OpenDQV Core CLI — standalone command-line interface for data contract operations.

Usage:
    python -m opendqv.cli <command> [options]

Commands:
    init                           Initialise a contracts directory with a starter contract
    list                           List all contracts
    show <contract>                Show contract details
    validate <contract> <json>     Validate a JSON record against a contract
    validate-file <contract> <path>  Validate a CSV or Parquet file (no API server required)
    fork <src> <dst>               Fork a contract to a new name as a DRAFT (preserves comments)
    lint <contract>                Lint a contract YAML for logical errors
    export-gx <contract>           Export contract as GX expectation suite JSON
    import-gx <file>               Import GX suite JSON and save as YAML contract
    import-dbt <file>              Import dbt schema.yml and save as YAML contract(s)
    import-soda <file>             Import Soda Core checks YAML and save as YAML contract(s)
    import-csv <file>              Import CSV rules and save as YAML contract
    import-odcs <file>             Import ODCS v3.x contract (YAML/JSON) and save as OpenDQV contract
    export-odcs <contract>         Export contract as ODCS v3.1.0 YAML
    export-dbt <contract>          Export contract as dbt schema.yml
    generate <contract> <target>   Generate validation code (salesforce/js/snowflake/spark/bigquery)
    onboard                        Interactive setup wizard — first validation in 90 seconds
    submit-review <contract>       Submit a DRAFT contract for review (DRAFT → REVIEW)
    approve <contract>             Approve a REVIEW contract (REVIEW → ACTIVE)
    reject <contract>              Reject a REVIEW contract back to DRAFT
    token-generate <name>          Generate a Personal Access Token for API authentication
"""

import argparse
import json
import sys
from pathlib import Path

# Ensure the project root is on sys.path so core.* imports work
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

import sqlite3

from opendqv.core.contracts import ContractRegistry, _compute_entry_hash, check_contract_keys
from opendqv.core.rule_parser import ContractStatus
from opendqv.core.submission import refuse_if_problems
from opendqv.core.validator import validate_record, validate_batch, strict_schema_kwargs
from opendqv.core.code_generator import generate_code
from opendqv.core.importers.great_expectations import import_gx_suite, gx_suite_to_yaml, export_gx_suite
from opendqv.core.importers.soda import import_soda_checks, soda_checks_to_yaml
from opendqv.core.importers.csv_rules import import_csv_rules, csv_rules_to_yaml
from opendqv.core.importers.odcs import import_odcs, odcs_to_yaml, contract_to_odcs_yaml
from opendqv.core.importers.dbt import contract_to_dbt_yaml

import opendqv.config as _cfg
CONTRACTS_DIR = _cfg.CONTRACTS_DIR

import re as _re
_CONTRACT_NAME_RE = _re.compile(r'^[A-Za-z0-9_-]{1,100}$')

def _validate_contract_name(name: str) -> None:
    """Exit with error if contract name is unsafe (path traversal, invalid chars)."""
    if not _CONTRACT_NAME_RE.match(name):
        print(
            f"Error: Invalid contract name '{name}'. "
            "Names must contain only letters, digits, hyphens, and underscores (1–100 chars).",
            file=sys.stderr,
        )
        sys.exit(1)


def _prepare_import(name: str, yaml_content: str, registry: ContractRegistry) -> str:
    """Check and stamp an imported contract the way ``POST /import/*`` does (3.0.12).

    Every import lands DRAFT with ``source: import``, after the shared
    parse-point check and the submission refusals, so the review workflow runs
    before the contract can be used. An import never replaces a contract that
    is not a draft (nor one whose name differs only by case): forcing DRAFT
    alone would let an import silently demote an ACTIVE contract. Exits 1 on
    refusal, before anything is written.
    """
    import yaml as _yaml

    _validate_contract_name(name)
    doc = _yaml.safe_load(yaml_content)
    if not isinstance(doc, dict):
        print(f"Error: Import of '{name}' produced no contract document.", file=sys.stderr)
        sys.exit(1)
    try:
        check_contract_keys(doc)
        refuse_if_problems(doc)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    folded = name.casefold()
    for existing_name in list(registry._contracts.keys()):
        if existing_name.casefold() != folded:
            continue
        existing = registry.get(existing_name)
        if existing is None:
            continue
        if existing_name != name:
            print(
                f"Error: Contract name '{name}' differs only by case from the existing contract "
                f"'{existing_name}' and will not be written by import. Use a distinct name.",
                file=sys.stderr,
            )
            sys.exit(1)
        if existing.status != ContractStatus.DRAFT:
            print(
                f"Error: Contract '{name}' already exists with status '{existing.status.value}' "
                f"and will not be overwritten by import. Use --name to import under a different "
                f"name, or create a draft version of '{name}' first.",
                file=sys.stderr,
            )
            sys.exit(1)
    doc["source"] = "import"
    doc["status"] = "draft"
    return _yaml.dump(doc, default_flow_style=False, allow_unicode=True, sort_keys=False)


def get_registry() -> ContractRegistry:
    """Load the contract registry from the contracts/ directory."""
    return ContractRegistry(CONTRACTS_DIR)


# ── Starter contract template (embedded so pip installs work without repo) ──
_STARTER_CONTRACT_YAML = """\
# OpenDQV starter contract — validates basic customer records.
# Customise the rules below, then validate:
#   opendqv validate customer '{"name": "Alice", "email": "alice@example.com", "age": 30}'

name: customer
version: "1.0"
description: "Starter customer contract — edit rules to match your schema"
owner: "Data Team"
status: active

rules:
  - name: name_required
    field: name
    type: not_empty
    severity: error
    error_message: "Customer name is required"

  - name: email_format
    field: email
    type: regex
    pattern: "^[^@]+@[^@]+\\\\.[^@]+$"
    severity: error
    error_message: "Must be a valid email address"

  - name: age_positive
    field: age
    type: min
    min: 0
    severity: error
    error_message: "Age must be >= 0"
"""


def cmd_init(args):
    """Initialise a contracts directory.

    Default: writes a single starter customer.yaml.
    With --all: copies every bundled contract (every regulated starter in the library) and
    reference lookup files to the target directory — a writable working copy
    of the full OpenDQV library.
    """
    import shutil
    from opendqv.config import _BUNDLED_CONTRACTS_DIR

    target = Path(args.dir)
    target.mkdir(parents=True, exist_ok=True)

    if args.all:
        if not _BUNDLED_CONTRACTS_DIR.exists():
            print(f"Error: bundled contracts not found at {_BUNDLED_CONTRACTS_DIR}", file=sys.stderr)
            sys.exit(1)
        copied = 0
        for src in sorted(_BUNDLED_CONTRACTS_DIR.glob("*.yaml")):
            dst = target / src.name
            if dst.exists() and not args.force:
                print(f"  skip {dst} (exists — use --force to overwrite)")
                continue
            shutil.copy2(src, dst)
            copied += 1
        ref_src = _BUNDLED_CONTRACTS_DIR / "ref"
        if ref_src.exists():
            ref_dst = target / "ref"
            ref_dst.mkdir(exist_ok=True)
            for src in sorted(ref_src.glob("*")):
                dst = ref_dst / src.name
                if dst.exists() and not args.force:
                    continue
                shutil.copy2(src, dst)
        print(f"  Copied {copied} contracts + reference files to {target.resolve()}")
    else:
        starter_path = target / "customer.yaml"
        if starter_path.exists() and not args.force:
            print(f"  {starter_path} already exists (use --force to overwrite)")
        else:
            starter_path.write_text(_STARTER_CONTRACT_YAML, encoding="utf-8")
            print(f"  Created {starter_path}")

    print()
    print("Next steps:")
    print(f"  export OPENDQV_CONTRACTS_DIR={target.resolve()}")
    print("  opendqv list")
    if args.all:
        print("  opendqv show media_content")
        print("  opendqv validate-file media_content your.csv")
    else:
        print("  opendqv validate customer '{\"name\": \"Alice\", \"email\": \"alice@example.com\", \"age\": 30}'")
    print()
    if args.all:
        print("All bundled contracts are now writable in your local directory.")
        print("Run `opendqv init --all --force` to re-sync from the bundle.")
    else:
        print("Add more contracts by creating .yaml files in the contracts directory.")
        print("Or run `opendqv init --all` to copy all bundled regulated contracts.")
        print("See https://github.com/OpenDQV/OpenDQV/tree/main/examples for industry templates.")


def cmd_list(args):
    """List all contracts with status and rule count."""
    registry = get_registry()
    contracts = registry.list_contracts(include_all=True)
    if not contracts:
        print("No contracts found in", CONTRACTS_DIR)
        return

    # Column widths
    name_w = max(len(c["name"]) for c in contracts)
    ver_w = max(len(c["version"]) for c in contracts)
    status_w = max(len(c["status"]) for c in contracts)

    header = f"{'NAME':<{name_w}}  {'VER':<{ver_w}}  {'STATUS':<{status_w}}  RULES"
    print(header)
    print("-" * len(header))
    for c in contracts:
        print(f"{c['name']:<{name_w}}  {c['version']:<{ver_w}}  {c['status']:<{status_w}}  {c['rule_count']}")


def cmd_show(args):
    """Show contract details and list all rules."""
    registry = get_registry()
    contract = registry.get(args.contract)
    if not contract:
        print(f"Error: Contract '{args.contract}' not found.", file=sys.stderr)
        sys.exit(1)

    print(f"Contract: {contract.name}")
    print(f"Version:  {contract.version}")
    print(f"Status:   {contract.status.value}")
    print(f"Owner:    {contract.owner or '(none)'}")
    print(f"Desc:     {contract.description or '(none)'}")
    print()

    rules = contract.rules
    if not rules:
        print("  (no rules)")
        return

    name_w = max(len(r.name) for r in rules)
    type_w = max(len(r.type) for r in rules)
    field_w = max(len(r.field) for r in rules)

    header = f"  {'RULE':<{name_w}}  {'TYPE':<{type_w}}  {'FIELD':<{field_w}}  SEVERITY"
    print(header)
    print("  " + "-" * (len(header) - 2))
    for r in rules:
        print(f"  {r.name:<{name_w}}  {r.type:<{type_w}}  {r.field:<{field_w}}  {r.severity.value}")


def cmd_validate(args):
    """Validate a JSON record against a contract."""
    registry = get_registry()
    contract = registry.get(args.contract)
    if not contract:
        print(f"Error: Contract '{args.contract}' not found.", file=sys.stderr)
        sys.exit(1)

    try:
        record = json.loads(args.json)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON: {e}", file=sys.stderr)
        sys.exit(1)

    rules = contract.rules
    result = validate_record(record, rules, **strict_schema_kwargs(contract, rules))

    status = "PASS" if result["valid"] else "FAIL"
    print(f"Result: {status}")
    print(f"Errors:   {len(result['errors'])}")
    print(f"Warnings: {len(result['warnings'])}")

    if result["errors"]:
        print("\nErrors:")
        for e in result["errors"]:
            print(f"  - [{e['field']}] {e['message']}")

    if result["warnings"]:
        print("\nWarnings:")
        for w in result["warnings"]:
            print(f"  - [{w['field']}] {w['message']}")

    sys.exit(0 if result["valid"] else 1)


def cmd_export_gx(args):
    """Export contract as GX expectation suite JSON."""
    registry = get_registry()
    contract = registry.get(args.contract)
    if not contract:
        print(f"Error: Contract '{args.contract}' not found.", file=sys.stderr)
        sys.exit(1)

    rules = contract.rules
    suite = export_gx_suite(contract.name, rules)
    suite["meta"]["contract_version"] = contract.version

    output = json.dumps(suite, indent=2)

    if args.output:
        Path(args.output).write_text(output + "\n", encoding="utf-8")
        print(f"Written to {args.output}", file=sys.stderr)
    else:
        print(output)


def cmd_import_gx(args):
    """Import GX suite JSON and save as YAML contract."""
    path = Path(args.file)
    if not path.exists():
        print(f"Error: File not found: {path}", file=sys.stderr)
        sys.exit(1)

    try:
        suite_json = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in {path}: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        result = import_gx_suite(suite_json)
        yaml_content = gx_suite_to_yaml(suite_json)
    except Exception as e:
        print(f"Error: Failed to import GX suite: {e}", file=sys.stderr)
        sys.exit(1)
    stats = result["stats"]
    contract_name = result["contract"]["name"]
    yaml_content = _prepare_import(contract_name, yaml_content, get_registry())

    # Write YAML to contracts dir
    CONTRACTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = CONTRACTS_DIR / f"{contract_name}.yaml"
    out_path.write_text(yaml_content, encoding="utf-8")

    print(f"Contract: {contract_name}")
    print(f"Saved to: {out_path}")
    print(f"Total expectations: {stats['total_expectations']}")
    print(f"Imported rules:     {stats['imported']}")
    print(f"Skipped:            {stats['skipped']}")

    if result["skipped"]:
        print("\nSkipped expectations:")
        for s in result["skipped"]:
            print(f"  - {s['expectation_type']}: {s['reason']}")


def cmd_import_dbt(args):
    """Import dbt schema.yml and save as YAML contract(s)."""
    import yaml as _yaml
    from opendqv.core.importers.dbt import import_dbt_schema, dbt_schema_to_yaml

    path = Path(args.file)
    if not path.exists():
        print(f"Error: File not found: {path}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(path) as f:
            schema = _yaml.safe_load(f)
    except Exception as e:
        print(f"Error: Could not parse {path}: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        result = import_dbt_schema(schema)
        pairs = dbt_schema_to_yaml(schema)
    except Exception as e:
        print(f"Error: Failed to import dbt schema: {e}", file=sys.stderr)
        sys.exit(1)
    contracts_dir = CONTRACTS_DIR
    registry = get_registry()
    pairs = [(name, _prepare_import(name, yaml_content, registry)) for name, yaml_content in pairs]
    contracts_dir.mkdir(parents=True, exist_ok=True)
    for name, yaml_content in pairs:
        out_path = contracts_dir / f"{name}.yaml"
        out_path.write_text(yaml_content, encoding="utf-8")
        print(f"Saved: {out_path}")
    for item in result["contracts"]:
        stats = item["stats"]
        print(f"\n{item['contract']['name']}: {stats['imported']} rules imported, {stats['skipped']} skipped")
    print(f"\n{len(pairs)} contract draft(s) saved. Review and activate each via the workbench or 'dqv approve'.")


def cmd_import_soda(args):
    """Import Soda Core checks YAML and save as YAML contract(s)."""
    import yaml as _yaml

    path = Path(args.file)
    if not path.exists():
        print(f"Error: File not found: {path}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(path) as f:
            checks_yaml = _yaml.safe_load(f)
    except Exception as e:
        print(f"Error: Could not parse {path}: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        result = import_soda_checks(checks_yaml)
        pairs = soda_checks_to_yaml(checks_yaml)
    except Exception as e:
        print(f"Error: Failed to import Soda checks: {e}", file=sys.stderr)
        sys.exit(1)
    contracts_dir = CONTRACTS_DIR
    registry = get_registry()
    pairs = [(name, _prepare_import(name, yaml_content, registry)) for name, yaml_content in pairs]
    contracts_dir.mkdir(parents=True, exist_ok=True)
    for name, yaml_content in pairs:
        out_path = contracts_dir / f"{name}.yaml"
        out_path.write_text(yaml_content, encoding="utf-8")
        print(f"Saved: {out_path}")
    for item in result["contracts"]:
        stats = item["stats"]
        print(f"\n{item['contract']['name']}: {stats['imported']} rules imported, {stats['skipped']} skipped")


def cmd_import_csv(args):
    """Import CSV rules and save as YAML contract."""
    path = Path(args.file)
    if not path.exists():
        print(f"Error: File not found: {path}", file=sys.stderr)
        sys.exit(1)

    csv_content = path.read_text()
    contract_name = args.name or path.stem
    _validate_contract_name(contract_name)

    try:
        result = import_csv_rules(csv_content, contract_name)
        yaml_content = csv_rules_to_yaml(csv_content, contract_name)
    except Exception as e:
        print(f"Error: Failed to import CSV rules: {e}", file=sys.stderr)
        sys.exit(1)
    stats = result["stats"]
    yaml_content = _prepare_import(contract_name, yaml_content, get_registry())

    # Write YAML to contracts dir
    CONTRACTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = CONTRACTS_DIR / f"{contract_name}.yaml"
    out_path.write_text(yaml_content, encoding="utf-8")

    print(f"Contract: {contract_name}")
    print(f"Saved to: {out_path}")
    print(f"Total rules:    {stats['total_rules']}")
    print(f"Imported rules: {stats['imported']}")
    print(f"Skipped:        {stats['skipped']}")

    if result["skipped"]:
        print("\nSkipped rows:")
        for s in result["skipped"]:
            print(f"  - row {s.get('row', '?')}: {s['reason']}")


def cmd_import_odcs(args):
    """Import ODCS v3.x contract (YAML or JSON) and save as OpenDQV contract YAML."""
    import yaml as _yaml

    path = Path(args.file)
    if not path.exists():
        print(f"Error: File not found: {path}", file=sys.stderr)
        sys.exit(1)

    try:
        raw = path.read_text(encoding="utf-8")
        contract_data = _yaml.safe_load(raw)
    except Exception as e:
        print(f"Error: Could not parse {path}: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        contract_name, yaml_content = odcs_to_yaml(contract_data, args.name or None)
        result = import_odcs(contract_data)
    except Exception as e:
        print(f"Error: Failed to import ODCS contract: {e}", file=sys.stderr)
        sys.exit(1)
    yaml_content = _prepare_import(contract_name, yaml_content, get_registry())
    rule_count = result["rule_count"]
    skipped = result["skipped_checks"]
    notes = result.get("import_notes", [])

    CONTRACTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = CONTRACTS_DIR / f"{contract_name}.yaml"
    out_path.write_text(yaml_content, encoding="utf-8")

    print(f"Contract: {contract_name}")
    print(f"Saved to: {out_path}")
    print(f"Rules imported: {rule_count}")
    if skipped:
        print(f"Skipped checks: {len(skipped)}")
        for s in skipped:
            print(f"  - {s}")
    if notes:
        print(f"Notes: {len(notes)}")
        for n in notes:
            print(f"  - {n}")


def cmd_export_odcs(args):
    """Export a contract as ODCS v3.1.0 YAML."""

    registry = get_registry()
    contract = registry.get(args.contract)
    if not contract:
        print(f"Error: Contract '{args.contract}' not found.", file=sys.stderr)
        sys.exit(1)

    rules = contract.rules
    status_val = contract.status.value if hasattr(contract.status, "value") else str(contract.status)
    yaml_str = contract_to_odcs_yaml(
        contract_name=contract.name,
        rules=rules,
        version=contract.version,
        status=status_val,
        description=getattr(contract, "description", "") or "",
        owner=getattr(contract, "owner", "") or "",
        owner_email=getattr(contract, "owner_email", None),
        strict_schema=getattr(contract, "strict_schema", False),
        allowed_fields=getattr(contract, "allowed_fields", None),
        attestation={k: getattr(contract, k, None) for k in ("proposed_by", "proposed_at", "approved_by", "approved_at")},
    )

    if args.output:
        Path(args.output).write_text(yaml_str, encoding="utf-8")
        print(f"Written to {args.output}", file=sys.stderr)
    else:
        print(yaml_str, end="")


def cmd_export_dbt(args):
    """Export a contract as dbt schema.yml."""
    registry = get_registry()
    contract = registry.get(args.contract)
    if not contract:
        print(f"Error: Contract '{args.contract}' not found.", file=sys.stderr)
        sys.exit(1)

    rules = contract.rules
    yaml_str = contract_to_dbt_yaml(
        contract_name=contract.name,
        rules=rules,
        description=getattr(contract, "description", "") or "",
    )

    if args.output:
        Path(args.output).write_text(yaml_str, encoding="utf-8")
        print(f"Written to {args.output}", file=sys.stderr)
    else:
        print(yaml_str, end="")


def cmd_validate_file(args):
    """Validate a CSV or Parquet file against a contract without starting the API server."""
    import csv as _csv

    registry = get_registry()
    _validate_contract_name(args.contract)
    contract = registry.get(args.contract)
    if not contract:
        print(f"Error: Contract '{args.contract}' not found.", file=sys.stderr)
        sys.exit(1)

    path = Path(args.path)
    if not path.exists():
        print(f"Error: File not found: {path}", file=sys.stderr)
        sys.exit(1)

    suffix = path.suffix.lower()
    try:
        if suffix == ".parquet":
            import pandas as _pd
            df = _pd.read_parquet(path)
            records = df.to_dict(orient="records")
        elif suffix in (".csv", ".tsv", ""):
            import pandas as _pd
            sep = "\t" if suffix == ".tsv" else ","
            # cells are text, and a blank cell reads as "" (absent), never
            # NaN (3.0.6, both engines)
            df = _pd.read_csv(path, sep=sep, dtype=str, keep_default_na=False)
            records = df.to_dict(orient="records")
        else:
            print(f"Error: Unsupported file type '{suffix}'. Supported: .csv, .tsv, .parquet", file=sys.stderr)
            sys.exit(1)
    except Exception as e:
        print(f"Error reading file: {e}", file=sys.stderr)
        sys.exit(1)

    if not records:
        print("File is empty — nothing to validate.")
        sys.exit(0)

    observe_only = getattr(args, "observe_only", False)

    rules = contract.rules
    result = validate_batch(records, rules, contract_name=args.contract, **strict_schema_kwargs(contract, rules))
    summary = result["summary"]

    # Note: trace log entries are written by validate_batch() internally.
    # The mode field on the trace log entry defaults to "enforcement".
    # When --observe-only is used, the CLI labels its output differently
    # and exits 0 — the observation-only business case is built from the
    # CLI output and the --output-failures export, not from the trace log.

    if observe_only:
        print(f"Contract : {args.contract}")
        print(f"File     : {path}")
        print(f"Records  : {summary['total']}")
        print("Result   : OBSERVATION RUN")
        print(f"Passed   : {summary['passed']}")
        print(f"Would have failed: {summary['failed']}")
        if summary["warning_count"]:
            print(f"Warnings : {summary['warning_count']}")
    else:
        status = "PASS" if summary["failed"] == 0 else "FAIL"
        print(f"Contract : {args.contract}")
        print(f"File     : {path}")
        print(f"Records  : {summary['total']}")
        print(f"Result   : {status}")
        print(f"Passed   : {summary['passed']}")
        print(f"Failed   : {summary['failed']}")
        if summary["warning_count"]:
            print(f"Warnings : {summary['warning_count']}")

    if summary["rule_failure_counts"]:
        print("\nFailures by rule:")
        for rule_name, count in sorted(summary["rule_failure_counts"].items(), key=lambda x: -x[1]):
            print(f"  {rule_name:<40} {count} record(s)")

    if args.output_failures and summary["failed"] > 0:
        failed_rows = []
        for r in result["results"]:
            if not r["valid"]:
                row = dict(records[r["index"]])
                row["_errors"] = "; ".join(
                    f"[{e['error_code']}] {e['field']}: {e['message']}" for e in r["errors"]
                )
                failed_rows.append(row)
        out_path = Path(args.output_failures)
        if failed_rows:
            fieldnames = list(failed_rows[0].keys())
            with open(out_path, "w", newline="", encoding="utf-8") as f:
                writer = _csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(failed_rows)
            print(f"\nFailed records written to: {out_path}")

    if observe_only:
        sys.exit(0)
    else:
        sys.exit(0 if summary["failed"] == 0 else 1)


def cmd_fork(args):
    """Fork a contract — copy its YAML to a new name as a clean DRAFT.

    Mutates in place via targeted regex so comments and structure are preserved.
    The forked contract gets: name=<dst>, version="1.0", status=draft, and
    asset_id rewritten to urn:opendqv:<dst>. Everything else (rules,
    descriptions, regulatory commentary) is copied verbatim for the author to edit.
    """
    import re as _re_fork

    _validate_contract_name(args.src)
    _validate_contract_name(args.dst)

    if args.src == args.dst:
        print("Error: source and destination names are identical.", file=sys.stderr)
        sys.exit(1)

    src_path = CONTRACTS_DIR / f"{args.src}.yaml"
    if not src_path.exists():
        print(f"Error: Source contract '{args.src}' not found at {src_path}", file=sys.stderr)
        sys.exit(1)

    dst_path = CONTRACTS_DIR / f"{args.dst}.yaml"
    if dst_path.exists() and not args.force:
        print(f"Error: {dst_path} already exists (use --force to overwrite)", file=sys.stderr)
        sys.exit(1)

    content = src_path.read_text(encoding="utf-8")

    # 3.0.0: the shared parse-point check — a source carrying the legacy
    # `contract:` wrapper or a `contexts:` block is refused, never copied. The
    # field-keyed onboarding format has its own vocabulary, so it gets only the
    # removed-block check (as the loader does).
    import yaml as _yaml_fork
    from opendqv.core.contracts import check_contract_keys, check_removed_blocks
    try:
        src_doc = _yaml_fork.safe_load(content)
        if not isinstance(src_doc, dict):
            raise ValueError("source is not a contract document")
        if isinstance(src_doc.get("rules"), dict):
            check_removed_blocks(src_doc)
        else:
            check_contract_keys(src_doc)
            from opendqv.core.submission import refuse_if_problems
            refuse_if_problems(src_doc)   # 3.0.5: a fork is a new contract
    except (ValueError, _yaml_fork.YAMLError) as exc:
        print(f"Error: cannot fork '{args.src}': {exc}", file=sys.stderr)
        sys.exit(1)

    # Rewrite each contract-level key in place. The document is flat, so the
    # contract's own keys sit at column 0; rule entries carry name:/status:
    # too but are indented, so a column-0 anchor never touches them. A key the
    # source does not carry is appended, so the fork is always a DRAFT at 1.0.
    for key, value in (
        ("name", args.dst),
        ("version", '"1.0"'),
        ("status", "draft"),
        ("asset_id", f"urn:opendqv:{args.dst}"),
    ):
        content, n = _re_fork.subn(
            rf'^{key}:[ \t]*.*$',
            lambda _m, _k=key, _v=value: f"{_k}: {_v}",
            content, count=1, flags=_re_fork.MULTILINE,
        )
        if not n:
            content = content.rstrip("\n") + f"\n{key}: {value}\n"

    # The rewrite is textual (to keep comments); prove it hit the real keys —
    # a column-0 `name:` inside a quoted multi-line scalar would not.
    try:
        forked = _yaml_fork.safe_load(content)
    except _yaml_fork.YAMLError as exc:
        forked, err = None, str(exc)
    else:
        err = ""
    if not isinstance(forked, dict) or forked.get("name") != args.dst or str(forked.get("status")) != "draft":
        print(f"Error: cannot fork '{args.src}': rewriting its top-level keys did not produce a "
              f"valid DRAFT named '{args.dst}' {err}— edit a copy by hand.", file=sys.stderr)
        sys.exit(1)

    dst_path.write_text(content, encoding="utf-8")

    print(f"Forked {args.src} -> {args.dst}")
    print(f"  Source: {src_path}")
    print(f"  New:    {dst_path}")
    print()
    print("The new contract is DRAFT at version 1.0.")
    print("Edit the rules as needed, then:")
    print(f"  opendqv lint {args.dst}")
    print(f"  opendqv validate {args.dst} '{{...}}'")
    print(f"  opendqv submit-review {args.dst}")


def cmd_lint(args):
    """Lint a contract YAML for logical errors before deployment."""
    import json as _json
    from opendqv.core.linter import lint_contract_file

    _validate_contract_name(args.contract)
    contract_path = CONTRACTS_DIR / f"{args.contract}.yaml"
    if not contract_path.exists():
        print(f"Error: Contract '{args.contract}' not found at {contract_path}", file=sys.stderr)
        sys.exit(1)

    result = lint_contract_file(str(contract_path))

    fmt = getattr(args, "format", "text")
    if fmt == "json":
        print(_json.dumps(result.to_dict(), indent=2))
    else:
        status = "PASS" if result.passed else "FAIL"
        print(f"Contract : {args.contract}")
        print(f"Result   : {status}  ({len(result.errors)} error(s), {len(result.warnings)} warning(s))")
        if result.issues:
            print()
            for issue in result.issues:
                label = {"error": "ERROR  ", "warning": "WARNING", "info": "INFO   "}.get(issue.severity, issue.severity.upper())
                rule_tag = f"[{issue.rule_name}] " if issue.rule_name else ""
                print(f"  {label}  {rule_tag}{issue.message}")
        else:
            print("  No issues found.")

    sys.exit(0 if result.passed else 1)


def cmd_onboard(args):
    """Launch the interactive onboarding wizard."""
    from opendqv.core.onboarding import OnboardingWizard
    wizard = OnboardingWizard()
    result = wizard.run()
    sys.exit(0 if result.success else 1)


def cmd_generate(args):
    """Generate validation code for a target platform."""
    registry = get_registry()
    contract = registry.get(args.contract)
    if not contract:
        print(f"Error: Contract '{args.contract}' not found.", file=sys.stderr)
        sys.exit(1)

    valid_targets = ("salesforce", "js", "snowflake", "spark", "bigquery")
    if args.target not in valid_targets:
        print(f"Error: Invalid target '{args.target}'. Must be one of: {', '.join(valid_targets)}", file=sys.stderr)
        sys.exit(1)

    rules = contract.rules
    code = generate_code(rules, args.target, contract_name=contract.name, contract_version=contract.version)
    print(code)


def cmd_contracts_import_dir(args):
    """Import all YAML contracts from a directory."""
    import yaml as _yaml
    dir_path = Path(args.directory)
    if not dir_path.exists():
        print(f"Error: Directory '{args.directory}' does not exist.", file=sys.stderr)
        sys.exit(1)

    yaml_files = sorted(dir_path.glob("*.yaml"))
    if not yaml_files:
        print(f"No YAML files found in '{args.directory}'.")
        return

    print(f"Found {len(yaml_files)} YAML file(s) in '{args.directory}':")
    loaded = 0
    failed = 0
    for f in yaml_files:
        if args.dry_run:
            print(f"  [dry-run] {f.name}")
        else:
            try:
                raw = _yaml.safe_load(f.read_text(encoding="utf-8"))
                if raw:
                    print(f"  \u2713 {f.name}")
                    loaded += 1
                else:
                    print(f"  ! {f.name} \u2014 empty file")
                    failed += 1
            except Exception as e:
                print(f"  \u2717 {f.name} \u2014 {e}")
                failed += 1

    if not args.dry_run:
        print(f"\nResult: {loaded} loaded, {failed} failed.")


def _print_clock_sync_section(conn):
    """Print the Clock Synchronization section for audit-verify output."""
    print()
    print("Clock Synchronization")
    print("\u2500" * 60)
    clock_warn = False
    try:
        startup_rows = conn.execute(
            "SELECT reason, transitioned_at FROM node_health_log "
            "WHERE reason LIKE 'node startup%' ORDER BY id"
        ).fetchall()
    except sqlite3.OperationalError:
        startup_rows = []

    if not startup_rows:
        print("  No clock sync records found.")
    else:
        for sr in startup_rows:
            reason = sr["reason"]
            ts = sr["transitioned_at"]
            parts = {p.split("=")[0].strip(): p.split("=")[1].strip()
                     for p in reason.split("|")[1:] if "=" in p}
            status = parts.get("clock_status", "unknown")
            skew_ms = parts.get("skew_ms", "?")
            source = parts.get("ntp_source", "unknown")
            if status == "synced":
                mark = "\u2713 synced"
            elif status == "skewed":
                mark = "\u26a0 skewed"
                clock_warn = True
            else:
                mark = "\u26a0 unavailable"
                clock_warn = True
            print(f"  Startup {ts}  {mark}  skew={skew_ms}ms  source={source}")

    if clock_warn:
        print()
        print("  WARNING: Clock skew or NTP unavailability detected at one or more startups.")
        print("           Audit timestamps may be unreliable.")
        print("           Ensure NTP is configured — see docs/security/hardening.md")


def cmd_audit_verify(args):
    """Verify the integrity of the contract_history chain in the SQLite DB."""
    db_path = args.db
    resolved = str(Path(db_path).resolve())
    print(f"Verifying contract history: {resolved}")
    print("\u2500" * 60)

    if not Path(db_path).exists():
        print(f"Error: database not found: {resolved}", file=sys.stderr)
        sys.exit(1)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    _base_cols = (
        "id, contract_name, version, status, description, owner, "
        "owner_email, owner_team, asset_id, downstream_consumers, "
        "rules, contexts, opendqv_node_id, updated_at, prev_hash, entry_hash"
    )
    try:
        try:
            # CRT180 (2.5.0) put strict_schema + allowed_fields in the hash
            # domain; a verifier that omits them fails every strict contract.
            rows = conn.execute(
                f"SELECT {_base_cols}, strict_schema, allowed_fields FROM contract_history ORDER BY id"
            ).fetchall()
        except sqlite3.OperationalError:
            # A database last written before 2.5.0 has no such columns.
            rows = conn.execute(f"SELECT {_base_cols} FROM contract_history ORDER BY id").fetchall()
    except sqlite3.OperationalError as e:
        print(f"Error reading contract_history: {e}", file=sys.stderr)
        conn.close()
        sys.exit(1)
    conn.close()

    if not rows:
        print("No entries found in contract_history.")
        print("\u2500" * 60)
        print("All 0 entries verified. Chain integrity: PASS")
        conn2 = sqlite3.connect(db_path)
        conn2.row_factory = sqlite3.Row
        _print_clock_sync_section(conn2)
        conn2.close()
        sys.exit(0)

    # Group rows by contract_name to display them together, preserving id order
    contracts_seen = []
    contracts_map: dict = {}
    for row in rows:
        name = row["contract_name"]
        if name not in contracts_map:
            contracts_map[name] = []
            contracts_seen.append(name)
        contracts_map[name].append(row)

    _GENESIS_HASH = "0" * 64
    all_pass = True
    total_entries = 0
    legacy_demoted = 0

    for contract_name in contracts_seen:
        print(f"Contract: {contract_name}")
        prev_hash = _GENESIS_HASH
        for entry_num, row in enumerate(contracts_map[contract_name], start=1):
            total_entries += 1
            import json as _json
            _rules = _json.loads(row["rules"]) if row["rules"] else []
            _contexts = _json.loads(row["contexts"]) if row["contexts"] else {}
            _downstream = _json.loads(row["downstream_consumers"]) if row["downstream_consumers"] else []
            _keys = row.keys()
            _strict = bool(row["strict_schema"]) if "strict_schema" in _keys else False
            _fields = _json.loads(row["allowed_fields"]) if "allowed_fields" in _keys and row["allowed_fields"] else []

            def _expected(status):
                return _compute_entry_hash(
                    prev_hash=row["prev_hash"],
                    contract_name=row["contract_name"],
                    version=row["version"],
                    status=status,
                    owner=row["owner"] or "",
                    owner_email=row["owner_email"],
                    owner_team=row["owner_team"],
                    asset_id=row["asset_id"],
                    description=row["description"] or "",
                    downstream_consumers=_downstream,
                    rules=_rules,
                    contexts=_contexts,
                    opendqv_node_id=row["opendqv_node_id"],
                    updated_at=row["updated_at"],
                    strict_schema=_strict,
                    allowed_fields=_fields,
                )

            hash_valid = _expected(row["status"]) == row["entry_hash"]
            chain_valid = row["prev_hash"] == prev_hash
            # Engines before 3.0.1 demoted a superseded ACTIVE row in place
            # (status active -> archived), which is the one rewrite they ever
            # made. Such a row verifies as recorded 'active'; say so rather than
            # fail the chain, and count it. Any other edit still fails.
            demoted = (not hash_valid and row["status"] == "archived"
                       and _expected("active") == row["entry_hash"])
            if demoted:
                hash_valid = True
                legacy_demoted += 1

            hash_mark = ("\u2713 hash valid as recorded 'active' (status demoted in place by an engine before 3.0.1)"
                         if demoted else "\u2713 hash valid" if hash_valid else "\u2717 hash MISMATCH")
            chain_mark = "\u2713 chain link valid" if chain_valid else "\u2717 chain link BROKEN"

            print(f"  Entry #{entry_num} (v{row['version']}, {row['status']})  {hash_mark}, {chain_mark}")

            if not hash_valid or not chain_valid:
                all_pass = False

            prev_hash = row["entry_hash"]

    print("\u2500" * 60)
    integrity = "PASS" if all_pass else "FAIL"
    print(f"All {total_entries} entries verified. Chain integrity: {integrity}")
    if legacy_demoted:
        print(f"  {legacy_demoted} entr{'y' if legacy_demoted == 1 else 'ies'} carried a pre-3.0.1 in-place "
              f"demotion (active -> archived); verified against the recorded 'active'.")

    conn2 = sqlite3.connect(db_path)
    conn2.row_factory = sqlite3.Row
    _print_clock_sync_section(conn2)
    conn2.close()

    if not all_pass:
        sys.exit(1)


def cmd_submit_review(args):
    """Submit a DRAFT contract for review (DRAFT → REVIEW)."""
    registry = get_registry()
    proposed_by = args.proposed_by or "cli-user"
    try:
        contract = registry.submit_for_review(args.contract, args.version, proposed_by)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    if not contract:
        print(f"Error: contract '{args.contract}' version '{args.version}' not found.", file=sys.stderr)
        sys.exit(1)
    print(f"Contract '{args.contract}' v{args.version} submitted for review.")
    print(f"  Status   : {contract.status.value}")
    print(f"  Proposed : {proposed_by}")


def cmd_approve(args):
    """Approve a REVIEW contract (REVIEW → ACTIVE)."""
    registry = get_registry()
    approved_by = args.approved_by or "cli-user"
    try:
        contract = registry.approve_contract(args.contract, args.version, approved_by)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    if not contract:
        print(f"Error: contract '{args.contract}' version '{args.version}' not found.", file=sys.stderr)
        sys.exit(1)
    print(f"Contract '{args.contract}' v{args.version} approved.")
    print(f"  Status    : {contract.status.value}")
    print(f"  Approved  : {approved_by}")


def cmd_reject(args):
    """Reject a REVIEW contract back to DRAFT (REVIEW → DRAFT)."""
    registry = get_registry()
    rejected_by = args.rejected_by or "cli-user"
    reason = args.reason or ""
    try:
        contract = registry.reject_contract(args.contract, args.version, rejected_by, reason)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    if not contract:
        print(f"Error: contract '{args.contract}' version '{args.version}' not found.", file=sys.stderr)
        sys.exit(1)
    print(f"Contract '{args.contract}' v{args.version} rejected back to Draft.")
    print(f"  Status   : {contract.status.value}")
    print(f"  Rejected : {rejected_by}")
    if reason:
        print(f"  Reason   : {reason}")


def cmd_token_generate(args):
    """Generate a Personal Access Token (PAT) for API authentication."""
    try:
        from opendqv.security.auth import create_pat
    except ImportError:
        print("Error: security.auth not available. Run from the OpenDQV project root.", file=sys.stderr)
        sys.exit(1)
    token_data = create_pat(
        username=args.name,
        expiry_days=args.expiry_days,
        role=args.role,
    )
    print(f"Token generated for '{args.name}' (role: {args.role})")
    print(f"  Expires  : {token_data['expires_at'][:10]} ({args.expiry_days} days)")
    print(f"  Token    : {token_data['token']}")
    print()
    print("Copy the token now — it is not stored in recoverable form.")


def _never_crash_on_encoding() -> None:
    """Replace, rather than crash on, characters the output encoding lacks (3.0.12).

    Help and results contain characters such as "→" and "✓". A Windows console
    writes them fine, but when output goes to a pipe or a file Python uses the
    locale code page (cp1252), and ``opendqv --help > out.txt`` died with
    UnicodeEncodeError. Keep the encoding the reader expects; swap the rest.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(errors="replace")
            except Exception:
                pass


def main():
    _never_crash_on_encoding()
    parser = argparse.ArgumentParser(
        prog="opendqv",
        description="OpenDQV Core CLI — Data quality contract management and validation",
    )
    try:
        from importlib.metadata import version as _pkg_version
        _cli_version = _pkg_version("opendqv")
    except Exception:
        import opendqv.config as _config
        _cli_version = _config.ENGINE_VERSION
    parser.add_argument(
        "--version", "-V",
        action="version",
        version=f"opendqv {_cli_version}\nTrust is easier to build than to repair.",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # init
    p_init = subparsers.add_parser("init", help="Initialise a contracts directory")
    p_init.add_argument("--dir", default="contracts", help="Target directory (default: ./contracts)")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing contract files")
    p_init.add_argument("--all", action="store_true", help="Copy every bundled contract (every regulated starter in the library) instead of the single starter")

    # list
    subparsers.add_parser("list", help="List all contracts")

    # show
    p_show = subparsers.add_parser("show", help="Show contract details")
    p_show.add_argument("contract", help="Contract name")

    # validate
    p_validate = subparsers.add_parser("validate", help="Validate a JSON record against a contract")
    p_validate.add_argument("contract", help="Contract name")
    p_validate.add_argument("json", help="JSON string of the record to validate")

    # export-gx
    p_export = subparsers.add_parser("export-gx", help="Export contract as GX expectation suite JSON")
    p_export.add_argument("contract", help="Contract name")
    p_export.add_argument("--output", "-o", default=None, help="Write output to file instead of stdout")

    # import-gx
    p_import = subparsers.add_parser("import-gx", help="Import GX suite JSON and save as YAML contract")
    p_import.add_argument("file", help="Path to GX suite JSON file")

    # import-dbt
    p_import_dbt = subparsers.add_parser("import-dbt", help="Import dbt schema.yml and save as YAML contract(s)")
    p_import_dbt.add_argument("file", help="Path to dbt schema.yml file")

    # import-soda
    p_import_soda = subparsers.add_parser("import-soda", help="Import Soda Core checks YAML and save as YAML contract(s)")
    p_import_soda.add_argument("file", help="Path to Soda checks YAML file")

    # import-csv
    p_import_csv = subparsers.add_parser("import-csv", help="Import CSV rules and save as YAML contract")
    p_import_csv.add_argument("file", help="Path to CSV rules file")
    p_import_csv.add_argument("--name", default=None, help="Contract name (default: CSV filename stem)")

    # import-odcs
    p_import_odcs = subparsers.add_parser("import-odcs", help="Import ODCS v3.x contract and save as OpenDQV contract")
    p_import_odcs.add_argument("file", help="Path to ODCS v3.x YAML or JSON file")
    p_import_odcs.add_argument("--name", default=None, help="Contract name override (default: the ODCS document's name, else its id)")

    # export-odcs
    p_export_odcs = subparsers.add_parser("export-odcs", help="Export contract as ODCS v3.1.0 YAML")
    p_export_odcs.add_argument("contract", help="Contract name")
    p_export_odcs.add_argument("--output", "-o", default=None, help="Write output to file instead of stdout")

    # export-dbt
    p_export_dbt = subparsers.add_parser("export-dbt", help="Export contract as dbt schema.yml")
    p_export_dbt.add_argument("contract", help="Contract name")
    p_export_dbt.add_argument("--output", "-o", default=None, help="Write to file instead of stdout")

    # generate
    p_gen = subparsers.add_parser("generate", help="Generate validation code for a target platform")
    p_gen.add_argument("contract", help="Contract name")
    p_gen.add_argument("target", help="Target platform: salesforce, js, snowflake, spark, bigquery")

    # validate-file
    p_validate_file = subparsers.add_parser(
        "validate-file",
        help="Validate a CSV or Parquet file against a contract (no API server required)",
    )
    p_validate_file.add_argument("contract", help="Contract name")
    p_validate_file.add_argument("path", help="Path to CSV or Parquet file")
    p_validate_file.add_argument(
        "--output-failures", default=None, metavar="FILE",
        help="Write failed records to a CSV file (e.g. failed.csv)",
    )
    p_validate_file.add_argument(
        "--observe-only", action="store_true", default=False,
        help="Run in observation-only mode: log violations but do not block. Always exits 0.",
    )

    # fork
    p_fork = subparsers.add_parser(
        "fork",
        help="Fork a contract — copy to a new name as a clean DRAFT (preserves comments)",
    )
    p_fork.add_argument("src", help="Source contract name (the template to copy)")
    p_fork.add_argument("dst", help="New contract name (will be created as DRAFT v1.0)")
    p_fork.add_argument("--force", action="store_true", help="Overwrite dst if it already exists")

    # lint
    p_lint = subparsers.add_parser(
        "lint",
        help="Lint a contract YAML for logical errors before deployment",
    )
    p_lint.add_argument("contract", help="Contract name")
    p_lint.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )

    # onboard
    subparsers.add_parser("onboard", help="Interactive setup wizard — first validation in 90 seconds")

    # audit-verify
    p_audit = subparsers.add_parser("audit-verify", help="Verify contract history hash-chain integrity")
    p_audit.add_argument("--db", default="opendqv.db", help="Path to SQLite DB (default: opendqv.db)")

    # contracts import-dir
    p_contracts_import_dir = subparsers.add_parser(
        "contracts-import-dir", help="Import all YAML contracts from a directory"
    )
    p_contracts_import_dir.add_argument("directory", help="Path to directory containing YAML contract files")
    p_contracts_import_dir.add_argument(
        "--dry-run", action="store_true", help="List files without importing"
    )

    # submit-review
    p_submit_review = subparsers.add_parser(
        "submit-review", help="Submit a DRAFT contract for review (DRAFT → REVIEW)"
    )
    p_submit_review.add_argument("contract", help="Contract name")
    p_submit_review.add_argument("--version", required=True, help="Contract version (e.g. 1.0.0)")
    p_submit_review.add_argument("--proposed-by", default=None, help="Identity of the proposer (default: cli-user)")

    # approve
    p_approve = subparsers.add_parser(
        "approve", help="Approve a REVIEW contract (REVIEW → ACTIVE)"
    )
    p_approve.add_argument("contract", help="Contract name")
    p_approve.add_argument("--version", required=True, help="Contract version (e.g. 1.0.0)")
    p_approve.add_argument("--approved-by", default=None, help="Identity of the approver (default: cli-user)")

    # reject
    p_reject = subparsers.add_parser(
        "reject", help="Reject a REVIEW contract back to DRAFT (REVIEW → DRAFT)"
    )
    p_reject.add_argument("contract", help="Contract name")
    p_reject.add_argument("--version", required=True, help="Contract version (e.g. 1.0.0)")
    p_reject.add_argument("--rejected-by", default=None, help="Identity of the rejector (default: cli-user)")
    p_reject.add_argument("--reason", default="", help="Rejection reason")

    # token generate
    p_token_gen = subparsers.add_parser(
        "token-generate", help="Generate a Personal Access Token (PAT) for API authentication"
    )
    p_token_gen.add_argument("name", help="Token name / username (e.g. salesforce-prod)")
    from opendqv.security.auth import VALID_ROLES as _VALID_ROLES  # noqa: PLC0415
    p_token_gen.add_argument(
        "--role",
        default="validator",
        choices=sorted(_VALID_ROLES),
        help="Token role (default: validator)",
    )
    p_token_gen.add_argument(
        "--expiry-days",
        type=int,
        default=365,
        dest="expiry_days",
        help="Token lifetime in days (default: 365)",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    commands = {
        "init": cmd_init,
        "list": cmd_list,
        "show": cmd_show,
        "validate": cmd_validate,
        "export-gx": cmd_export_gx,
        "import-gx": cmd_import_gx,
        "import-dbt": cmd_import_dbt,
        "import-soda": cmd_import_soda,
        "import-csv": cmd_import_csv,
        "import-odcs": cmd_import_odcs,
        "export-odcs": cmd_export_odcs,
        "export-dbt": cmd_export_dbt,
        "generate": cmd_generate,
        "validate-file": cmd_validate_file,
        "fork": cmd_fork,
        "lint": cmd_lint,
        "audit-verify": cmd_audit_verify,
        "contracts-import-dir": cmd_contracts_import_dir,
        "onboard": cmd_onboard,
        "submit-review": cmd_submit_review,
        "approve": cmd_approve,
        "reject": cmd_reject,
        "token-generate": cmd_token_generate,
    }

    commands[args.command](args)


if __name__ == "__main__":
    main()
