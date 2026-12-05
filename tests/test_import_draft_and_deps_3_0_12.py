"""3.0.12 — every CLI import lands DRAFT; passlib/bcrypt are gone.

Two findings from testing 3.0.11 off PyPI:

1. ``opendqv import-odcs`` of a document marked ``status: active`` saved an
   ACTIVE contract, so it validated with no review, although
   docs/importers.md says every importer produces a DRAFT. The REST endpoints
   already forced DRAFT (CRT177 Tier 2); the five CLI ``import-*`` commands
   wrote the importer's YAML straight to disk and skipped that step, the
   shared parse-point check and the overwrite guard. ``import-csv`` was ACTIVE
   on every import. Forcing DRAFT alone would let an import silently demote an
   ACTIVE contract, so the CLI now also refuses to overwrite one.
2. ``pip install opendqv`` failed on Intel Macs: ``passlib[bcrypt]`` left
   bcrypt unbounded and bcrypt 5.1.0 ships macOS wheels for arm64 only. The
   ``CryptContext`` passlib provided was never called, so both packages went.
"""
import argparse
import io
import shutil
import sys
import tomllib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

import opendqv.cli as cli_module

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT / "tests" / "sample_data"

ACTIVE_ODCS = {
    "apiVersion": "v3.1.0",
    "kind": "DataContract",
    "id": "orders_3012",
    "name": "orders_3012",
    "version": "1.0.0",
    "status": "active",
    "schema": [{
        "name": "orders",
        "properties": [
            {"name": "order_id", "logicalType": "string", "required": True},
            {"name": "status", "logicalType": "string",
             "quality": [{"type": "library", "metric": "invalidValues",
                          "arguments": {"validValues": ["new", "paid"]}, "mustBe": 0}]},
        ],
    }],
}


def _capture(func, args):
    out, err, code = io.StringIO(), io.StringIO(), 0
    with redirect_stdout(out), redirect_stderr(err):
        try:
            func(args)
        except SystemExit as e:
            code = e.code if e.code is not None else 0
    return out.getvalue(), err.getvalue(), code


@pytest.fixture
def cdir(tmp_path):
    """An empty contracts dir patched into the CLI (never the live bundled dir)."""
    d = tmp_path / "contracts"
    d.mkdir()
    with patch.object(cli_module, "CONTRACTS_DIR", d):
        yield d


@pytest.fixture
def odcs_file(tmp_path):
    p = tmp_path / "src" / "orders.yaml"
    p.parent.mkdir()
    p.write_text(yaml.safe_dump(ACTIVE_ODCS, sort_keys=False), encoding="utf-8")
    return p


def _saved(cdir):
    return {p.stem: yaml.safe_load(p.read_text(encoding="utf-8")) for p in cdir.glob("*.yaml")}


# ── Finding 2: every CLI import saves a DRAFT ─────────────────────────────────

CLI_IMPORTS = [
    ("import_odcs", None),   # file supplied by the odcs_file fixture
    ("import_gx", SAMPLE_DIR / "gx_suite_sample.json"),
    ("import_dbt", SAMPLE_DIR / "dbt_schema_sample.yml"),
    ("import_soda", SAMPLE_DIR / "soda_checks_sample.yaml"),
    ("import_csv", SAMPLE_DIR / "csv_rules_sample.csv"),
]


@pytest.mark.parametrize("cmd,src", CLI_IMPORTS, ids=[c for c, _ in CLI_IMPORTS])
def test_every_cli_import_saves_a_draft(cmd, src, cdir, odcs_file):
    args = argparse.Namespace(file=str(src or odcs_file), name=None)
    out, err, rc = _capture(getattr(cli_module, f"cmd_{cmd}"), args)
    assert rc == 0, err
    saved = _saved(cdir)
    assert saved, "the import saved nothing"
    for name, doc in saved.items():
        assert doc["status"] == "draft", (cmd, name, doc["status"])
        assert doc["source"] == "import", (cmd, name)


def test_odcs_active_document_lands_draft_and_loads_draft(cdir, odcs_file):
    """Mac's exact case, read back through the registry the validator uses."""
    _, err, rc = _capture(cli_module.cmd_import_odcs, argparse.Namespace(file=str(odcs_file), name=None))
    assert rc == 0, err
    contract = cli_module.get_registry().get("orders_3012")
    assert contract is not None
    assert contract.status.value == "draft"


def test_import_odcs_result_still_maps_the_source_status(odcs_file):
    """The importer's reading of the document is unchanged; only the save is DRAFT."""
    from opendqv.core.importers.odcs import import_odcs
    assert import_odcs(ACTIVE_ODCS)["contract"]["status"] == "active"


# ── The interaction: DRAFT must never demote an existing ACTIVE contract ─────

