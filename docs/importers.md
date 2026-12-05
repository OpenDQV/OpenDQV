# Import Formats

> **Format references last verified:** Great Expectations v1.x, Soda Core v3.x — 2026-03-13.
> Expectation and check names shown in the mapping tables are based on these versions.
> [GX on PyPI](https://pypi.org/project/great-expectations/) · [Soda Core on PyPI](https://pypi.org/project/soda-core/)

OpenDQV Core can generate contracts from existing schema definitions so you don't have to write
validation rules by hand. Each importer converts a source format into a DRAFT contract
ready for review and activation.

---

## Supported Import Formats

| Format | CLI command | API endpoint | What it imports |
|--------|-------------|--------------|-----------------|
| Great Expectations | `import-gx <file>` | `POST /api/v1/import/gx` | Expectation suites → validation rules |
| dbt schema | `import-dbt <file>` | `POST /api/v1/import/dbt` | `schema.yml` column tests → rules |
| Soda CL | `import-soda <file>` | `POST /api/v1/import/soda` | `checks.yml` → rules |
| CSV headers | `import-csv <file>` | `POST /api/v1/import/csv` | Column headers → `not_empty` rules |
| ODCS | `import-odcs <file>` | `POST /api/v1/import/odcs` | Open Data Contract Standard JSON |
| CSVW | — | `POST /api/v1/import/csvw` | W3C CSV on the Web metadata → rules |
| OTel | — | `POST /api/v1/import/otel` | OpenTelemetry semantic convention schema |
| NDC | — | `POST /api/v1/import/ndc` | FDA National Drug Code format rules (pharma) |

All importers produce contracts in **DRAFT** status with `source: "import"`, through the REST
endpoints and the `opendqv import-*` commands alike, whatever status the source document
declares. The draft must be reviewed and activated before it can be used for production
validation. An import never overwrites a contract that is not a draft (REST answers 409; the CLI
exits 1), nor one whose name differs only by case.

---

## Great Expectations

**Rule mapping:**

| GX expectation | OpenDQV rule type | Notes |
|----------------|-------------------|-------|
| `expect_column_values_to_not_be_null` | `not_empty` | |
| `expect_column_values_to_match_regex` | `regex` | |
| `expect_column_values_to_be_between` | `range` | Both bounds → `range`; one bound → `min` / `max` (3.0.5: a `range` needs both) |
| `expect_column_value_lengths_to_be_between` | `min_length` / `max_length` | |
| `expect_column_values_to_be_unique` | `unique` | |
| `expect_column_min_to_be_between` | `min` | |
| `expect_column_max_to_be_between` | `max` | |
| `expect_column_values_to_be_dateutil_parseable` | `date_format` | No format string |
| `expect_column_values_to_match_strftime_format` | `date_format` | Preserves format |
| `expect_column_values_to_be_in_set` | `regex` | Mapped to `^(val1\|val2)$` pattern; no native inline set support |

**`mostly` semantics:** GX's `mostly` parameter (allowing a fraction of rows to fail) has no equivalent in OpenDQV Core, which validates individual records. Expectations with `mostly < 1.0` are imported as `severity: warning`. When re-exported, all `warning` rules emit `mostly: 0.95` — the original `mostly` value is not preserved.

**Export format:** The exporter emits GX 1.x format (`"type"` key on expectations, `"name"` on the suite). The importer handles both GX 0.x and 1.x input.

---

## Soda Core

**What gets imported:**

| Soda check | OpenDQV rule type | Notes |
|------------|-------------------|-------|
| `missing_count(field) = 0` | `not_empty` | |
| `duplicate_count(field) = 0` | `unique` | |
| `invalid_count(field) = 0` with `valid format: email` | `regex` | Email pattern |
| `invalid_count(field) = 0` with `valid format: date/time/uuid/...` | `regex` | Format-specific pattern |
| `invalid_count(field) = 0` with `valid regex: <pattern>` | `regex` | Uses the regex directly |
| `min(field) >= N` | `min` | |
| `max(field) <= N` | `max` | |
| `min_length(field) >= N` | `min_length` | |
| `max_length(field) <= N` | `max_length` | |

**Unsupported checks (skipped with reason):**

| Soda check | Why skipped |
|------------|-------------|
| `freshness(field)` | Dataset-level time check, no record-level equivalent |
| `schema:` | Table-level schema validation |
| `failed rows:` | Multi-record SQL construct |
| `group by:` | Aggregate grouping, no record-level equivalent |
| `row_count(...)` | Dataset-level count |
| `avg_length(...)` | Dataset-level aggregate |
| `valid format: <unknown>` | Format not yet in the mapping table |

> **Aggregate vs. record semantics:** Soda checks run over a full dataset. `min(amount) >= 0` in Soda means "the dataset-level minimum is non-negative" — it passes even if one row has a negative value, as long as another row compensates. In OpenDQV Core, this becomes a per-record `min` rule that checks every individual record's value. This is a closer approximation for `missing_count` and `duplicate_count`, but is semantically different for `min`/`max` aggregate checks. Use Soda for dataset-level monitoring and OpenDQV Core for record-level write-time enforcement — they complement rather than duplicate each other.

---

<a id="odcs--open-data-contract-standard"></a>

## ODCS — Open Data Contract Standard (reads v3.0.x–v3.2.0, writes v3.1.0)

OpenDQV Core imports ODCS v3.0.x, v3.1.0 and
[v3.2.0](https://bitol-io.github.io/open-data-contract-standard/latest/) documents, and
exports v3.1.0. Every export validates against the official ODCS JSON schema — the 3.1.0
one it targets and the 3.2.0 one — and passes `datacontract lint`
([datacontract-cli](https://github.com/datacontract/datacontract-cli)); this is enforced by
the test suite on all bundled contracts. The export spelling stays v3.1.0 because every
construct Core emits exists unchanged in 3.2.0 and `v3.1.0` is still in the standard's
own `apiVersion` list, so a 3.2.0 reader accepts it.

<a id="what-v320-adds-and-what-opendqv-does-with-it-2100"></a>

### What v3.2.0 adds, and what OpenDQV Core does with it (2.10.0)

| Construct | OpenDQV Core reads it as |
|---|---|
| property `enum` (list of `{value, id?, label?, description?, tags?}`) | `allowed_values` from each entry's `value`; labels, ids and descriptions are governance metadata, not values |
| `logicalTypeOptions.enum` (Data Contract CLI extension, not schema-valid) | `allowed_values`, noted in `import_notes` as a pre-3.2.0 spelling |
| `invalidValues.validValues` (the pre-3.2.0 library twin) | `allowed_values` |
| `logicalType: map`, `logicalType: vector` | nothing — the property is named in `skipped_checks`; Core validates records field by field and cannot read either |
| `context`, `synonyms`, `deprecated`, `semanticType` | nothing, silently: documentation and modelling metadata with no record-level meaning. A `deprecated` element never moves contract status |
| top-level `status` (optional since 3.2.0) | read for the mapping below; the saved contract is always `draft` |

**One allowed_values rule per property.** Where a document carries more than one of the
three enum spellings, the highest-precedence one wins — `enum`, then the CLI shim, then the
library twin. A document carrying both an `enum` and the old twin is read once, never twice.

Not implemented, deliberately: `context.constraints` enforcement, `${VAR}` interpolation,
vector arithmetic.

### The `odcs:` passthrough block

A contract written by [OpenDQV Cloud](https://opendqv.com) may carry a top-level `odcs:` block — opaque maps of
the ODCS sections that engine does not enforce. OpenDQV Core **carries it verbatim**: it
loads, it is preserved verbatim on every write, it contributes no rules, and it sits
outside the contract hash domain (it cannot change a verdict, so it must not change a
contract's identity). `opendqv lint` reports `ODCS_BLOCK_NOT_ENFORCED` (info) so nobody
mistakes it for enforcement. Anything that must be validated belongs under `rules:`.

> **Before v2.4.0** the ODCS exporter emitted an `info:` block and `mustBeSatisfied`
> quality checks. That shape was not ODCS 3.x and failed `datacontract lint` on the first
> check. Re-export any contract exported with an earlier version.

### Export mapping

| OpenDQV | ODCS v3.1.0 (reads up to v3.2.0) |
|---------|-------------|
| `name` | `id`, `name`, `schema[0].name` |
| `version` | `version` |
| `status` draft / review / active / archived | `status` draft / proposed / active / deprecated (original kept in `customProperties[opendqv.status]`) |
| `description` | `description.purpose` |
| `owner`, `owner_email` | `team.name`, `team.members[].username` (role `owner`) |
| every rule | one `quality` entry: `type: custom`, `engine: opendqv`, `implementation: <rule>`, plus `name`, `severity`, `dimension`, `description` (= `error_message`) |
| `not_empty` (error) | `required: true` |
| `unique` (error) | `unique: true` |
| `regex` / `min_length` / `max_length` (error, string field) | `logicalTypeOptions.pattern` / `minLength` / `maxLength`. Built-in pattern aliases are expanded. Patterns using lookahead, lookbehind, atomic groups or backreferences are **not** projected (RE2-based consumers abort on them) and travel custom-only |
| `min` / `max` / `range` (error, numeric field) | `logicalTypeOptions.minimum` / `maximum`; `logicalType: number` |
| `date_format` (error) | `logicalType: date` (or `timestamp` when the format has a time part), `logicalTypeOptions.format` as a JDK pattern (`yyyy-MM-dd`, literal text quoted: `yyyy-MM-dd'T'HH:mm:ss`); omitted when the format has no JDK equivalent |
| `allowed_values` (error) | `quality: {type: library, metric: invalidValues, arguments.validValues, mustBe: 0}` — values emitted as strings (the engine compares the one text rendering — `true`/`false`, `12.0` as `12`; a bare `true`/`1.0` is a CAST error in the reference implementation) |
| `unique` with `group_by` (error) | object-level `quality: {type: library, metric: duplicateValues, arguments.properties: [field, …group_by]}` — at most one per object |

Two deliberate choices:

- **Warning-severity rules are never projected onto native ODCS fields.** A native
  constraint (`required`, `logicalTypeOptions`) is a hard constraint to every other ODCS
  consumer; a soft OpenDQV warning must not become one downstream. Warnings travel only in
  the `custom` entry, with `severity: warning`.
- **A field has one `logicalType`** (numeric wins over date wins over string). Only rules
  compatible with it are projected natively — the schema forbids e.g. `pattern` on a
  number. Nothing is lost: the `custom` entry always carries the full rule.

### What other tools see (the loss ledger)

The `custom/opendqv` entry is lossless, but only OpenDQV Core reads it. A native-only consumer
(datacontract-cli's SodaCL / JSON-schema / dbt exporters, OpenMetadata) sees exactly the
projected fields and nothing else. Deliberately absent from the native projection:

| OpenDQV rule | Native ODCS | Why |
|---|---|---|
| any warning-severity rule | nothing | a native constraint is hard downstream |
| any rule with `condition:` | nothing | a native constraint is unconditional; 19 bundled error rules are conditional |
| `regex` with `negate: true` | nothing | `pattern` always means "must match" — projecting would invert the rule |
| `unique` with `group_by` | object-level `duplicateValues` only | property-level `unique: true` would reject rows the grouped rule accepts |
| `inherited`, `federation_tier`, `provenance`, `severity_floor`, `lookup_auth_header` | stripped from the `custom` entry too | node-local engine state; refused on import, meaningless elsewhere |
| `regex` with lookaround / backreference | nothing | RE2 consumers abort on the whole object |
| `regex` on a numeric/date field | nothing | `pattern` is only valid under `logicalType: string` |
| `not_empty` | `required: true` | ODCS `required` allows empty strings; Core does not — no double-count with `missingValues` |
| `min_age` / `max_age` / `age_match` / `date_diff` | `logicalType: date` only | no ODCS calendar arithmetic |
| `compare`, `required_if`, `forbidden_if`, `conditional_value`, `cross_field_range`, `field_sum`, `ratio_check`, `geospatial_bounds`, `checksum`, `lookup` (file / URL), `conditional_lookup` | nothing | cross-field / reference-data / algorithmic rules have no declarative ODCS form |

`tests/test_odcs_import.py` pins this ledger: changing what projects is a deliberate edit.

### Verification recipe

```bash
pip install 'datacontract-cli[duckdb]'
opendqv export-odcs customer -o customer.odcs.yaml
datacontract lint customer.odcs.yaml            # official schema
# add  servers: [{server: local, type: local, path: rows.csv, format: csv}]  then:
datacontract test customer.odcs.yaml            # executes required/unique/lengths/bounds/pattern/library metrics
```

The test suite runs both automatically when `datacontract` is on PATH (or `OPENDQV_DATACONTRACT_BIN`
is set): on the bundled `customer` contract, a clean CSV passes all 20 generated checks and a
CSV with 8 planted violations fails exactly those 8 fields.

### Import mapping

| ODCS v3.x | OpenDQV |
|-----------|---------|
| `name` (else `id`) | contract name (lower-cased, non `[a-z0-9_]` → `_`) |
| `version`, `status` | `version`; status mapped back (proposed → review, deprecated/retired → archived) in `import_odcs()`'s result; a saved import (REST or CLI) always lands as `draft`. |
| `description.purpose` (else `usage`) | `description` |
| `team.name` / `team.members[0].username` (or the v3.0 member list) | `owner` / `owner_email` |
| `quality: {type: custom, engine: opendqv, implementation}` | the rule itself — authoritative; native projections on that property are ignored |
| `required: true` / `unique: true` | `not_empty` / `unique` (error) |
| `logicalTypeOptions.pattern` / `minLength` / `maxLength` | `regex` / `min_length` / `max_length` |
| `logicalTypeOptions.minimum` + `maximum` (number, integer) | `range`; one of them → `min` / `max`. `exclusiveMinimum` / `exclusiveMaximum` have no strict-bound rule and are **skipped, never loosened** to inclusive (that would pass a value the document rejects) |
| `logicalTypeOptions.format` (date) | `date_format` (JDK pattern → strftime; unsupported letters are reported) |
| `library` `nullValues` / `duplicateValues` `mustBe: 0` | `not_empty` / `unique` (severity from the entry) |
| `library` `invalidValues` + `arguments.validValues` (or `arguments.pattern`) `mustBe: 0` | `allowed_values` (or `regex`) |
| `library` `missingValues` with `arguments.missingValues` ⊆ `[null, '']` `mustBe: 0` | `not_empty`; any other sentinel (e.g. `'N/A'`) cannot be honoured and is skipped |
| `text` entry carrying a `metric` | treated as `library` (the reference implementation executes it) |

Everything else — `text` and `sql` checks, `custom` checks for other engines, object-level
checks, `rowCount` / `missingValues`, percentage thresholds, `multipleOf`, date bounds — is
dataset-level or not expressible at the record boundary and is listed in `skipped_checks`.
Nothing is dropped silently. Multiple schema objects are flattened into one record contract;
a field defined twice is reported and the first definition kept. `import_notes` carries semantic
caveats that are not skips — e.g. `required: true` becomes `not_empty`, which is stricter than
ODCS `required` (ODCS allows empty strings). The CLI and UI print both lists.

**Import safety.** A `custom/opendqv` implementation is allow-listed against the `Rule`
model. It may not set `inherited`, `federation_tier`, `provenance`, `severity_floor` or
`lookup_auth_header` — those are engine-stamped authority and credential fields — and an
invalid rule fails the whole import with HTTP 422 rather than loading partially.

Other ODCS sections (`servers`, `slaProperties`, `roles`, `support`, `price`, `tags`,
`domain`, `tenant`) are outside OpenDQV Core's scope. They are returned as `_odcs_metadata` in
the API response for the caller's use and are not persisted.

> **Vocabulary note:** In ODCS and Data Mesh terminology, OpenDQV Core's "source system" is
> the **data producer** and each calling service is a **data consumer**. Core enforces
> quality rules at the producer boundary — before data leaves the source.

---

## CSVW — CSV on the Web

The CSVW importer reads a [W3C CSVW](https://www.w3.org/TR/tabular-data-primer/) JSON-LD
metadata document and maps column definitions to OpenDQV rules.

> **JSON-LD limitation:** This importer handles "simple CSVW" — plain JSON with `tableSchema` and `columns` keys. JSON-LD context (`@context`), `@base` declarations, and prefixed column names are not resolved. CSVW files that rely heavily on JSON-LD context may produce empty or incomplete rule sets. Use plain CSVW JSON for best results.

**What gets imported:**

| CSVW constraint | OpenDQV rule type | Notes |
|-----------------|-------------------|-------|
| `required: true` | `not_empty` | |
| `datatype: string` + `pattern` | `regex` | |
| `datatype: integer/number` + `minimum`/`maximum`/`minInclusive`/`maxInclusive` | `range` | One bound → `min` / `max` |
| `minExclusive`/`maxExclusive` | `range` | Treated as inclusive (cannot express strict exclusion) |
| `minLength`/`maxLength` | `min_length` / `max_length` | |
| `enum` constraints | `regex` | Mapped to `^(val1\|val2)$` pattern; no native inline set support |

**API usage:**

```bash
curl -X POST "http://localhost:8000/api/v1/import/csvw?contract_name=my_dataset&save=true" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d @my_dataset_metadata.json
```

Query parameters:
- `contract_name` — name for the resulting contract (default: `csvw_import`)
- `save=true` — write the YAML to `contracts/` and reload the registry immediately
- `created_by` — identity to record in the contract audit trail

**Example CSVW input:**

```json
{
  "@context": "http://www.w3.org/ns/csvw",
  "tableSchema": {
    "columns": [
      {"name": "customer_id", "required": true, "datatype": "string"},
      {"name": "email",       "required": true, "datatype": "string",
       "pattern": "^[^@]+@[^@]+\\.[^@]+$"},
      {"name": "age",         "required": false, "datatype": "integer",
       "minimum": 0, "maximum": 120}
    ]
  }
}
```

---

## OTel — OpenTelemetry Semantic Conventions

> **Scope — read this first:** This importer converts OTel **semantic convention specification YAML** (the format used by the OpenTelemetry project to define the spec itself) into validation rules. It does **not**:
> - Validate live OTel span/trace/metric data
> - Connect to an OTel collector pipeline
> - Replace an OTel SDK or collector
>
> The practical use case is narrow: teams who maintain an OTel-compatible schema and want to bootstrap validation rules from the OTel semconv YAML files, or who want to enforce attribute constraints at the point where telemetry data is written.
>
> If your goal is to validate telemetry payloads at write time before sending to a collector, you can author an OpenDQV contract manually using standard rule types (`not_empty`, `regex`, `range`) and use it with `POST /api/v1/validate`. The OTel importer is a bootstrapping convenience, not a production OTel integration.

**What gets imported:**

| OTel requirement level | OpenDQV rule |
|------------------------|--------------|
| `required` | `not_empty` (`error` severity) |
| `recommended` | `not_empty` (`warning` severity) |
| Known enum attributes | `regex` with allowed values pattern |
| Numeric ranges (from convention docs) | `range` (one bound → `min` / `max`) |

**Enum values:** The built-in enum table (`_KNOWN_ENUMS`) was current as of OTel semconv v1.25. Values for deprecated or new attributes will go stale as the spec evolves. Review generated rules before activating them.

**API usage:**

```bash
curl -X POST "http://localhost:8000/api/v1/import/otel?contract_name=otel_http_span&save=true" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d @http_span_convention.json
```

Query parameters:
- `contract_name` — name for the resulting contract (default: `otel_telemetry`)
- `save=true` — write to `contracts/` and reload
- `created_by` — identity for audit trail

**Example OTel input:**

```json
{
  "groups": [{
    "id": "trace.http",
    "attributes": [
      {"id": "http.method",      "requirement_level": "required",    "type": "string"},
      {"id": "http.status_code", "requirement_level": "required",    "type": "int"},
      {"id": "http.url",         "requirement_level": "recommended", "type": "string"},
      {"id": "http.flavor",      "requirement_level": "optional",    "type": "string",
       "examples": ["1.0", "1.1", "2", "QUIC"]}
    ]
  }]
}
```

---

## NDC — National Drug Code (Pharma)

The NDC importer generates validation rules for pharmaceutical dispensing records per the
[FDA NDC standard](https://www.fda.gov/drugs/drug-approvals-and-databases/national-drug-code-directory).
It does not require an input file — it generates a standard rule set based on configuration.

**What gets generated:**

- NDC code presence check (`not_empty`)
- NDC format validation (`regex` matching `XXXXX-XXXX-XX`, `XXXXX-XXX-XX`, and hyphen-free 11-digit variants)
- Optional: lot number, expiry date format, quantity range rules

**API usage:**

```bash
# Minimal — generate default NDC rules
curl -X POST "http://localhost:8000/api/v1/import/ndc?contract_name=pharma_dispense&save=true" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{}'

# With configuration
curl -X POST "http://localhost:8000/api/v1/import/ndc?contract_name=pharmacy_fill&save=true" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "ndc_field": "drug_code",
    "lot_field": "lot_number",
    "expiry_field": "expiry_date",
    "quantity_field": "quantity_dispensed",
    "severity": "error"
  }'
```

Query parameters:
- `contract_name` — name for the resulting contract (default: `pharma_dispense`)
- `save=true` — write to `contracts/` and reload
- `created_by` — identity for audit trail

Configuration fields (all optional):
- `ndc_field` — name of the field containing the NDC code (default: `ndc`)
- `lot_field` — name of the lot number field; if set, adds a `not_empty` rule
- `expiry_field` — name of the expiry date field; if set, adds a `date_format` rule
- `quantity_field` — name of the dispensed quantity field; if set, adds a `min` rule (`> 0`)
- `severity` — `"error"` (default) or `"warning"`

---

## Common patterns

### Preview before saving

Omit `?save=true` to preview the generated YAML without writing anything:

```bash
curl -X POST "http://localhost:8000/api/v1/import/csvw?contract_name=preview" \
  -H "Content-Type: application/json" \
  -d @metadata.json | python -c "import sys,json; print(json.load(sys.stdin)['yaml'])"
```

The response always includes a `yaml` field with the full contract text and a `rules` list
with the parsed rules. The contract is only written to disk when `?save=true` is passed.

### Activate after import

> **Prerequisite:** the contract must exist on disk first. Pass `?save=true&contract_name=my_dataset` to the import endpoint before running the steps below.

After saving, submit for review and activate:

```bash
# Submit for review (requires editor, approver, or admin role)
curl -X POST "http://localhost:8000/api/v1/contracts/my_dataset/1.0/submit-review" \
  -H "Authorization: Bearer $EDITOR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"proposed_by": "alice@example.com"}'

# Approve (requires approver or admin role)
curl -X POST "http://localhost:8000/api/v1/contracts/my_dataset/1.0/approve" \
  -H "Authorization: Bearer $APPROVER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"approved_by": "bob@example.com"}'
```

### CLI bulk import

To import multiple files, run the appropriate `opendqv import-*` command per file. For example, to import all dbt schema files from a directory:

```bash
for f in ./schema_exports/*.yml; do opendqv import-dbt "$f"; done
```

For other formats, substitute `import-gx`, `import-soda`, `import-csv`, or `import-odcs` as appropriate. Each importer writes the resulting contract YAML to `contracts/` when called with the API `?save=true` parameter, or use the CLI without any extra flags to auto-save to the default contracts directory.

---

## Export formats

OpenDQV Core can also export contracts back to external schema formats:

| Target format | CLI command | Notes |
|---------------|-------------|-------|
| dbt `schema.yml` | `export-dbt <contract>` | Produces dbt v2 column tests; use `--output` to write a file |
| ODCS v3.1.0 | `export-odcs <contract>` | Open Data Contract Standard YAML (schema-valid; also valid 3.2.0) |

See [dbt Integration](dbt_integration.md) for the full rule-to-test mapping and required dbt packages.
