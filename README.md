<p align="center">
  <img src="docs/assets/OpenDQV-Logo-Hires.png" alt="OpenDQV — Open Data Quality Validation" width="480">
</p>

[![CI](https://github.com/OpenDQV/OpenDQV/actions/workflows/ci.yml/badge.svg)](https://github.com/OpenDQV/OpenDQV/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/OpenDQV/OpenDQV/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://pypi.org/project/opendqv/)
[![PyPI](https://img.shields.io/pypi/v/opendqv?style=flat)](https://pypi.org/project/opendqv/)
[![Docker](https://img.shields.io/badge/docker-ghcr.io%2Fopendqv-blue?logo=docker)](https://github.com/OpenDQV/OpenDQV/pkgs/container/opendqv)
[![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20macOS%20%7C%20Windows%20%7C%20ARM64-lightgrey)](#)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/OpenDQV/OpenDQV/badge)](https://securityscorecards.dev/#/projects/github.com/OpenDQV/OpenDQV)
[![Coverage](https://codecov.io/gh/OpenDQV/OpenDQV/branch/main/graph/badge.svg)](https://codecov.io/gh/OpenDQV/OpenDQV)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/12229/badge)](https://www.bestpractices.dev/projects/12229)

| [Quickstart](docs/quickstart.md) | [Rules](docs/rules/) | [Contracts](docs/compliance-contracts.md) | [MCP](docs/mcp.md) | [API](docs/index.md) | [Security](SECURITY.md) | [FAQ](docs/faq.md) |
|---|---|---|---|---|---|---|

> **"Trust is easier to build than to repair."**
> That is why OpenDQV exists. A rejection at the point of write is cheaper than a data incident three weeks later.

> **Beta (v3.x).** REST endpoints, MCP tool names and Python SDK signatures are stable. Rule verdicts are being aligned with [OpenDQV Cloud](https://opendqv.com)'s managed engine, so a release can change how a rule judges a record — every such change is listed in the [CHANGELOG](CHANGELOG.md). Security fixes ship in the latest release. See [API Stability](#api-stability) for the details.

**OpenDQV Core is an open-source, self-hosted write-time data validation service.** Source systems call it before writing data. Every answer is an HTTP `200`: a bad record comes back `valid: false` with per-field errors and the caller refuses the write; a good record comes back `valid: true` and the write goes ahead. No payload is stored.

**Not ready to block yet? Start in observation mode.** Add `"observe_only": true` to a `/validate` or `/validate/batch` request (or `--observe-only` on `opendqv validate-file`). Every rule still runs. Nothing is refused: your caller lets every record through, the response marks the ones that would have failed (`would_have_failed: true`), and each would-be failure is counted against its rule. When the counts are clean, drop the flag and enforce. This is the answer to "what if the rules are wrong?" and "what if we can't block yet?". See [docs/observation_mode.md](docs/observation_mode.md).

**Pipelines and bulk loads, not just APIs.** Check each batch in the pipeline before it lands — an Airflow task, a Spark step, a loader. Land the records that pass, and quarantine the failures with the rule and reason for each. No change to the source system is needed. See [Pipelines and bulk loads](#pipelines-and-bulk-loads).

Prefer a managed service? See [OpenDQV Cloud (managed)](#opendqv-cloud-managed).

![OpenDQV Core demo — define a contract, send a bad record (rejected with per-field errors), fix it (accepted)](docs/demo_wizard.gif)

```mermaid
flowchart LR
    subgraph Callers
        direction TB
        SF[Salesforce]
        SAP[SAP]
        DYN[Dynamics]
        ORA[Oracle]
        WEB[Web forms]
        ETL1[ETL pipelines]

        DJ[Django clean]
        PY[Python scripts]
        PD[Pandas / ETL]

        CD[Claude Desktop]
        CUR[Cursor]
        LLM[LLM agents]
    end

    subgraph CORE["OpenDQV Core"]
        direction TB
        API[Validation API\nREST / batch]
        SDK[LocalValidator\nin-process SDK]
        MCP[MCP Server\nAI-native]
        API & SDK & MCP --> CON[Contracts · YAML\nGovernance · RBAC\nAudit trail]
        API & SDK & MCP --> GEN[Code Generator\nApex · JS · SQL]
    end

    subgraph Results
        direction TB
        R1[valid: true / false]
        R2[per-field errors]
        R3[severity levels]
        R4[webhooks on events]
    end

    SF & SAP & DYN & ORA & WEB & ETL1 --> API
    DJ & PY & PD --> SDK
    CD & CUR & LLM --> MCP

    API & SDK & MCP --> R1

    subgraph Importers
        IMP[dbt schema · GX suites\nSoda checks · ODCS · CSV]
    end
    IMP --> CON

    style API fill:#0d3b5e,stroke:#092a44,color:#fff
    style SDK fill:#0d3b5e,stroke:#092a44,color:#fff
    style MCP fill:#0d3b5e,stroke:#092a44,color:#fff
    style CON fill:#1a8aad,stroke:#14708d,color:#fff
    style GEN fill:#1a8aad,stroke:#14708d,color:#fff
    style R1 fill:#2ec4e6,stroke:#1a8aad,color:#0d3b5e
    style R2 fill:#2ec4e6,stroke:#1a8aad,color:#0d3b5e
    style R3 fill:#2ec4e6,stroke:#1a8aad,color:#0d3b5e
    style R4 fill:#2ec4e6,stroke:#1a8aad,color:#0d3b5e
    style IMP fill:#1a8aad,stroke:#14708d,color:#fff
```

A rejection at the point of write closes the feedback loop — producers see failures immediately and fix them at source. Rejection rates drop over time because the tool changes the incentive, not just the outcome.

For post-landing monitoring use [Great Expectations](https://greatexpectations.io), [Soda](https://www.soda.io), or [dbt tests](https://docs.getdbt.com/docs/build/tests) — they're complementary, not competing. OpenDQV Core owns layer one (write-time enforcement); those tools own layer three (post-ingestion observability).

---

## AI Agents — first-class via MCP

OpenDQV Core ships a built-in [Model Context Protocol](https://modelcontextprotocol.io) server, so [Claude Desktop](https://claude.ai/download), [Cursor](https://www.cursor.com), and any other MCP-compatible agent can discover contracts, validate records, and explain failures through tool calls the agent **explicitly declares** — no hallucinated compliance, no invented rules.

[![Watch the 4-minute MCP demo](docs/demo_mcp_poster.png)](https://github.com/user-attachments/assets/4d414ff1-b08c-4ff1-91e4-e421f0d5391d)

*4-minute demo: Claude Desktop uses two MCP servers — OpenDQV Core for validation, Marmot for catalog lineage — to check a menu item against `ppds_menu_item` for Natasha's Law allergen compliance, stating which tool calls it makes and why. ([Backup: download the MP4 from the repo](https://github.com/OpenDQV/OpenDQV/raw/main/docs/demo_mcp.mp4))*

For tool reference, write guardrails, remote mode, and the Marmot composition pattern, see **[docs/mcp.md](docs/mcp.md)**.

**Reserved `agent_id` prefix.** The prefix `OpenDQV_SA_` is reserved for OpenDQV-owned system traffic — smoke probes, demos, MCP self-tests, perf harnesses. The pattern is `OpenDQV_SA_[Category]_[Scope]` (e.g. `OpenDQV_SA_smoke_v240`, `OpenDQV_SA_probe_persona_b`). Core's metrics endpoints (`/api/v1/stats`, `/api/v1/agents`, MCP `get_quality_metrics`, MCP `list_agents`) suppress these by default so your quality metrics stay clean of dev/test traffic. Pass `include_system=true` to surface them for diagnostics — each row carries an `is_system_agent` flag.

---

## Install

| I have... | Command |
|-----------|---------|
| Python 3.11+ | `git clone https://github.com/OpenDQV/OpenDQV.git && cd OpenDQV && bash install.sh` |
| Docker | `git clone https://github.com/OpenDQV/OpenDQV.git && cd OpenDQV && cp .env.example .env && docker compose up -d` |
| Just the SDK/CLI | `pip install opendqv` then `opendqv init` to bootstrap contracts |
| None of the above | [Beginner setup guide →](docs/beginner-quickstart.md) |

`install.sh` creates a virtual environment, installs dependencies, and launches the onboarding wizard. Docker pulls `ghcr.io/opendqv/opendqv:latest` — no build step required.

> ⚠️ `AUTH_MODE=open` (the default) has **no authentication**. Set `AUTH_MODE=token` and a strong `SECRET_KEY` in `.env` before any non-local deployment. See [SECURITY.md](SECURITY.md).

OpenDQV Cloud always requires authentication.

---

## OpenDQV Cloud (managed)

> **OpenDQV Cloud (managed).** Prefer not to run it yourself? OpenDQV Cloud runs the same contract format as a managed service on AWS, Azure or Google Cloud, in the UK, EU or US. 14-day trial, no card: https://opendqv.com. OpenDQV Core stays open source (MIT) and runs without it.

What the managed option adds:

- Authentication always on.
- Managed engine releases: no versions to pin or upgrade.
- UK, EU and US regions on three clouds.
- A tamper-evident audit trail run for you, in the region you choose. (Core keeps a hash-chained audit trail too; you run it.)

Background reading: [Hello World! OpenDQV Cloud is here](https://opendqv.com/blog/launch), the OpenDQV Cloud launch post.

---

## Your First Validation

**1. Write a contract** — drop a YAML file in your contracts directory (run `opendqv init --all` to copy every bundled contract, or `opendqv init` for a single starter):

```yaml
name: order
version: "1.0"
owner: "Data Governance"
status: active
rules:
  - name: valid_email
    type: regex
    field: email
    pattern: "^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$"
    severity: error
    error_message: "Invalid email format"
  - name: amount_positive
    type: min
    field: amount
    min: 0.01
    severity: error
    error_message: "Order amount must be positive"
  - name: status_valid
    type: allowed_values
    field: status
    allowed_values: [pending, confirmed, shipped, cancelled]
    severity: error
    error_message: "Invalid order status"
```

**2. Reload contracts:**

```bash
curl -X POST http://localhost:8000/api/v1/contracts/reload
```

**3. Send a bad record — OpenDQV Core rejects it:**

```bash
curl -s -X POST http://localhost:8000/api/v1/validate \
  -H "Content-Type: application/json" \
  -d '{"contract": "order", "record": {"email": "not-an-email", "amount": -5, "status": "unknown"}}'
```

```json
{
  "valid": false,
  "errors": [
    {"field": "email",  "rule": "valid_email",    "message": "Invalid email format",        "severity": "error", "error_code": "OPENDQV_REGEX_VALID_EMAIL"},
    {"field": "amount", "rule": "amount_positive", "message": "Order amount must be positive", "severity": "error", "error_code": "OPENDQV_MIN_AMOUNT_POSITIVE"},
    {"field": "status", "rule": "status_valid",    "message": "Invalid order status",        "severity": "error", "error_code": "OPENDQV_ALLOWED_VALUES_STATUS_VALID"}
  ],
  "contract": "order",
  "version": "1.0"
}
```

(Abridged — the real response also carries `contract_hash`, `engine_version`, `validated_at`, and per-error `suggested_fix`.)

**4. Fix the record — it passes:**

```bash
curl -s -X POST http://localhost:8000/api/v1/validate \
  -H "Content-Type: application/json" \
  -d '{"contract": "order", "record": {"email": "alice@example.com", "amount": 49.99, "status": "pending"}}'
```

```json
{"valid": true, "errors": [], "warnings": [], "contract": "order", "version": "1.0"}
```

The `customer` contract ships pre-seeded if you want to skip step 1. The [quickstart guide](docs/quickstart.md) walks through authoring, lifecycle, and batch validation.

---

## Pipelines and bulk loads

The same contract gates a pipeline. Check each batch before it lands — an Airflow task, a Spark step, a loader — then land the records that pass and quarantine the failures with the rule and reason for each. The source system does not change.

```bash
curl -s -X POST http://localhost:8000/api/v1/validate/batch \
  -H "Content-Type: application/json" \
  -d '{"contract": "order", "records": [
        {"email": "alice@example.com", "amount": 49.99, "status": "pending"},
        {"email": "not-an-email",      "amount": -5,    "status": "unknown"}]}'
```

```json
{
  "summary": {"total": 2, "passed": 1, "failed": 1, "error_count": 3, "warning_count": 0,
              "rule_failure_counts": {"valid_email": 1, "amount_positive": 1, "status_valid": 1}},
  "results": [
    {"index": 0, "valid": true,  "errors": [], "warnings": []},
    {"index": 1, "valid": false, "errors": [
      {"field": "email", "rule": "valid_email", "message": "Invalid email format", "severity": "error"},
      ...
    ], "warnings": []}
  ]
}
```

(Abridged.) Results are keyed by `index`, the record's position in the request. Land the `valid: true` records; quarantine the rest with their `errors`. A request takes up to 10,000 records by default (`OPENDQV_MAX_BATCH_ROWS`), so chunk large loads. Add `"observe_only": true` to measure a feed before you start quarantining. Without a server, `opendqv validate-file order data.csv --output-failures rejected.csv` does the same for a file.

Guides: [Airflow, Prefect and Dagster](docs/orchestrator_integration.md) · [Spark](docs/spark_integration.md) · [Databricks](docs/databricks_integration.md) · [Snowflake](docs/snowflake_integration.md) · [Kafka](docs/kafka_integration.md)

---

## Rules

| Type | What it checks |
|------|----------------|
| `not_empty` | Field is present and non-empty |
| `not_empty_string` | Field is present, a string, and non-empty (non-strings rejected as a type mismatch) |
| `regex` | Field matches (or does not match) a pattern. Built-ins: `builtin:email`, `builtin:uuid`, `builtin:ipv4`, `builtin:url` |
| `min` / `max` / `range` | Numeric bounds |
| `min_length` / `max_length` | String length |
| `min_age` / `max_age` | Keys on a `date_format` rule (or any rule), not rule types: age derived from the date within bounds; a present value that cannot be read as a date fails |
| `date_format` | ISO 8601 date/datetime, or exactly the declared fixed-width `format` (`%d/%m/%Y`, `DD/MM/YYYY`) |
| `allowed_values` | Value must be in a fixed list |
| `forbidden_values` | Value must not be in a fixed list — placeholder junk (`N/A`, `test@test.com`) |
| `lookup` | Value must appear in a local file or HTTP endpoint (with TTL cache) |
| `compare` | Cross-field: `field` op `compare_to` — supports `gt`, `lt`, `gte`, `lte`, `eq`, `neq`, `same_date`, and `today`/`now` sentinels |
| `required_if` / `forbidden_if` | Conditional: required or forbidden when another field equals a value |
| `conditional_value` | Field must hold a given value when another field holds a given value |
| `checksum` | Check-digit integrity: IBAN, GTIN/GS1, NHS, ISIN, LEI, VIN, CPF, Luhn, FIGI, Verhoeff (ISRC: structural check) |
| `unique` | No duplicates within a batch (batch mode only) |
| `cross_field_range` | Value must be between two other fields in the same record |
| `field_sum` | Sum of named fields must equal a target (within optional tolerance) |
| `geospatial_bounds` | Lat/lon pair within a bounding box |
| `date_diff` | Difference between two date fields within a range |
| `ratio_check` | Ratio of two numeric fields within a range |
| `age_match` | Declared age consistent with date-of-birth field |

Rules have `severity: error` (blocks the record) or `severity: warning` (flags but allows).
Any rule can include a `condition` block so it applies only when a condition on another field holds — `value`, `not_value`, or `present: true|false`.

Full reference: [docs/rules/](docs/rules/)

---

## How it compares

A mature data governance programme operates across three layers, each with a distinct job:

| Layer | Purpose | Tools |
|---|---|---|
| **1. Write-time enforcement** | Prevent bad data from entering any system | **OpenDQV Core** |
| **2. Catalog / governance / stewardship** | Ownership, glossary, lineage, policy, stewardship workflows | Alation, Atlan, Collibra, Purview, DataHub, Marmot |
| **3. Pipeline testing / observability** | Detect drift, freshness issues, residual quality after ingestion | Great Expectations, Soda Core, dbt tests, Monte Carlo |

OpenDQV Core owns layer one. Your catalog handles layer two, your pipeline tools handle layer three.

| | Great Expectations / Soda / dbt | OpenDQV Core |
|---|---|---|
| **When** | After data lands (in warehouse/lake) | Before data is written (at the door) |
| **Where** | Data pipelines, batch jobs | Source system integration points, and as a gate in a pipeline before data lands |
| **Model** | Scan data at rest | Validate data in flight |
| **Latency** | Minutes to hours (batch) | Milliseconds (API call) |
| **Who calls it** | Data engineers | Data engineers, developers, CRM admins |

**They're complementary.** Use Great Expectations to monitor your warehouse. Use OpenDQV Core to stop bad data from getting there in the first place.

---

## Contracts

41 production-ready contracts ship inside the `opendqv` package covering GDPR, HIPAA, SOX, MiFID II,
UK Building Safety Act, Martyn's Law, Natasha's Law, Ofcom Online Safety Act, EU DORA,
and 20+ other regulatory frameworks across UK, EU, and US. `pip install opendqv` gives you all of them
— `opendqv list` works with zero configuration.

See [docs/compliance-contracts.md](docs/compliance-contracts.md) for the full list with
regulatory context, or browse [opendqv/contracts/](opendqv/contracts/) directly.
17 minimal starter templates are in [examples/starter_contracts/](examples/starter_contracts/).

---

## Performance

A self-hosted figure: OpenDQV Core on one EC2 c6i.large (2 vCPU), 2 workers, the `customer` contract (12 rules), mixed 50/50 valid/invalid single-record requests, measured April 2026:
**~482 req/s, p99 ~182 ms.** It scales with the hardware you give it: set `WEB_CONCURRENCY` to the number of vCPUs, and add instances behind a load balancer (validation is stateless). A `/validate/batch` request checks many records per call.

OpenDQV Cloud runs the same contracts on a managed engine: the engine answers in under a millisecond; your network round-trip adds to that. The first request after an idle period typically takes under 30 seconds while the engine starts; subsequent requests are answered immediately.

See [docs/benchmark_throughput.md](docs/benchmark_throughput.md) for full platform comparison,
methodology, and monthly volume extrapolation.

---

## Documentation

| | |
|---|---|
| [Quickstart](docs/quickstart.md) | Build your first contract in 15 minutes |
| [Rules Reference](docs/rules/) | All rule types with parameters and examples |
| [Compliance Contracts](docs/compliance-contracts.md) | Regulatory context for the compliance-critical bundled contracts |
| [API Reference](docs/index.md) | REST endpoints, SDK, GraphQL, webhooks |
| [Security](SECURITY.md) | Deployment checklist, threat model, RBAC |
| [Production Deployment](docs/production_deployment.md) | Token auth, TLS, Docker Compose, hardening |
| [Integrations](docs/index.md) | Integration guides and examples — Salesforce, Kafka, Snowflake, dbt, Databricks, the MCP server, importers, code-generator targets, and more |
| [All docs →](docs/) | The full documentation set |

---

## API Stability

OpenDQV Core is Beta (Beta since 2.0.0; currently 3.x). What that means today:

- **REST API endpoints** — paths, request bodies and response shapes are stable within `3.x`. Removing or reshaping one needs a major version.
- **Python SDK** — `OpenDQVClient`, `AsyncOpenDQVClient` and `LocalValidator` public method signatures are stable within `3.x`. Internal helpers (prefixed `_`) are not covered.
- **MCP tools** — tool names and parameters are stable within `3.x`.
- **YAML contract format** — removing a top-level key or a rule type needs a major version (3.0.0 removed `contexts:` and the `contract:` wrapper). New rule types and keys may be added in any release.
- **Rule verdicts** — Core and OpenDQV Cloud's managed engine are being held to one set of semantics, checked against a shared conformance fixture ([`docs/contract_conformance.md`](docs/contract_conformance.md)). When the engines disagree on a verdict or an error code, the side that is wrong is fixed in its next release — patch releases included — with no deprecation period. Every such change is listed in the [CHANGELOG](CHANGELOG.md) with the records it affects; pin an exact version if you need verdicts to stay fixed, and read the CHANGELOG before upgrading.
- **Security fixes** — ship in the latest release. There are no maintained older lines and no backports; upgrade to the latest `3.x`.

### Presence and null handling (v2.5+)

- **Presence is explicit.** A format rule (`regex`, `min`, `max_length`, `date_format`, …)
  never implies that a field must exist — add `not_empty` / `not_empty_string` when it must.
  Every non-presence rule treats a missing, `null`, or blank value (or an empty `[]` / `{}`) as absent and passes.
  A cross-field rule (`compare`, `field_sum`, `ratio_check`, `date_diff`, …) whose
  counterpart is absent or blank **fails**, and the error entry carries
  `counterpart_missing: true`. See [`docs/contract_conformance.md`](docs/contract_conformance.md).
- **Unknown rule types are refused at load (v2.8+).** A typo in `type:` (e.g.
  `min_lenght`) is a load error naming the known types — on the REST rule
  endpoints (422), the MCP draft tool, every importer, and a stored YAML file
  (the contract does not load; the refusal is logged; `opendqv lint` catches it
  before deploy). Until 2.7 such a rule loaded as a disabled rule that passed
  everything. Both engines refuse the same day.

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup instructions, coding guidelines, and how to submit changes.

## License

MIT — see [LICENSE](LICENSE).

The code is MIT-licensed. The OpenDQV name and logo are covered by our [trademark policy](TRADEMARKS.md).

## Acknowledgements

**Led by [Sunny Sharma](https://uk.linkedin.com/in/sunny-sharma-3927632), [BGMS Consultants Limited](https://www.bgmsconsultants.com).** The vision, the architecture, every contract, and every design decision in this repository are directed by a human who believes data quality is a write-time responsibility.

OpenDQV is built with a hybrid team. Sunny leads — carbon and silicon. Three AI collaborators execute: Claude Sonnet 4.6 (primary developer), Claude Opus 4.6 (strategic auditor), and Grok (market intelligence). All answer to the same ethos: *trust is easier to build than to repair.*