def _write(cdir, name, status):
    (cdir / f"{name}.yaml").write_text(
        f"name: {name}\nversion: '1.0'\nstatus: {status}\nrules:\n"
        f"- name: keep_me\n  type: not_empty\n  field: id\n  error_message: id is required\n",
        encoding="utf-8",
    )


@pytest.mark.parametrize("status", ["active", "review", "archived"])
def test_import_refuses_to_overwrite_a_non_draft(status, cdir, odcs_file):
    _write(cdir, "orders_3012", status)
    before = (cdir / "orders_3012.yaml").read_bytes()
    _, err, rc = _capture(cli_module.cmd_import_odcs, argparse.Namespace(file=str(odcs_file), name=None))
    assert rc == 1
    assert f"already exists with status '{status}'" in err
    assert (cdir / "orders_3012.yaml").read_bytes() == before


def test_import_refreshes_an_existing_draft(cdir, odcs_file):
    _write(cdir, "orders_3012", "draft")
    _, err, rc = _capture(cli_module.cmd_import_odcs, argparse.Namespace(file=str(odcs_file), name=None))
    assert rc == 0, err
    rules = {r["name"] for r in _saved(cdir)["orders_3012"]["rules"]}
    assert "keep_me" not in rules


def test_import_refuses_a_case_twin_of_an_existing_contract(cdir, odcs_file):
    _write(cdir, "orders_3012", "draft")
    _, err, rc = _capture(cli_module.cmd_import_odcs,
                          argparse.Namespace(file=str(odcs_file), name="Orders_3012"))
    assert rc == 1
    assert "differs only by case" in err
    assert not (cdir / "Orders_3012.yaml").exists()


def test_multi_contract_import_writes_nothing_when_one_is_refused(cdir):
    """dbt/soda check every contract before writing any."""
    from opendqv.core.importers.dbt import dbt_schema_to_yaml
    schema = yaml.safe_load((SAMPLE_DIR / "dbt_schema_sample.yml").read_text(encoding="utf-8"))
    names = [n for n, _ in dbt_schema_to_yaml(schema)]
    assert names
    _write(cdir, names[-1], "active")
    _, _, rc = _capture(cli_module.cmd_import_dbt, argparse.Namespace(file=str(SAMPLE_DIR / "dbt_schema_sample.yml")))
    assert rc == 1
    assert sorted(p.stem for p in cdir.glob("*.yaml")) == [names[-1]]


def test_bundled_active_contract_survives_a_cli_import_over_it(tmp_path):
    """End to end on a copy of the bundled library: `customer` stays ACTIVE."""
    d = tmp_path / "contracts"
    shutil.copytree(ROOT / "opendqv" / "contracts", d)
    before = (d / "customer.yaml").read_bytes()
    src = tmp_path / "customer_odcs.yaml"
    src.write_text(yaml.safe_dump({**ACTIVE_ODCS, "id": "customer", "name": "customer"}), encoding="utf-8")
    with patch.object(cli_module, "CONTRACTS_DIR", d):
        _, _, rc = _capture(cli_module.cmd_import_odcs, argparse.Namespace(file=str(src), name=None))
    assert rc == 1
    assert (d / "customer.yaml").read_bytes() == before


# ── Finding 3 (parity wording): imported allowed-values message ──────────────

def test_odcs_import_allowed_values_message_matches_cloud():
    from opendqv.core.importers.odcs import import_odcs
    rules = {r["type"]: r for r in import_odcs(ACTIVE_ODCS)["contract"]["rules"]}
    assert rules["allowed_values"]["error_message"] == "status must be one of the valid values"


# ── Finding 1: passlib and bcrypt are not dependencies ───────────────────────

def test_passlib_and_bcrypt_are_not_dependencies():
    deps = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["poetry"]["dependencies"]
    assert not {k.lower() for k in deps} & {"passlib", "bcrypt"}
    reqs = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "passlib" not in reqs and "bcrypt" not in reqs


def test_auth_imports_without_passlib():
    """In a fresh interpreter with passlib made unimportable, auth still loads."""
    import subprocess
    code = ("import sys; sys.modules['passlib'] = None; sys.modules['passlib.context'] = None; "
            "import opendqv.security.auth as a; assert not hasattr(a, 'pwd_context')")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


# ── Found by the new Install check: Windows pipes use cp1252 ─────────────────

def test_cli_help_does_not_crash_on_a_cp1252_pipe():
    """`opendqv --help > out.txt` on Windows died on "→" (UnicodeEncodeError)."""
    buf = io.BytesIO()
    out = io.TextIOWrapper(buf, encoding="cp1252")
    with patch.object(sys, "stdout", out), patch.object(sys, "argv", ["opendqv", "--help"]):
        with pytest.raises(SystemExit) as e:
            cli_module.main()
    out.flush()
    assert e.value.code == 0
    assert b"import-odcs" in buf.getvalue()
