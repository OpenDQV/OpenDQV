# Changelog

All notable changes to OpenDQV are documented here.

## [3.0.14] - 2026-12-29

Dependency maintenance. No change to the rule engine, the API surface, the contract format, the bundled contracts or the response shape.

### Dependencies

The upper bounds in `pyproject.toml` are raised so a fresh `pip install opendqv` resolves current releases: `fastapi <0.169`, `starlette <1.12`, `uvicorn <0.59`, `httpx <0.30`, `strawberry-graphql <0.351` and, in the `server` extra, `gunicorn <28`. The pinned set in `requirements.txt` (used by the Docker image) moves to starlette 1.11.2, fastapi 0.168.5, uvicorn 0.58.0, gunicorn 27.0.1, mcp 2.4.1, httpx 0.29.0, strawberry-graphql 0.350.0, cryptography 51.0.1, streamlit 1.69.0, pandas 3.1.2 and regex 2026.12.31, among others.

gunicorn 27.0 rejects with 400 a request whose `Transfer-Encoding` does not end with `chunked` (RFC 9112 §6.3). Core runs gunicorn with uvicorn workers, which already answered such requests with 400, so callers see no change.

The full suite now passes on starlette 1.11.2. The test-database corruption seen on starlette 1.9.0 in October (issue #216) has not reproduced on 1.9, 1.10 or 1.11.2, and the issue is closed.

### Install check

The daily cross-platform Install check now re-runs, at most twice, jobs that GitHub never gave a runner. Hosted macOS runners were often short of capacity in December, and those runs turned red with nothing installed. A job that actually fails is never retried.

---

## [3.0.13] - 2026-12-08

### `ppds_menu_item`: an allergen list on an item declared free of that allergen is refused

Mirrors the OpenDQV Cloud golden library (export `cloud-leads-2026-12-08`, library version 2026.12.08). Before this, a menu item with `contains_gluten: false` and `gluten_cereal_types: wheat` passed the Natasha's Law starter. Two error rules are added, so the contract has 47 rules:

- `gluten_cereal_types_forbidden_if_no_gluten`: `gluten_cereal_types` must be blank when `contains_gluten` is false.
- `tree_nut_types_forbidden_if_no_tree_nuts`: `tree_nut_types` must be blank when `contains_tree_nuts` is false.

A blank, whitespace-only, `null` or `[]` list still passes, and a boolean `false` trigger matches as `'false'`. Sulphites deliberately get no such rule: declaration applies only above 10 mg/kg total SO2 (Regulation (EU) 1169/2011, Annex II point 12), so a sub-threshold `sulphites_ppm` on a "no sulphites" item is lawful.

**Records that change verdict:** a `ppds_menu_item` record that declares `contains_gluten: false` with a non-blank `gluten_cereal_types`, or `contains_tree_nuts: false` with a non-blank `tree_nut_types`, now fails. `tests/test_ppds_allergen_forbidden_if_3_0_13.py` pins the decision table on both validate paths.

### README and llms.txt: observation mode, pipelines and benchmark context

Documentation only; no change to the engine or the bundled contracts. `llms.txt` (read by AI assistants) carries the same points.

- Observation mode (`observe_only`, since 1.8.8) is now described near the top.
- A new "Pipelines and bulk loads" section shows `POST /api/v1/validate/batch` used to gate a batch before it lands (land the passes, quarantine the failures with their rule and reason) and `opendqv validate-file --output-failures`. The comparison table no longer implies Core is only for source-system integration points.
- The throughput figure is stated as self-hosted (one c6i.large, 2 workers), with how it scales and OpenDQV Cloud's managed-engine latency and idle cold start alongside.
- The OpenDQV Cloud section lists what the managed option adds, and notes that OpenDQV Cloud always requires authentication. The `AUTH_MODE=open` warning is unchanged.
- `llms.txt` corrections: it listed 24 rule types (the engine has 25; `forbidden_values` was missing), and it said an error-severity failure "returns 422" — `/validate` answers `200` with `valid: false`. `tests/test_llms_txt_facts.py` now pins both, and keeps the OpenDQV Cloud sentences identical in README and llms.txt.

### Release notes stop at the next version

The GitHub release page for 3.0.12 also carried the whole 3.0.11 entry, because the release workflow copied CHANGELOG text until a `---` line and none separated the two. It now also stops at the next `## [` heading.

---

## [3.0.12] - 2026-12-05

### `pip install opendqv` works on Intel Macs again

`bcrypt` 5.1.0 (released 2026-12-01) ships macOS wheels for arm64 only. Core
declared `passlib[bcrypt]`, which leaves `bcrypt` unbounded, so on an Intel
Mac pip tried to build `bcrypt` from source, which needs a Rust toolchain, and
the whole install failed. The `CryptContext` that passlib provided was never
called, because authentication is JWT PAT based. Core no longer depends on
`passlib` or `bcrypt`. A new daily **Install check** workflow builds the wheel
and installs it with dependencies resolved fresh from PyPI on Linux, Intel
macOS, Apple Silicon macOS and Windows, on Python 3.11 and 3.13, base and with
every extra. It runs on any pull request that touches the dependency files,
and once a day it also installs the latest PyPI release. CI installs the
pinned `requirements.txt` on Linux only, so it could not catch this.

Its first run found a Windows bug: when CLI output goes to a pipe or a file,
Windows uses the cp1252 code page, which has no "→", so `opendqv --help >
out.txt` crashed with `UnicodeEncodeError`. The CLI now replaces any
character the output encoding lacks instead of crashing.

### Every CLI import saves a draft

`docs/importers.md` says every importer produces a DRAFT. The REST
`/import/*` endpoints did, but the `opendqv import-*` commands wrote the
importer's output straight to disk. `import-odcs` of a document marked
`status: active` saved an ACTIVE contract, and `import-csv` saved ACTIVE on
every import, so the contract validated with no review. All five commands
(`import-gx`, `import-dbt`, `import-soda`, `import-csv`, `import-odcs`) now
save the way REST does: `status: draft` and `source: import`, after the
shared contract-key check and the submission refusals. An import also never
overwrites a contract that is not a draft, nor one whose name differs only
by case; the command exits 1 and writes nothing. Without that refusal, a
forced draft would let an import silently demote an ACTIVE contract.
`import-dbt` and `import-soda` check every contract before writing any.
`import_odcs()` itself still reports the status the document declares.

### ODCS import message matches OpenDQV Cloud

An imported `allowed_values` rule now says "<field> must be one of the valid
values" (was "allowed values"), as OpenDQV Cloud does. Verdicts are
unchanged.

---

## [3.0.11] - 2026-12-04

### Suggested fixes on warnings

A warning flags a value for review; it never rejects the record. On the
banking starter's large-payment review flag (a warning-severity `max` rule),
the suggested fix said "Decrease the value to stay within the maximum". On a
money-laundering review threshold, that reads like advice to split a payment.
OpenDQV Cloud made this change first; Core now matches it.

- When a rule's effective severity is `warning`, its `suggested_fix` is:
  "This is a warning, not a rejection. Check the value: if it is wrong,
  correct it at the source; if it is right, see the rule's message for what to
  review." This applies on `/validate` and `/validate/batch`, including the
  `unique` batch post-pass. The exceptions are `regex`, `date_format`,
  `lookup`, `conditional_lookup`, `allowed_values`, `not_empty`,
  `not_empty_string`, `checksum` and `required_if`. Their advice is about
  format or presence, so they keep it at every severity. Any rule type added
  later gets the sentence on a warning.
- A value that is not a number on a numeric rule (`OPENDQV_TYPE_MISMATCH`)
  keeps its own advice at every severity, warnings included: "Send a number:
  a JSON number, or text holding a plain decimal such as 42, -1.50 or 2.5e3
  (spaces around it are ignored). Received <type>."
- Every rule type's advice now matches OpenDQV Cloud word for word. Advice no
  longer tells you to raise or lower a value, or to adjust figures until they
  fit. `min`, `max`, `range`, `compare`, `cross_field_range`, `field_sum`,
  `ratio_check` and `date_diff` now say to check the value and correct it at
  the source. `compare` no longer names the other field. `ratio_check`,
  `date_diff`, `conditional_lookup` and `geospatial_bounds` have advice for
  the first time. A `date_format` rule that declares its own layout now says:
  "Use the date layout this contract declares for the field (the error
  message names it)." A `regex` rule with a built-in pattern says "Provide a
  value in the <label> format." (negated: "The value must not be in the
  <label> format."), where <label> is the built-in's name with `_` and `-` as
  spaces. A negated custom pattern says the value matches a pattern the rule
  forbids, without quoting the pattern.
- Advice never quotes contract content. The fallback that repeated the first
  sentence of the rule's message is gone; only an unknown rule type returns
  no `suggested_fix` (null).
- On a warning outside that list, the rule explanation (`explain_error`, REST
  and MCP) ends with: "This rule is a warning: it flags the value for review
  and does not, on its own, reject the record."

### Starter library: corrected citations

A legal check of every regulatory citation in the starter messages found some
out of date or misleading. Examples: the FSCS deposit limit has been £120,000
since 1 December 2025, and the old banking message tied it to money-laundering
due diligence. The GDPR deadline is "one month", and UK GDPR now has Article
12A. Sulphites need declaring only above 10 mg/kg or 10 mg/litre. Some
standards claims could not be supported.

- Messages and descriptions change in `banking_transaction`,
  `eu_gdpr_dsar_request`, `eu_gdpr_processing_record`, `gdpr_dsar_request`,
  `gdpr_processing_record`, `hr_employee`, `logistics_shipment`,
  `manufacturing_iot`, `martyns_law_event`, `martyns_law_venue`,
  `ppds_menu_item`, `salesforce_contact` and `salesforce_lead`. No rule name,
  type, field, severity or threshold changes, so no verdict changes. Every
  contract stays at version 0.1.
- These contracts' content hashes and `library_manifest.json` digests change.
- `opendqv/contracts/library_source.json` carries the golden export's
  provenance: `export_ref` cloud-leads-2026-12-04, `library_version`
  2026.12.04.1.

### CLA signing

- Contributor Licence Agreement signatures are now recorded by the CLA
  Assistant Lite GitHub Action (`.github/workflows/cla.yml`). CLA.md described
  a CLA Assistant bot that was never connected; "How to Sign" now describes the
  action: the contributor comments the sign-off phrase on their pull request
  and the signature is committed to `signatures/version1/cla.json` on the
  `cla-signatures` branch. The terms of the CLA are unchanged (still v1.1).

### Trademark policy

- Added `TRADEMARKS.md`: the code is MIT-licensed; the OpenDQV name and logo are covered by the trademark policy.

### Documentation

- README, docs/index.md and llms.txt link the OpenDQV Cloud launch post (https://opendqv.com/blog/launch).

---

## [3.0.10] - 2026-11-26

### Documentation: OpenDQV, OpenDQV Core and OpenDQV Cloud

Docs only; no code, contract or behaviour change.

- The docs now name two products under one name. **OpenDQV** is the project,
  the GitHub organisation, the community, governance, the CLA, the logo and the
  contract family (OpenDQV contracts, contract format, rule types, error codes).
  **OpenDQV Core** is the open-source software in this repository (MIT,
  self-hosted). **OpenDQV Cloud** is the separate managed service at
  https://opendqv.com. Software-sense mentions of "OpenDQV" now say "OpenDQV
  Core"; renamed headings keep their old anchors. Code, identifiers, the
  `opendqv` package and the API's `service: "OpenDQV"` are unchanged.
- README, docs/index.md and llms.txt point to OpenDQV Cloud as the managed
  option; "(not yet publicly available)" is gone.
- "Community edition", "enterprise tier" and "Enterprise edition" are retired:
  OpenDQV Core is open source (MIT), maintained by BGMS Consultants Limited;
  OpenDQV Cloud is a managed service from BGMS Consultants Limited. The
  Postgres backend and federation pages now say what Core actually ships.
- llms.txt no longer presents Snowflake External Function packaging as
  available; it is planned (docs/roadmap.md).
- CLA v1.1: the example licence is MIT (under which OpenDQV Core is published)
  and the company name is written in full; the scope of the grant is unchanged.

### Changed: final pass before the OpenDQV Cloud launch

No verdict, rule, error code, HTTP status or API field changes. One response
message and some help text change; everything else is comments and docs.

- **`POST /federation/register` 501 body.** Status 501 and error code
  `federation_not_enabled` are unchanged. The message no longer promises an
  "enterprise federation tier" or automatic bootstrap (neither exists), and
  `docs` no longer links a domain the project does not own; it now points to
  `docs/federation.md`. The message is now: "Node registration is not
  implemented in OpenDQV Core. Setting OPENDQV_UPSTREAM only marks this node as
  federated in GET /federation/status; no registration or contract sync is
  performed." A test pins the body and checks that docs/federation.md shows it
  exactly; another fails if any tracked file links the unowned domain.
- **docs/federation.md says what Core ships:** the federation log and its read
  API, node status and health, and peer version comparison
  (`/federation/sync-status`). Registration, bootstrap, push/ack/commit
  propagation, isolation detection and the `OPENDQV_MAX_ISOLATION_HOURS` stop
  are not implemented; the "federation pair" walkthrough is replaced by a peer
  comparison walkthrough. Also noted: `sync-status` emits `sync_diverged`, which
  is not a webhook event you can register for, so no webhook receives it.
- **"Enterprise tier", "opendqv-enterprise", "commercial tier" retired in code
  comments and docstrings** (config, storage, node_health, worker_heartbeat,
  isolation_log, federation, clock_sync, mcp_server). Where a feature is not in
  Core they now say "not implemented in OpenDQV Core". The OpenAPI description
  (main.py), the CLI description ("OpenDQV Core CLI"), two analytics parameter
  descriptions and the `import-odcs --name` help (the default is the ODCS
  `name`, else `id`, not `info.title`) are corrected. The FastAPI title and the
  API's `service: "OpenDQV"` are unchanged.
- **Docs corrected to match the code:** observation mode (`valid` reports the
  real outcome; `would_have_failed` is `not valid`), iq_dimension_mapping (an
  unknown rule key is refused at load, not dropped), the Soda guide (no
  `export-soda` command; `/import/soda` request and response shapes), the
  ecosystem guide (`export-dbt` flags), the runbook (four lifecycle states,
  `POST .../status?status=`, token revoke body, `ghcr.io/opendqv/opendqv`),
  webhooks (payload fields; no secret header is sent), the data_contract issue
  template (no context-override checkbox), pre-namespace `core/`, `api/`,
  `security/` paths, lookup_file examples (`ref/...`), SEC-010 location, the
  federation rows in api_reference, and the FAQ test count.
- **Launch fixes:** "BGMS Consultants Limited" in full (README, CONTRIBUTING,
  llms.txt); production_deployment says Beta (as pyproject does);
  deployment_registry says MIT, self-hosted, with OpenDQV Cloud as a separate
  service Core does not depend on; roi_calculator drops a stale deployment
  claim.
- **Workbench:** the Federation page no longer says contracts are replicated
  across nodes; observation_mode.md drops its "Alpha feature" banner.
- **Links:** three broken in-repo anchors and four broken links in the Arabic
  quickstart fixed; the Arabic quickstart names the software OpenDQV Core.
- **CI:** the container-scan and Docker-publish builds no longer use the GitHub
  Actions layer cache, so the `apt-get upgrade` layer always runs fresh (a
  cached layer had kept libzstd1 CVE-2026-124851 in the scanned image).

---

## [3.0.9] - 2026-10-11

Messages only — verdicts and codes unchanged. Closes the conformance round with
the managed engine (Core 3.0.8 replayed green on all five layers; 213/213 on
the managed fixture).

### Fixed
- **`compare`: one check for a list or object in the rule's own field, before
  every branch.** It gets the typed "compares a single value" message whichever
  reading would apply; on 3.0.8 a declared date layout, `algorithm: semver`,
  the boolean guard (`[1] gt true`, which 3.0.7 kept on the plain message) and
  the unreadable-number guard (`[1] eq 1e400`) gave the rule's own message. The
  check sits straight after the counterpart-missing check, as on the managed
  engine, and after Core's stored-content unknown-operator path, which still
  does not judge. A collection in the counterpart keeps the rule's own message.

## [3.0.8] - 2026-10-11

Messages only — verdicts and codes already agree with the managed engine,
which has made its two 3.0.7 changes (own-field collection message, `1e400`
fails `compare`); its fixture is 213 rows, all passing on Core.

### Fixed
- **`compare` with `today` / `now` or `same_date`: a list or object in the
  rule's own field gets the typed "compares a single value" message.** These
  branches tried to read a date first, so `[1] gt today` and
  `[1] same_date "2026-01-01"` got the plain rule message, unlike every other
  operator. A collection in the counterpart keeps the rule's own message.
- **The type-mismatch message for a JSON number the engine cannot read.**
  `{"a": 1e400}` under `min` said "expected a finite numeric value, got
  infinity" — `1e400` is not infinity; the JSON parser made it so. It, and an
  integer beyond float64, now say `min rule on field 'a' expected a number it
  can read, got a number beyond the readable range` (both engines). A NaN says
  `… expected a number it can read, got NaN`.

### Conformance
- Shared fixture: managed rows 211–213 at lines 181–183 (183 rows) —
  `1e400 eq 1e400` and `1e400 neq 5` fail; `"1e400"` as text is text.

## [3.0.7] - 2026-10-10

Two follow-ups from the managed engine's replay of 3.0.6 (all five layers
green on v3.0.6; the managed fixture holds 210/210 on Core).

### Fixed
- **`compare`: a list or object in the counterpart fails with the rule's own
  message.** The typed "compares a single value" message names the rule's own
  field, so with the collection in `compare_to` it pointed at the wrong field
  (`"x" eq [1]`, array in `b`, said `compare rule on field "a" … got array`). A
  collection in the rule's own field keeps the typed message; verdicts and
  codes are unchanged. Matches the managed engine.
- **Shared fixture:** managed row 112's claim drops "(guard)" so the line is
  byte-identical with the managed fixture (claim text only; the probe does not
  read it).

## [3.0.6] - 2026-10-10

### Numbers, versions and booleans (aligned with the managed engine)

The managed engine's follow-up to 3.0.5. Where the managed engine's 3.0.5
behaviour was an accident rather than
a design, the managed engine was fixed and Core follows. The managed engine
passes all 210 rows of its fixture; on Core 3.0.5 exactly 16 were red. The
rows are mirrored byte-identical in `frozen/engine_semantics.jsonl` (125 →
180: managed rows 28, 37, 50 and 159–210 added, row 152 replaced). All 180
hold on the single path, on batch, and on batch beside a `None`, string or
blank sibling.

**Behaviour changes.** Replaying the v3.0.5 corpus shows 0 flips; the corpus
(324 records, messages included) is unchanged, and no bundled contract or
shipped example is affected.

- **A boolean in `compare` is its text, and has no order.** `gt` / `lt` /
  `gte` / `lte` with a boolean on either side fails; `eq` / `neq` compare
  `true` / `false` — `true eq true`, `true eq "true"` and `true neq 1` pass,
  `true eq 1` fails. This replaces 3.0.5's "every compare on a boolean fails".
- **`algorithm: semver` is SemVer 2.0.0.** semver.org's own grammar (after an
  optional lower-case `v`, ASCII digits only, white space around the value
  removed) and SemVer §11 precedence: a pre-release is below its release
  (`1.2.3-rc1` eq `1.2.3` now **fails**), pre-release identifiers compare
  numerically or in ASCII order, a longer set is higher, build metadata is
  ignored. `01.2.3`, `1.0.0-01`, `1.0.0-alpha_1`, `V1.2.3`, `1.2`, `1.2.3.4`
  and non-ASCII digits are not versions. This replaces 3.0.5's "pre-release
  and build parts are ignored". **`builtin:semver` is the same pattern** — it
  used `\d` and `\w`, which also accepted non-ASCII digits and `_`.
- **One number reader.** Text is a number only when, trimmed, it is a plain
  finite decimal — sign, digits, point and fraction, exponent, underscores
  between digits. `NaN`, `Infinity`, hexadecimal, `1e400`, thousands
  separators, currency symbols, inner spaces and non-ASCII digits (`float()`
  reads `١٢` and `１２` as 12) are not numbers: `min` / `max` / `range` give
  `OPENDQV_TYPE_MISMATCH`, the other numeric rules fail under their own code.
  `compare` now reads the text `"NaN"` / `"Infinity"` as text, like any other
  non-number (a JSON NaN or infinity still fails it).
- **`compare` never orders a number against a non-number.** `"abc" gt 5` and
  `5 lt "abc"` passed by character order; with `gt` / `lt` / `gte` / `lte`
  they now fail. `eq` / `neq` are unchanged; a declared date layout or
  `algorithm: semver` is decided first.
- **CSV cells are text; a blank cell is absent.** `opendqv validate-file` and
  the REST upload reader (`/validate/batch/file`, and the profiler upload,
  which shares it) read with `dtype=str, keep_default_na=False`. The REST
  reader parsed `0012345678905` as the integer 12345678905, so every GTIN with
  a leading zero failed its check digit; a blank cell was NaN and reported
  twice, and is now `""`, which is absent. **`NA`, `null` and `NaN` cells are
  now the text they spell**, not missing values. The profiler sees the same
  text cells (numeric text is still profiled as numeric); its blank cells are
  null, so `null_count` is now right and `top_values` leaves them out.
- **Checksums read ASCII only**, with no Unicode case expansion (`ß` is not
  `SS`). Already true on 3.0.5; managed rows 192–210 now guard it, and the
  "pending" note in 3.0.5's conformance doc is settled.

**Refused when a contract is submitted** (the 3.0.5 path: MCP draft, REST rule
add/update, `/import/*`, `opendqv fork`; `opendqv lint` reports
`CONTRACT_RULE_INVALID`; stored content loads with a warning and keeps its old
reading):

- a date `format` that reads one field twice — `%S%S`, `%Y-%m-%d%d`, `%Y %y`
  (both read the year), `YYYY YY`, `DD/MM/YYYY DD`. `MM/DD/YYYY HH:MM` is two
  fields (month, minutes) and is accepted. A stored one needs every occurrence
  to be a valid value; the last one decides.
- a `%`-format whose literal text has a letter run made wholly of human
  spellings, in any case — `%Y-MM-DD`, `%d/%m/yyyy`, `%YMMDD`. `strptime`
  reads those as the letters themselves, so the rule matches no date. A word
  such as `added` is a literal and stays accepted.
- `algorithm` other than `semver`; `algorithm` on any type but `compare`;
  `algorithm: semver` with `compare_to: today` / `now` or with
  `compare_op: same_date`.

## [3.0.5] - 2026-10-10

### The conformance sweep (aligned with the managed engine)

The managed engine and Core 3.0.4 were compared on 5,118 cases, each run four
ways: managed engine, Core single path, Core batch, and Core batch beside a
sibling record. Each gap was ruled under "the managed engine leads, Core
follows" and the 2026-10-08/09 date rulings. The managed engine shipped its
half first. 59 rows mirror its rows 100-158 byte-identical in
`frozen/engine_semantics.jsonl` (66 → 125). On 3.0.4, 36 were red on at least
one path (37 counting batch beside a `None` sibling); all 125 now hold on the single path, on batch, and on batch beside
a `None`, string or blank sibling.

**Behaviour changes.** These are deliberate. Replaying the v3.0.4 corpus shows
0 flips, and no bundled contract is affected.

- **Batch = single, by construction.** `validate_batch` now evaluates every
  rule type except `unique` per record, with the single-path handler on the
  raw record. Previously, native DuckDB/pandas branches re-implemented each
  handler on DataFrame cells that pandas had coerced (an integer column with
  a `None` gap became float, so `12` read `12.0`). That was the source of
  every single/batch split found: #203, `semver`, a lookup that silently
  skipped, condition text, the age add-on. Only the set-based `unique` stays
  in DuckDB.
  - The condition filter is now the single path's own test.
  - A checker that raises fails only that record (`OPENDQV_RULE_ERROR`), as
    on the single path. It used to fail every record in the batch.
  - Batch is 3.6× faster on the conformance corpus (25,000 records across
    five contracts: 4.4 s → 1.2 s): reading pandas cells one at a time was
    the cost.
- **A declared date format reads one exact shape (§1).**
  - Every directive is fixed width: `%Y` four digits; `%y %m %d %H %M %S`
    two; `%f` one to six, after the format's own `.` or `,`.
  - Every other character is itself, exactly once: one space is one space,
    a tab is not a space, and case counts.
  - The calendar is checked after the shape, and years run 0001-9999.
  - So `1/02/2026` is not `%d/%m/%Y`, `8:05` is not `%H:%M`, and `10/01/90`
    is not `%d/%m/%Y`. Closes #203, where batch read `90` as the year 0090.
  - A repeated directive (`%S%S`) is read at each occurrence; it used to
    raise.
  - The two legacy Go layouts (`2006-01-02` and
    `2006-01-02T15:04:05Z07:00`) are read as aliases in stored contracts.
  - Fractions are read to microseconds, a known Core limit; the managed
    engine reads to nanoseconds.
- **Absence, lists and objects (§3).**
  - An empty `[]` or `{}` is absent: only a presence rule runs on it, and
    `not_empty` and `required_if` report it.
  - A non-empty list or object is not text. `regex`, `allowed_values`,
    `forbidden_values`, `lookup` (without `all_of`), `conditional_lookup`,
    `conditional_value` and `compare`'s text fallback fail it under the
    rule's own code, with `<type> rule on field "<f>" compares a single
    value, got array|object — send a string, number or boolean`. A
    collection is never rendered as text. 13 messages in Core's corpus
    changed this way; no verdict or code moved.
  - Conditions and `required_if`/`forbidden_if` triggers compare text as
    written. A missing or null field, or a list or object, matches no
    `value` and differs from every `not_value`, and `""` matches only `""`.
    The single path used to apply a `value: ""` condition to a record that
    lacked the field.
- **Numbers and text (§4).**
  - A JSON boolean is not a number on any numeric rule (`OPENDQV_TYPE_MISMATCH`,
    or the rule fails). It used to read as 1. A `compare` with a boolean on
    either side fails, whatever the operator.
  - An integer beyond float64 is a type mismatch on both paths. It used to
    raise `OPENDQV_RULE_ERROR` on the single path and `OverflowError` on
    batch.
  - NaN and infinity fail every numeric cross-field rule. A NaN operand
    used to pass `field_sum`. `compare` never reads NaN, infinity or an
    integer beyond float64 as text: the rule fails.
  - One text rendering on every text surface: `true`/`false`, `12.0` → `12`,
    integers keep every digit.
  - White space is Unicode White_Space: U+001C-U+001F are not white space,
    so `"\u001c"` is present.
- **Cross-field rules (§5).**
  - `field_sum` and `ratio_check` judge their operands whenever the rule
    applies. Their own `field` is attribution only, and its absence used to
    skip the rule, a silent pass. An absent operand still fails.
  - `same_date` fails on an operand it cannot read as a date ("unreadable
    fails"). It used to treat that as not applicable.
  - `compare_to: today` compares calendar dates, so a timestamp stamped
    today is no longer "after today". `now` is the instant. A value that is
    not a date fails either.
  - `algorithm: semver` compares the numeric major.minor.patch triple, with
    pre-release and build parts ignored, on both paths. A value that is not
    a version fails.
- **Checksums (§6).**
  - New: `luhn`, `figi_luhn` and `verhoeff`, making the managed engine's
    eleven.
  - A value under two characters fails.
  - `vin_mod11` reads ASCII digits: a superscript digit used to raise on
    the single path.
  - Non-ASCII digits elsewhere wait on the numbers hand-over.
- **`max_length: 0` means zero** (§7). The single path used to read it as no
  limit.
- **A lookup whose file cannot be read fails closed** on both paths. Batch
  used to skip it. In a batch, a lookup's reference set (or its load failure)
  is fetched once per batch, not once per record.

### Refused when a contract is submitted (§2); stored contracts still load

`core/submission.py` holds what the managed engine refuses at create (422
`contract_rule_invalid`):

- an unknown `compare_op`;
- a condition with both `value` and `not_value`, or a null one;
- `negate: true` on anything but `regex`;
- an `equals:`, null or missing trigger value;
- a date format with an unsupported directive (`%b %z %j %p %c %T %-d …`),
  no directive, `%f` not after `.` or `,`, white space around it, or a
  legacy Go layout;
- `range` missing a bound;
- `regex` without `pattern`;
- an empty `allowed_values`;
- `lookup` without `lookup_file`;
- `checksum` without an algorithm, or with an unknown or odd-case one;
- a string-typed numeric bound.

These are refused on MCP `create_contract_draft`, the REST rule add/update
routes, `/import/*` and `opendqv fork`. `opendqv lint` reports them as
`CONTRACT_RULE_INVALID` errors.

**Stored YAML still loads**, with a warning and its old reading: a refusal at
load would delist a contract at boot. This is the opposite of 2.8.0's choice
for unknown rule types (refused at load), on purpose: these shapes have a
defined, if useless, old reading, while an unknown type has none. No bundled
contract or example carries one.

The GX, dbt, CSV and OTel importers emitted a one-bound `range`; they now
emit `min` or `max`.

---

## [3.0.4] - 2026-10-09

### The age add-on: absence skips, unreadable fails (aligned with the managed engine)

A value that is there but cannot be read fails every rule and add-on asked to
read it; only a presence rule reports absence. `min_age` / `max_age` now
follow this on any carrying rule, on both paths. This reverses the 2.8.0
change that made the add-on **skip** a value it could not read as a date. That
change copied the batch SQL's `__d__ IS NOT NULL` for single/batch parity; it
was never a product decision. Every other date reader (`date_diff`, a
layout-declared `compare`, `age_match`, `min`/`max`/`range`) already failed on
an unreadable value.

- **Now fails:** a present value the add-on cannot read, under the carrying
  rule's code and message. The add-on reads with the rule's own `format`, else
  the field's declared layout, else the ISO surface (3.0.3). Example: a
  `not_empty` dob with `min_age: 18` and `"not a date"`, the number
  `19900101`, or `2024-01-10 00:00:00`. Beside a `date_format` rule that also
  cannot read it, both report (as `date_diff` beside a `date_format` already
  did).
- **Unchanged:** an absent or blank value is skipped (D6). A `date_format`
  carrier still fails first under its own check, so its add-on adds nothing
  new. Neither bundled contract with an age add-on is affected: both carry it
  on a `date_format` rule that declares its format.
- **Fixed — a conditional carrier's add-on honours the condition on the single
  path.** It ran whenever the rule itself returned no failure, and "condition
  not met" also returns none. So an inapplicable `date_format` rule's
  `min_age` still judged the value: an under-age dob failed on the single path
  and passed on batch. Batch already scoped it.
- **Batch:** the age SQL now selects `__d__ IS NULL OR (…)` (present rows only,
  as before). The per-record paths call the single path's `_check_age`.
- 8 rows added to `frozen/engine_semantics.jsonl`, mirroring the managed
  engine's rows 92–99 (66 rows). On v3.0.3, rows 92, 93, 94 and 96 fail on both
  paths and row 98 on the single path; without the condition fix, rows 98–99
  and the 3.0.3 `min_age` rows (managed 49–50) fail on the single path.
- Docs: `min_age` / `max_age` are keys on a `date_format` rule **or any rule**
  (`README.md`, `CLAUDE.md`, the `RULE_TYPES` note and the unknown-type hint in
  `Rule()` and the linter said `date_format` only);
  `docs/rules/core_rules.md` states the ruling.

---

## [3.0.3] - 2026-10-09

### One date reader (aligned with the managed engine)

With no `format` declared, every rule that reads a date — `date_format`,
`compare`, `date_diff`, `age_match` and the `min_age`/`max_age` add-on, on the
single and batch paths — now reads exactly one surface: an ISO 8601 date
`YYYY-MM-DD`, optionally followed by `Thh:mm:ss`, an optional fraction of any
length after either ISO 8601 decimal sign (`.` or `,`), and an optional `Z` or
`±hh:mm`. This is what the docs and the `_parse_date` docstring
already claimed; the code did not do it.

- **`date_format` now accepts** `…Z`, `…+01:00` and fractional seconds with no
  `format` declared. It used to accept only `YYYY-MM-DD` and a naive
  `YYYY-MM-DDThh:mm:ss`, while `date_diff` and `compare` on the same contract
  read all of them.
- **Tightened — now refused where it used to be read as a date:**
  - an unpadded `2026-1-10` by `date_format` (`strptime` let it through);
  - a space-separated datetime (`2026-01-10 08:00:00`), a basic-format
    `20260110`, a week date, `T08:00` without seconds, and a colon-less
    `+0100` offset, by `compare` and `date_diff` (`fromisoformat` alone read
    them). A `compare` whose operands are not both dates compares them as text,
    as before; a `date_diff` fails on an unreadable operand, as before.
  - `T24:00:00`, second `60` and a `+24:00` offset, on every path.
  - None of the bundled contracts' corpus records carries these shapes: replay
    against v3.0.2 shows 0 flips.
- **Age rules with no declared layout** read the ISO surface too. A `Z` date of
  birth used to fail `age_match` and be skipped by `min_age`/`max_age` on the
  single path, while the batch path's `TRY_CAST AS DATE` judged it.
- **Batch:** with no `format`, `date_format` and the age add-on are evaluated
  per record with the single path's reader. No DuckDB cast reads exactly this
  surface: `TIMESTAMPTZ` accepts a space separator, `+0100`, `2026-1-10` and
  `T24:00:00`.
- A declared `format` is unchanged: the only shape, with no ISO fallback.
- **Library:** the three format-less timestamp rules now say "must be an ISO
  8601 date or datetime (e.g. 2026-01-10 or 2026-01-10T08:00:00Z)":
  `consent_timestamp` in `gdpr_processing_record` and
  `eu_gdpr_processing_record`, and `event_timestamp` in `technology_event`.
  Only `error_message` changed; `library_sha256` is `861d514b…`, matching the
  managed engine's export. These three contracts' `content_hash`,
  `entry_hash` and `rules_sha256` move as a result. The 3.0.0 golden-hash pin
  (`tests/test_v3_golden_hashes.py`) names them with the reason and asserts
  that nothing else moved since 2.10.5.
- 33 rows added to `frozen/engine_semantics.jsonl`, mirroring the managed
  engine's rows 59–91. The managed engine replays the file identically.
- `docs/rules/core_rules.md` § date_format was rewritten: it still listed
  `DD/MM/YYYY` and `MM/DD/YYYY` fallbacks that were removed in CRT173.

---

## [3.0.2] - 2026-10-08

### Dates ignore the white space around them (aligned with the managed engine)

A rule that reads a value as a number, date or checksum ignores the white
space around it; a rule that judges the text as written (`regex`,
`allowed_values`, `forbidden_values`, `lookup`, `conditional_value`, the
length rules, and a string `compare`) still sees the padding. Numbers already
worked this way; dates now do on every path. A space *inside* a date is still
not a date, and a `regex` still refuses a trailing newline (2.10.4). An author
who needs a date's exact shape adds a `regex`, as the DORA contract does.

- **`date_format`, single-record path.** `" 2026-01-10 "` failed here and
  passed in batch (DuckDB's `TRY_STRPTIME` already tolerated the padding).
  Both paths now pass it, with or without a declared `format`, including the
  `min_age`/`max_age` add-on.
- **`compare` on dates without a declared layout** (single and batch). A
  padded date was compared as text, so `" 2026-01-11\n" gt "2026-01-10"` and
  `" 2026-01-10" eq "2026-01-10"` both failed. Both operands are now read as
  dates when both are dates; otherwise the text comparison is unchanged.
- **`compare` with `same_date`** (single and batch). A padded operand was not
  recognised as a date and the rule silently skipped, so a padded T+0
  mismatch passed. It is now read as a date and judged (confirmed on the
  managed engine).
- `date_diff`, `age_match` and `compare` with a declared layout already trimmed.
- Eleven rows added to `frozen/engine_semantics.jsonl`: the managed engine's
  rows 51–58, one pinning that a non-date `compare eq` still sees padding, and
  two for `same_date`. The managed engine replays the file identically
  (verdicts and exact codes); the `same_date` cases were confirmed on it live.

---

## [3.0.1] - 2026-10-07

### Audit chain — `opendqv audit-verify` passes on the chains the engine writes

- **The verifier left `strict_schema` / `allowed_fields` out of the hash.**
  CRT180 (2.5.0) put them in the hash domain, but `audit-verify` never read
  them, so every strict contract was reported as `hash MISMATCH`. A fresh
  database of the bundled library failed verification (6 strict contracts).
  The verifier now reads both columns; a database last written before 2.5.0,
  which lacks them, is still verified.
- **History rows are append-only again.** The v2.3.17 F-C invariant (at most
  one ACTIVE row per version) was enforced by rewriting the older row's
  `status` to `archived` in place. `status` is hashed, so every same-version
  re-record broke the chain. Stored rows are no longer rewritten. History
  readers (both the SQLite and Postgres backends) report a superseded ACTIVE
  row as `archived` and carry the stored, hashed value as `recorded_status`
  (also on `GET /contracts/{name}/history`). The Postgres backend never
  demoted at all, so it now applies the invariant too.
- **Rows already demoted by an older engine** are verified against the
  recorded `active`, and reported by name and count. Any other edit to a row
  (description, any other status change, the strict flag) still fails the
  chain.

### Contracts — a draft rule edit no longer loses the contract

- **A rule change on a draft bumps its version, but the registry kept the
  contract under the old version.** `get(name, new_version)` returned nothing
  and the old version still resolved to the edited contract (since 2.x). The
  registry is now re-keyed with the new version when the draft's YAML is
  re-written (#196).

---

## [3.0.0] - 2026-10-07

### BREAKING — `contexts:` and the `contract:` wrapper are refused (aligned with the managed engine)

Cloud leads and Core follows: Core now refuses exactly what OpenDQV Cloud
refuses, with the same error codes. **This release deliberately skips the
usual deprecation cycle** — there is no 2.x release that warns first. There
are no known users of either feature (Pilot ruling: zero users → align the
engines now).

**`contexts:` is removed.** A contract that carries a `contexts:` block — any
value, including `{}` or `[]` — is refused on every way in: file load (the
file is reported in `load_failures` and the other contracts load), the
`/import/*` endpoints (HTTP 422, nothing written), `opendqv fork`, and
`opendqv lint` (`CONTRACT_CONTEXTS_UNSUPPORTED`). A bare `contexts:` with no
value is tolerated. The refusal reads:

> contract_contexts_unsupported: This contract declares a 'contexts' block, which OpenDQV Core does not support. Remove the 'contexts' block, or publish one contract per context (e.g. 'salesforce_lead_web_form') so each has its own version history and audit lineage.

To migrate, copy the contract as `<contract>_<context>` and fold that
context's overrides into its rules (`docs/contexts.md`).

`context` on `POST /validate` and `POST /validate/batch` (REST, MCP
`validate_record` / `validate_batch`, the SDK client) **stays, as a tag
only**: it is recorded with quality stats, the audit event and metrics, and
it never changes which rules run. Removed with the overrides:

- the `?context=` parameter on `GET /contracts/{name}`,
  `GET /contracts/{name}/jsonschema`, `POST /generate`, `GET /export/gx/{name}`,
  `GET /export/odcs/{name}` and `POST /validate/batch/file`; the `context` key
  on the `/generate` response and in the exported GX suite's `meta`;
- GraphQL `contract { contexts }` and the `context` argument of the
  `validate` / `validateBatch` mutations;
- MCP `get_contract.context` and `get_contract_jsonschema.context`, in both
  `opendqv/mcp_server.py` and `opendqv_mcp_proxy.py`;
- the CLI `--context` flag (validate, validate-file, export-gx, export-odcs,
  export-dbt, generate) and `LocalValidator.validate/validate_batch(context=)`;
- `context_warning` on validate responses and the undeclared-context 404;
- the `contexts` field on the contract detail and as-of responses;
- internals: `get_rules_with_context`, `get_rules_with_context_status`,
  `_check_contexts`, `UnknownContextError`, the `ctx_` rule-name heuristics in
  monitoring (and the `registry=` argument of
  `hydrate_stats_from_persistent_store`), and the worst-case-across-contexts
  severity walk;
- `examples/contexts/` and the context tests.

`effective_rule_hash` is kept; it now always hashes the contract's own rules.

**The `contract:` wrapper is removed.** A contract YAML document is flat —
`name`, `version`, `rules` and every other contract field are top-level keys.
A file with a top-level `contract:` key is refused on the same paths, before
the contexts check:

> contract_envelope_unsupported: contract YAML uses the legacy top-level 'contract:' wrapper — remove the wrapper so name/version/rules are top-level fields.

To migrate, delete the `contract:` line and dedent everything under it one
level. All 41 bundled contracts, the examples and the docs are converted
(content unchanged — `library_manifest.json` is byte-identical), and every
writer (draft creation, rule mutations, lifecycle transitions,
`create_version`, the eight importers, the profiler, the onboarding wizard,
`opendqv fork`) emits the flat document. The flat parser takes `name:` from
the document and falls back to the file stem — a 2.x flat ("legacy") file was
always keyed by its stem, so a flat file whose `name:` differs from its
filename now loads under its `name:` (`opendqv lint` reports
`FILENAME_NAME_MISMATCH`; the 14 starter templates in
`examples/starter_contracts/` that differed now declare their stem). Because
the name comes from the document, two files declaring the same name and
version are no longer silently shadowed: the first file (sorted) loads and
the other is reported in `load_failures`. `opendqv fork` re-parses its output
and refuses rather than write a file whose top-level `name:` it failed to
rewrite. The check runs once, at the
shared parse point (`check_contract_keys` in `opendqv.core.contracts`):
wrapper, then contexts, then unknown keys. `DOCUMENT_KEYS` is gone.

**No hash moved.** The hash payload keeps the contexts slot, passing the
constant `{}`; the history `contexts` column stays and is written as `'{}'`;
`library_manifest.json`'s `rules_sha256` keeps `"contexts": {}`. A new golden
test (`tests/test_v3_golden_hashes.py`, fixture generated on the v2.10.5 tag)
pins `content_hash`, `entry_hash`, `effective_rule_hash` and `rules_sha256`
for every bundled contract: 2.10.5 = 3.0.0. Stored history rows that carry a
contexts block still verify (`opendqv audit-verify` hashes the stored column)
and still load: the rebuilt contract drops the block and a warning is
logged. On the first boot of 3.0.0 over a database whose latest row for a
contract carries a non-empty contexts block, that contract records one new
history row (its contexts now read `{}`) — expected, and correct. Because
that row has the same version, the prior ACTIVE row is demoted to
`archived` in place, and `status` is inside the hash domain, so
`opendqv audit-verify` then reports `hash MISMATCH` on that older row. This
is the existing same-version demotion behaviour (2.10.5's own verifier
reports it after any same-version edit of an ACTIVE contract), not a hash
moved by 3.0.0; it does not affect the bundled library, none of which ever
carried contexts.

---

## [2.10.5] - 2026-09-29

### Docs — bundled-contract examples cite version 0.1

Every bundled contract was reset to 0.1 in 2.10.3, and a caller pinning a 1.x
version now gets 404, so the example responses in the Salesforce guide, API
reference, docs index, LLM integration, MCP and webhooks pages show `0.1`
for bundled contracts instead of the `1.0` / `1.1` / `1.2` that no longer
exist. Docs only; no engine change.

---

## [2.10.4] - 2026-09-29

### Engine — a trailing newline no longer satisfies a pattern ending in `$`

A regex rule is an unanchored search in both engines, but Python's `$`
(without MULTILINE) also matches just before a final `"\n"`, while the RE2
reference reading of `$` is the end of the value only — so `^[0-9]{13}$`
accepted `"1234567890123\n"` here and rejected it everywhere else. Core now
rewrites `$` to `\Z` when it **compiles** a rule's pattern
(`re2_end_anchor` / `compile_rule_pattern` in `opendqv.core.rule_parser`; all
three compile sites route through it, and the batch fallback now expands
built-in aliases first, as the single path always did). A backslash-escaped
`\$`, a `$` inside a character class, and any pattern that turns MULTILINE on
with an inline flag are left alone. The rewritten form is internal only:
`rule.pattern`, library digests, contract serialisation, the explainer, JSON
Schema, MCP and every exporter keep the authored string, and the dbt exporter
no longer reads the compiled form. The Spark push-down emits `\z` (Java's
absolute end) for the same reason; JS targets and JSON Schema are unaffected.
A `trailing_newline_probe` row now joins the conformance corpus wherever a
contract has a `$`-anchored pattern, so every engine that replays the corpus
is held to the same reading.

---

## [2.10.3] - 2026-09-29

### Library — portable patterns, name rules for every script, every contract at 0.1

**Regex patterns now mean the same in every engine.** `\w`, `\d` and `\s` are
Unicode-aware in Python's `regex` module and ASCII-only in RE2 and several other
engines, so one pattern could accept a value in one engine and reject it in
another. The library now spells classes out: `\d` → `[0-9]`; `\s` → a literal
space where a space is meant, and the full `[\t\n\f\r ]` set in negated classes
and free text; `\w` → `[A-Za-z0-9_]`. For users of this engine that means:
non-ASCII digits (Arabic-Indic, fullwidth …) and non-ASCII spaces (no-break
space, line separator …) no longer satisfy digit and space positions; a tab,
newline, carriage return or form feed no longer counts as a space in codes,
postcodes and phone numbers; and the DSAR email rules now accept a vertical
tab or no-break space inside an address, as the ASCII engines always did.

**Name rules accept names in any script.** `salesforce_contact`'s
`first_name_format` / `last_name_format` refused names such as Søren, Łukasz,
Nguyễn, Иван or 李 in some engines, and O’Brien (curly apostrophe) in all of
them. They now list what a name may not contain (digits, `_`, symbols and
control characters, U+0000–U+001F and U+007F–U+009F), so every script, accent,
combining mark and apostrophe passes, and they are warnings rather than errors.

**Every bundled contract is version 0.1**, including `universal_benchmark` and
the `examples/contexts/` overlays, matching the upstream library.

---

## [2.10.2] - 2026-09-28

### Library — `salesforce_contact` 1.2: a contact's account is `AccountId`

Salesforce's Contact object has no `AccountName` field; a contact's company is
the lookup field `AccountId`. The warning rule that flags orphan contacts
(`account_name_not_empty` on `AccountName`) is now `account_id_not_empty` on
`AccountId`, so a record built from Contact's own fields can satisfy it and a
field mapping generated from the contract no longer leaves it unmapped. The
rule's intent and severity (warning) are unchanged. The contract's rules
digest changes and `library_manifest.json` is regenerated.

---

## [2.10.1] - 2026-09-28

### Docs — Salesforce: a synchronous callout from an Apex trigger does not run

`docs/salesforce_integration.md` presented an HTTP callout from a Before trigger
as tested and working (2026-03-17). Salesforce refuses synchronous callouts from
triggers before the request leaves the platform
(`System.CalloutException: Callout from triggers are currently not supported`);
the managed-engine team reproduced the refusal through four entry points on
2026-09-26 and in a second org in May, and the March result could not be
reproduced with a trigger. The guide now carries the correction at the top,
keeps the section for the record with the observed behaviour of each
exception-handling shape (none of which validates anything), and replaces it
with the patterns that do work: a Screen Flow or Lightning component calling
the endpoint before the record is created (blocks, for saves through that
path), and an `after insert, after update` trigger handing records to an
`@future(callout=true)` audit (every source, never blocks). Push-down Apex is
unaffected — it makes no callout.

Two facts about Core's surface pinned in the guide and by tests:
- **The API serves OpenAPI 3.1**, which Salesforce External Services does not
  accept. OpenDQV now ships `docs/salesforce/opendqv-validate-openapi-3.0.json`,
  an OpenAPI 3.0 description of `POST /api/v1/validate` alone;
  `tests/test_salesforce_openapi_spec.py` pins every field in it to what the
  API accepts and returns.
- **The batch route has no per-record id.** `record_id` exists on the
  single-record route only (echoed); batch results are keyed by submission
  `index`. The after-save audit section says which to use and how to join.

The UI's Integration Guide snippet, the generated-Apex header comment and the
docs index no longer point at the trigger-callout pattern.

---

## [2.10.0] - 2026-09-12

### ODCS v3.2.0 — the import door opens

The managed engine reads and writes ODCS v3.2.0 (released 2026-09-08) and the
Data Contract CLI 1.2.0 stamps `apiVersion: v3.2.0` on everything its importers
write, so a Core that stopped at 3.1.0 refused both — and 3.2.0 constructs are
schema-invalid under 3.1.0, so there is no downgrade path. 3.2.0 is additive
over 3.1.0 plus one loosening, so the door is small.

- **`v3.2.0` accepted**, alongside v3.0.x and v3.1.0. Top-level `status` is
  optional in 3.2.0; a document without one imports as `draft`.
- **Property-level `enum`** (a list of `{value, id?, label?, description?,
  tags?}`) becomes `allowed_values` from each entry's `value` — labels, ids and
  descriptions are governance metadata, not values. Precedence, matching the
  reference CLI: `enum`, then the CLI's `logicalTypeOptions.enum` shim (an
  extension the 3.2.0 schema itself rejects — noted in `import_notes`), then
  the `invalidValues.validValues` library twin. **One `allowed_values` rule per
  property**: a document carrying both an `enum` and the old twin is read once,
  never double-counted.
- **`logicalType: map` and `logicalType: vector`** contribute no rules and the
  property is named in `skipped_checks` — honour or reject, never silently
  drop. Nothing on such a property is read, including a `custom/opendqv` twin.
- An import that derives **no rules at all** — every property built from
  constructs OpenDQV cannot read — says so in `import_notes` rather than
  returning a silently empty contract.
- **`context`, `synonyms`, `deprecated`, `semanticType` accepted silently**: no
  rule, no skip entry, no warning. They are documentation and modelling
  metadata with no record-level meaning; `semanticType` is a closed enum
  (`column` | `measure` | `dimension`) and a `deprecated` element never moves
  contract status.
- **Export stays v3.1.0-shaped.** Every construct OpenDQV emits exists
  unchanged in 3.2.0 (the `invalidValues` library metric included) and `v3.1.0`
  is still in the standard's `apiVersion` list, so a 3.2.0 reader accepts it.
  The exports are now validated against **both** vendored schemas.
- Not implemented, deliberately: `context.constraints` enforcement, `${VAR}`
  interpolation, vector arithmetic.

Tests validate every 3.2.0 document against the **official** vendored 3.2.0 JSON
schema before importing it, so a passing test cannot rest on an invented shape
(the CRT179 lesson). Writing them caught four shapes this engine had guessed
wrong: `logicalTypeOptions.enum` is not schema-valid, `context` is a document
and object construct rather than a property one, `synonyms` entries are objects
rather than strings, and `logicalType: map` requires a `map` block.

### A contract may carry an `odcs:` passthrough block

A contract written by the managed engine may carry a top-level `odcs:` block —
opaque maps of the ODCS sections that engine does not enforce. Core **carries it
verbatim** rather than refusing the file: refusing would mean Core could not
load a contract written by the other engine at all, which is the opposite of the
parity the bundled library is mirrored for, and unlike a misspelt key (2.9.0)
this is a recognised block rather than a typo that silently does nothing. It
loads, it is preserved verbatim on every write (the value is carried
unchanged; the file itself is re-serialised as always), it contributes no
rules, and it sits
outside the contract hash domain — it cannot change a verdict, so it must not
change a contract's identity. `opendqv lint` reports `ODCS_BLOCK_NOT_ENFORCED`
(info) and the loader logs it once per file.

---

## [2.9.1] - 2026-09-07

### D12 addendum — boolean rendering on `allowed_values` / `forbidden_values`

Found by the managed-engine maintainer while probing 2.9.0: Core rendered a
JSON `true` as `True` (Python's `str`), the managed engine as `true` (the
JSON spelling the record carried), so `allowed_values: ["true"]` on a
boolean field passed there and failed here, and `forbidden_values: ["true"]`
the reverse. Both engines now render a boolean as its JSON spelling,
lowercase `true`/`false`, on both set rules. List `true`/`false` in the
contract; `"True"` no longer matches a boolean (it still matches the string
`"True"`). Two fixture rows pin it on both engines.

---

## [2.9.0] - 2026-09-07

### New rule type: `forbidden_values` (both engines)

Placeholder junk in mandatory fields (`N/A`, `12345`, `test@test.com`,
`asdf`) passes `not_empty` and often `regex`/`date_format`; the honest rule is
a negative set, and neither engine had one (`negate` is regex-only). The
exact sibling of `allowed_values` with the sense inverted, requested by the
managed-engine maintainer (2026-09-06) and shipped on both engines so the
mirrored library can use it: a **present** value equal to any listed value
fails; absence/blank is not a violation; exact rendered-text match,
case-sensitive, no trimming; code `OPENDQV_FORBIDDEN_VALUES_<RULE_NAME>`;
both paths; linter `FORBIDDEN_VALUES_EMPTY` (with a hint when the values were
listed under `allowed_values`); explain offers the set as invalid examples
only; JSON Schema `not: {enum}`; ODCS custom twin only (never `validValues`),
dimension conformity; MCP constraint exposure; SQL push-down `IN (...)`.
`RULE_TYPES` 24 → 25. Six managed-engine fixture rows added to
`frozen/engine_semantics.jsonl`.

- **D12 — numeric rendering, resolved deliberately for BOTH `allowed_values`
  and `forbidden_values`:** a record value is compared by its rendered text,
  and an integral float now renders without the trailing `.0` (`99999.0` →
  `99999`), matching the managed engine's shortest float rendering. Until
  2.8.0 Python's `str(99999.0)` was `99999.0`, so a JSON `99999.0` did not
  match a listed `"99999"` on Core while it did on the managed engine — a
  pre-existing divergence on `allowed_values`. Verdict change: only where a
  contract lists an integral value and a producer sends it as a float. Row 5
  of the maintainer's fixture holds as written; an `allowed_values` twin row
  pins the positive side.

### Unknown rule keys and unknown contract keys are refused at load

Requested by the managed-engine maintainer (2026-09-06); the same class as
the unknown-type silent pass 2.8.0 closed, one level down. pydantic's default
`extra="ignore"` let `date_diff_feild: start` load as a rule with no
counterpart that never fired, and `banana: 7` load clean. Both engines now
refuse the key; Core refuses at load (files under version control), the
managed engine at submission.

- **Rule level:** a key the engine does not read is refused when the rule is
  built — every path (stored YAML, REST, MCP, importers, context overrides).
  The message names the rule, each unknown key and the nearest known key
  when the miss is a typo (same letters ignoring case and underscores, or a
  couple of single-character edits): `rule "span": unknown key
  "date_diff_feild" (did you mean "date_diff_field"?) — this engine does not
  read it, so it would change nothing; remove it or fix the spelling. Known
  keys: …`. Only the rule's own keys are checked: the values of `condition`
  (its own closed vocabulary since 2.6.0), `required_if`, `forbidden_if` and
  `provenance` are the author's maps and are never walked. YAML merge keys
  and anchors keep working; an aliased rule still has its keys inspected.
- **Contract level:** an unknown key in the `contract:` block, an unknown
  top-level document key (a holder key for YAML anchors counts — put anchors
  inline on the first rule that uses them), and the legacy flat document are
  refused the same way. `CONTRACT_KEYS` / `RULE_KEYS` are the shared sets.
  The field-keyed onboarding format keeps its own vocabulary and is not
  checked.
- **Stored vs submitted (Core's answer, as for unknown types):** a stored
  file with an unknown key fails to load; the log names the file, the rule
  and the key; the contract is absent — nothing is served with a rule
  silently missing. `opendqv lint` reports `UNKNOWN_RULE_KEY` /
  `UNKNOWN_CONTRACT_KEY` (errors) with the same hint. Every bundled contract
  and every example loads clean under the check.
- **Attestation keys round-trip (found by the sweep):** the fresh-file
  serialiser (`create_draft`, `create_version`, imports) wrote `proposed_by`
  / `proposed_at` but dropped `approved_by`, `approved_at`, the rejection
  trail, `owner_email`, `owner_team`, `asset_id`, `sensitive_fields` and
  `contexts` — every attribute the loader reads is now written back when
  set. ODCS export carries the four attestation keys as `opendqv.<key>`
  custom properties and import reads them, so the trail survives the round
  trip. (Draft saves and lifecycle transitions patch the file in place and
  never lost them.)

---

## [2.8.0] - 2026-09-05

**Unknown rule types are refused at load — on both engines the same day.**
Decision (Pilot / managed-engine maintainer, 2026-09-03): a typo in `type:`
loaded as a disabled rule that passed every record — the same silent-pass
class closed for `condition:` keys in 2.6.0. "Forward-compatible" is the
argument for passing silently, and with two engines it is the argument
against: an older engine would show green on records a newer one rejects.
Honour or refuse, never silently drop.

- `opendqv.core.rule_parser.RULE_TYPES` is the closed set. `Rule()` raises
  `ValueError` naming the known types for anything else (`min_age` /
  `max_age` get a hint: they are keys on a `date_format` rule, not types).
  The validator asserts its dispatch table equals the set at import; the
  linter's `UNKNOWN_RULE_TYPE` check reads it (closes #163 — the linter used
  to know `min_age`/`max_age` and not `conditional_lookup`).
- Every entry path refuses: REST `POST/PUT /contracts/{name}/rules` → 422,
  MCP `create_contract_draft` → error envelope, all importers incl. ODCS
  `custom/opendqv` implementations → 422, and **stored YAML**.
- **Stored vs submitted (Core's answer):** a stored contract file with an
  unknown type **fails to load at startup**, exactly like any other invalid
  rule (bad regex, bad condition key) — the refusal is logged with the file
  and the offending type, the contract is absent (validate → 404), nothing
  is served with a rule silently missing. Run `opendqv lint` before deploy;
  the bundled library is gated by `tests/test_contract_linter.py` and the
  starter templates by `tests/test_starter_templates_load.py`. (The managed
  engine refuses at submission and loads already-stored content leniently
  with a journal warning — its tenants have live content; Core's contracts
  are files under version control.)
- Engine fallback: a `Rule` that bypasses the model and reaches the
  validator with no handler now fails the record with `OPENDQV_RULE_ERROR`
  instead of passing it.
- **`contexts:` overrides are constructed at load** (blind review): an
  override naming an unknown type used to pass silently and, with the gate
  alone, would have failed every request naming that context. The loader
  now builds each context's merged rules once; a bad override refuses the
  file with the context named. `opendqv lint` checks override types too.
- **Historical snapshots (blind review):** a snapshot recorded by an older
  release that carries a now-refused rule is preserved in history but cannot
  be replayed by this engine — `?hash=` / `as_of` return **409
  `SNAPSHOT_RULE_REFUSED`** (REST) or the matching MCP error envelope, never
  a 500 and never a silent pass.
- `POST /contracts/reload` returns `failed: [{file, error}]` for every file
  that did not load, so a refused stored contract is visible in the response
  and not only in the server log.
- UI rule-type dropdown no longer offers `email`/`url` (never rule types;
  they were saved as a silent pass).

Tests: `tests/test_unknown_rule_type_fail_closed.py` (model, REST, MCP,
ODCS, stored-YAML load, linter/validator/model set equality). Three older
tests that built rules with made-up types (`age`, `min_age` as a type) were
passing only because of the silent pass; corrected.

### Engine — cross-field date rules honour the declared `date_format` layout (D11)

Reported by the managed-engine maintainer (2026-09-05). Every cross-field
date rule parsed with a hard-coded ISO assumption, so a contract declaring
`DD/MM/YYYY` (or `YYYYMMDD`) was internally inconsistent: its `date_format`
rule accepted a value its `compare`, `date_diff`, `min_age`/`max_age` and
`age_match` rules could not read. `compare` did not even fail — it fell back
to string order, so `start: 01/01/2027, end: 31/12/2026` **passed**
`end gte start` and a correct pair failed.

- The first `date_format` rule with a `format:` on a field fixes that field's
  layout. `compare`, `date_diff`, `age_match` and the `min_age`/`max_age`
  add-on parse each operand with its own field's layout (an undeclared
  operand keeps the ISO path), on both validate paths (batch `min_age` binds
  the layout as a DuckDB `TRY_STRPTIME` parameter).
- A declared operand never reaches the numeric or string comparison; an
  operand its layout cannot read fails the rule. `same_date` under a layout
  compares the parsed dates rather than a `[:10]` slice.
- Two different layouts on one field: first declared wins, warned once at
  validate time; `opendqv lint` reports `DATE_LAYOUT_CONFLICT` (warning).
- Layouts are resolved from the rule list on every validate call and held
  in a per-call context variable (thread- and task-local, reset on return)
  — rule objects are never mutated (a context's rule list shares objects
  with the base list; blind review), nothing is serialised, no manifest or
  YAML change. Measured cost on the 12-rule `customer` hot path: under 1%.
- A `date_format` rule carrying a `condition:` declares no layout for the
  cross-field rules (its layout is scoped to the records its condition
  selects, which the cross-field rules cannot know) — blind review.
- The `min_age`/`max_age` add-on now **skips** a value it cannot read as a
  date on the single path, as the batch SQL always did (`date_expr IS NOT
  NULL`): the field's format rule is the catcher for shape. The single path
  used to fail it, so the paths disagreed on every unreadable dob — found by
  `/code-review`. Batch age SQL parses the layout once per row (was up to 7×).
- Verdict change on existing contracts: only where a field declares a
  non-ISO layout **and** a cross-field rule reads it — no bundled contract
  does (`telecoms_cdr` declares the ISO datetime layout; behaviour there is
  unchanged, and a value its format rule rejects now also fails the compare
  rather than being compared as a string).
- New `frozen/engine_semantics.jsonl`: self-contained corpus rows (inline
  rules + record + verdict + codes) pinning D11 for every engine that
  replays the corpus. `tests/test_date_layout_cross_field.py` covers the
  UK, compact and mixed-operand cases, sentinels, `same_date`, conflicts and
  the serialisation exclusion.

## [2.7.0] - 2026-09-03

**The starter library now has one owner, and it is not this repository.** The
managed OpenDQV Cloud library is the golden copy; Core carries a mirror of it,
exported from that library in this envelope and pinned both ways (Cloud's
build recomputes this file's `library_manifest.json` digests from its own
templates; this repository's `scripts/library_manifest.py --check` guards the
committed manifest). Two deliberate differences remain: Cloud's dogfood
contract (`opendqv_cloud_customer_profile`) is not bundled here, and
`universal_benchmark` — a benchmark fixture, not a starter — stays Core-only.
The per-contract diffs below are the ones that change a verdict; wording
changes are not listed. Twenty contracts bump a minor version.

**BREAKING — library.** Records the previous release accepted can now be
rejected; the replay detector lists the contracts in
`tests/fixtures/conformance/frozen/accepted_breaks.json`, and the frozen
minimal-clean rows were re-frozen with the new `scripts/freeze_minimal_clean.py`.
- `dora_ict_incident`: the reporting clock follows CDR (EU) 2025/301 —
  `major_classification_timestamp` (required if major), initial notification
  within 4 h of classification and 24 h of awareness, intermediate report
  within 72 h of the initial, final report within one month of the
  intermediate; `root_cause` required if major; every timestamp is a full ISO
  8601 datetime **with a zone designator**; classification values are `major`
  / `non_major` (the RTS classifies major or not — "significant" belongs to
  cyber threats). The `early_warning_*` rules (a NIS2 concept, not DORA) are
  gone.
- `martyns_law_event`: a qualifying *event* is 800+ expected attendance
  (2025 c.10 s.3(1)(d)) and therefore always enhanced-tier — `duty_tier` must
  be `enhanced` (lookup `ref/martyns_law_event_duty_tiers.txt`), and the
  senior responsible person, their role, the SIA notification reference and
  the protection-plan flag are required outright, not "if enhanced". The
  venue contract keeps both tiers.
- `mifid_transaction_report`: `execution_timestamp` accepts 0–6 fractional
  digits (RTS 25 demands microseconds for HFT only); `price` > 0 and
  `quantity` ≥ 1; identifier types are the RTS 22 Annex I codes (`LEI`,
  `NIDN`, `CCPT`, `CONCAT`, `MIC`, `INTC`); `transaction_type` is the ISO
  20022 side code (`BUYI` / `SELL`).
- `banking_transaction`: `merchant_id` is required only when `channel` is
  `pos`; `bic`, `sort_code` and `reference` are optional when present
  (`reference_required` removed).
- `insurance_claim`, `real_estate_property`, `telecoms_cdr`: minimums are
  strictly positive (a zero claim, asking price or call duration is not a
  record of the thing).
- `nhs_dsp_patient`: the Modulus 11 checksum is the NHS-number gate; the
  separate shape regex (which allowed separators the checksum rejects) is
  gone.
- `proof_of_play`: `advertiser_id` is `ADV-` + 6–10 digits.
- `pharma_clinical_trial`: `informed_consent` allowed value `"yes"` is now a
  quoted string (#158 — it was a YAML-1.1 boolean to this engine).
- `customer`, `financial_services_customer`, `salesforce_contact`,
  `salesforce_lead`, `proof_of_play`: the `contexts:` blocks are gone — the
  golden library has none (the managed engine refuses them, D39); the engine
  feature is unchanged.

**Engine — `date_diff` is fractional and signed on both paths.** Found by
the new regulatory-claims fixture: `_parse_date` returned a *date*, so every
`date_diff` was whole-day granular — a sub-day window (DORA's 4-hour
initial-notification clock) could never fire here while it fired on the
managed engine — and a timestamp with a zone offset or fractional seconds
could not be parsed at all. Timestamps now parse like the managed engine's
(date; datetime; `Z`; `±hh:mm`; fractional seconds), the difference is
`(d1 − d2)` in fractional days, and the `years` unit is signed like `days`
(`abs()` used to hide "end before start"). Records with reversed dates under
a `years` rule can now be rejected where they passed; listed in
`accepted_breaks.json` only if the replay finds one.

**Non-breaking.** Fuller `ref/universal_currency.txt` (ISO 4217) and
`ref/iso_10383_mic_codes.txt` are kept from 2.6.0. `docs/contract_conformance.md`
records the ownership change. Closes #158 and #159.

---

## [2.6.0] - 2026-09-03

Backlog release: the six follow-ups from the Core↔Cloud conformance review
(#144–#149), the Dependabot queue including the mcp 2 port, and the release
pipeline fix. Additive on the wire (one new optional key, `counterpart_missing`,
on error entries; REST, GraphQL and MCP all carry it) with one deliberate
verdict correction: the batch `field_sum` / `ratio_check` absent-operand fix
below, which brings batch in line with the single path. The previous-release
replay reports 0 flips against the v2.5.1 corpus (which did not exercise that
pattern).

- **`condition: {field: X, present: true|false}` (#144).** Apply a rule only
  when another field is present (D6 absence reading: not `null`, `""` or
  whitespace) or only when it is absent. Predicates conjoin with `value` /
  `not_value`. This is the discoverable way to say "compare only when both
  fields are present" under D10. The condition vocabulary is now closed
  (`field`, `value`, `not_value`, `present`): an unknown key is a load error
  instead of a silently unconditional rule. Both paths; documented in
  `docs/custom_rules.md`.
- **`counterpart_missing: true` on D10 failures (#145).** A cross-field rule
  that fails because its counterpart is absent or blank carries one extra
  structured key on the error entry — same code, severity and message — so
  remediation loops can tell "supply `end_date`" from "fix `start_date`". The
  key is absent on every other entry. Marked for every cross-field type:
  `compare`, `date_diff`, `cross_field_range`, `field_sum`, `ratio_check`,
  `age_match`, `geospatial_bounds`. While marking, the batch `field_sum`
  and `ratio_check` branches were found to still zero an absent operand
  (`{a: 10}` with `b` absent passed in batch, failed single); both now fail
  it like the single path.
- **Breaking-change detector (#146).** `tests/fixtures/conformance/frozen/minimal_clean.jsonl`
  freezes the smallest record each starter accepted at v2.5.1 (30 of 41;
  the 11 without an example record are in an explicit shrink-only
  allowlist), and `scripts/replay_previous_corpus.py` replays the previous
  tag's whole corpus against the working tree, failing the suite when a
  record the last release accepted is now rejected.
- **`_BATCH_BRANCH_TYPES` pinned to the native branches (#147)** by a
  source-level test, so a type that gains or loses a native batch branch
  without updating the set fails CI instead of double-evaluating or
  silently falling back. **`Rule.optional` pinned engine-inert (#148)** on
  both paths.
- **MCP drafts are lossless on disk (#149).** `_contract_to_yaml` serialises
  from the Rule model (aliases kept, engine-stamped fields and caches
  dropped) instead of a five-field whitelist; a draft with `compare`,
  `lookup`, `checksum`, `condition`, `required_if`, `negate` or `optional`
  now round-trips through reload. Pinned over all 41 bundled contracts.
- **Dependencies.** mcp 1.x → **2.1.1** (#154): the in-process server is
  ported to the constructor-registered handler API with two thin adapters
  (tool exceptions become an `INTERNAL_ERROR` envelope with `is_error`, never
  a protocol error); cold-client stdio smoke passed. Python minor/patch group
  via poetry (#153): starlette 1.6, pydantic 2.13.5, uvicorn 0.52.4,
  gunicorn 26.2, streamlit 1.63. websockets stays 16.x (streamlit pins
  `<17`). GitHub Actions group (#134).
- **Release pipeline (#152).** `release.yml` dispatches `publish.yml` instead
  of running an inline PyPI job that PyPI's trusted publisher rejected
  (`invalid-publisher`); the manifest is attached to every release (#150).

## [2.5.1] - 2026-09-03

Integrity release (CRT178 Option A, patch tier). Five concrete governance and
injection fixes, each a small change with its recurrence test in the same
commit; design red-teamed by Sonnet before implementation. No wire-format
change. Two behaviour changes worth noting: contracts under **REVIEW** are now
frozen (rule mutations return 409, as ACTIVE already did), and
`POST /contracts/{name}/version` now writes a real `{name}_v{version}.yaml`
file and refuses a version that already exists (400).

- **Two starter-library corrections from the cross-engine diff (align-now ruling).**
  #140 `mifid_transaction_report`: the LEI check-digit rules' `condition` compared
  `buyer_id_type` / `seller_id_type` against lower-case `lei` while the managed
  copy used `LEI`, so one copy never fired on real data; the canonical literal
  is now upper-case `LEI` (RTS 22 convention) in the conditions, the
  `ref/mifid_id_type.txt` taxonomy and the sample records. #141
  `martyns_law_event`: `expected_attendance_minimum` was 200; the Terrorism
  (Protection of Premises) Act 2025 s.3(1)(d) makes 800 the floor for a
  qualifying *event* (200 is the s.2 premises tier) — now `min: 800` with the
  citation in the message; the example record and the examples copy updated;
  `library_manifest.json` regenerated (two contracts move).
- **MCP `create_contract_draft` path-traversal (CRT178 #10).** The only check on
  an agent-supplied name was the `MCP_` prefix, and the name went straight into
  `contracts_dir / f"{name}.yaml"` — `MCP_../../x` wrote outside the contracts
  directory from an agent-facing tool that runs regardless of `AUTH_MODE`. The
  canonical name regex now lives in core (`CONTRACT_NAME_RE`; the REST layer
  aliases it), `create_draft` checks charset before prefix and asserts path
  containment, and the MCP handler returns `INVALID_CONTRACT_NAME`.
- **`format` → DuckDB SQL injection (CRT178 #9).** A `date_format` rule's
  `format` string was f-strung into `TRY_STRPTIME(..., '{fmt}')`; a quote in a
  caller-supplied format was SQL injection into an engine with filesystem
  reach. It is now a bound parameter. Sonnet's pre-implementation review found
  the sibling: SEC-004 only inspected `rule.field`, while `required_if` /
  `forbidden_if` trigger fields are quoted identifiers in the same SQL. The
  model validator now rejects unsafe characters in every field reference a rule
  can carry (trigger fields, `condition.field`, `compare_to`, cross-field and
  date-diff fields).
- **REVIEW-state contracts were mutable (CRT178 #6).** The REST guard blocked
  ACTIVE only and the registry blocked nothing, so a contract could be edited
  after the reviewer looked at it (maker-checker TOCTOU) and any non-REST
  caller could edit any state. `ContractRegistry._assert_rules_mutable` now
  raises `ContractImmutableError` for ACTIVE and REVIEW inside
  `add/update/delete_rule`; REST returns 409 with the reject-to-edit hint.
- **Cross-version approval forgery (CRT178, Opus).** The in-memory contract map
  was keyed `(name, version)` but the file index only by name, so on a contract
  stored one-file-per-version — a layout the module docstring advertises —
  approving v1.0 stamped the approval into whichever file sorted last. The
  index is now `name → {version → path}`; writes resolve the exact version,
  fall back only when a name maps to a single file, and refuse to guess
  between files.
- **`bump_contract_version` aliased the live ACTIVE object (CRT178 #2).** The
  route mutated the fetched object in place and stored the same object under
  the new key, so the live version read DRAFT for every concurrent `/validate`
  until the next reload erased the bump. `ContractRegistry.create_version`
  deep-copies, strips the approval trail (a still-DRAFT version must never read
  as approved after a reload), writes its own file losslessly from the base
  file's raw YAML, and indexes it.

**Found, not fixed (recorded for v2.5):** `_contract_to_yaml`, used by MCP
drafts, serialises only a subset of rule fields — an agent-created draft with a
`compare` or `lookup` rule loses those parameters on disk. Also still open from
CRT178: revoked-but-unexpired tokens keep reading `/audit/events` and `/config`
until JWT expiry (token mode only), and the default `SECRET_KEY` warns rather
than halts in token mode.

Tests: `tests/test_crt178_integrity.py` (43 tests). Each class was verified to
fail on v2.4.0 by stashing its fix.

---

## [2.5.0] - 2026-09-03

**One aligned library and one aligned engine.** OpenDQV Core and the managed
OpenDQV Cloud engine now produce the same verdict, code, severity and message
on a shared 323-row conformance corpus (`docs/contract_conformance.md`).
Getting there changed three engine semantics and the bundled starter library.
There are no downstream users of either yet (project owner, 2026-09-03), so
the break is taken now, in one release.

### BREAKING

1. **Regex rules use unanchored search** (was `re.match`, which silently
   anchored the start). A pattern matches anywhere in the value — as ODCS
   `pattern`, JSON Schema `pattern`, RE2 and the code generators read it.
   Before: `pattern: "[a-z]+"` rejected `"1abc"`; now it accepts it (the
   letters are found). Before: `negate: true` with `"@gmail\.com$"` could
   never fire; now it does. **Upgrade step:** run `opendqv lint` — rule
   `REGEX_NOT_START_ANCHORED` names every pattern that does not start with
   `^`; add `^` (and `$`) where you meant the whole value.
2. **A cross-field rule whose counterpart is absent or blank fails** (D10):
   `compare`, `date_diff`, `age_match`, `cross_field_range`, `ratio_check`,
   `field_sum`, `geospatial_bounds`, on both paths. `ratio_check` and
   `field_sum` no longer silently treat a missing counterpart as `0`.
3. **A blank or whitespace-only value is absent** for every rule outside the
   presence class (`not_empty`, `not_empty_string`, `required_if`; plus
   `conditional_value` and `unique`), on both paths (D6). A field that has
   only format rules accepts `""` — say `not_empty` if it must not.
4. **Explicit presence in the bundled library:** 110 `<field>_required`
   not_empty rules across 29 starters, and `optional: true` on 8 format rules
   whose text says the field is optional when present. A field's presence is
   always declared; the library gate keeps it so. `customer` is the
   hello-world and stays minimal: `name` required, everything else
   optional-when-present — `validate customer '{"name":"Alice","age":30}'`
   passes as documented.
5. **`strict_schema: true` on the six regulated starters** —
   `banking_transaction`, `dora_ict_incident`, `financial_services_customer`,
   `financial_trade`, `mifid_transaction_report`, `sox_control_test` reject
   undeclared fields (`OPENDQV_ADDITIONAL_PROPERTIES`). **Migration:** list
   extra columns under `allowed_fields:` on your copy —

   ```yaml
   strict_schema: true
   allowed_fields: [merchant_category_code, source_system]
   ```

   — or fork the starter with `strict_schema: false`. Starters are samples you
   own.

`library_manifest.json` (one SHA-256 per contract's rules, one for the
library) is the machine-readable record of exactly which starters changed;
it ships as a release asset.

### Added / changed

CRT180 — contract-format conformance across engines (see
`docs/contract_conformance.md`).

- **New rule type `not_empty_string`** — presence plus a JSON-string type guard.
  Unlike `not_empty`, a non-string value (`0`, `false`, `[]`, `{}`) is rejected as
  under the rule's own error code (typed message) instead of being
  stringified and passed. Single-record
  and batch paths agree; linter, JSON-Schema export (`type: string`, `minLength: 1`),
  explainer, the five push-down code generators and the ODCS projection
  (`required: true`) all know the type.
- **New contract flag `strict_schema: true` + `allowed_fields:` allow-list** — reject
  records carrying any field the contract does not declare (JSON Schema's
  `additionalProperties: false`, enforced at the write boundary). One
  `OPENDQV_ADDITIONAL_PROPERTIES` error per record naming every unknown field;
  identical on the single-record and batch paths; cross-field references count
  as declared. Both values are audit content: they join the canonical hash
  payload only when set (pre-CRT180 contracts keep their v2 hashes unchanged),
  persist on `contract_history`, restore from snapshots, round-trip through
  YAML, JSON-Schema export (`additionalProperties: false`) and ODCS custom
  properties. Linter checks the shapes. Docs: `docs/strict_schema.md`.
- **Bundled contracts synced with the managed engine's starter library** — 22
  rules added across nine contracts (check-digit rules `vin_check_digit`,
  `instrument_id_isin_valid`, `product_code_gtin_valid`, `barcode_gtin_valid`,
  `nhs_number_valid`; DORA 4h/24h/72h notification timing; Martyn's Law
  required-field and SIA-reference rules; `ni_number_not_reserved_prefix`), two
  `not_empty` → `not_empty_string` upgrades (`account_number_required` in
  banking_transaction and financial_services_customer), and two regex rewrites
  from positive lookahead to the portable `negate: true` form (semantics
  unchanged, patterns now RE2-safe). Threshold, casing and format differences
  that are judgement calls are listed, not applied, in
  `docs/contract_conformance.md`.
- **Review round 1 fixes.** `validate_batch` no longer skips a rule whose field
  is absent from every record in the batch (K1 — a batch omitting a required
  field validated clean). The Postgres contract-history backend persists
  `strict_schema` / `allowed_fields` and hashes identically to SQLite. MCP and
  GraphQL validate paths honour `strict_schema`; the REST draft fallback uses
  the flags snapshotted at ACTIVE→DRAFT. `salesforce_lead.email_not_personal`
  is now start-anchored (`.*@…`) so it actually fires under `re.match`.
  `not_empty_string` emits the same typed message on both paths.
- **`fields:` → `allowed_fields:`** on the strict-schema allow-list; the old key
  is accepted as a deprecated alias (`FIELDS_KEY_DEPRECATED` lint warning) and
  names are validated like rule fields. `Rule.optional` is accepted and
  round-trips; semantics reserved (docs/contract_conformance.md, D2).
- **Linter:** `STRICT_SCHEMA_NOT_BOOL`, `ALLOWED_FIELDS_NOT_STRING_LIST`,
  `ALLOWED_FIELDS_WITHOUT_STRICT_SCHEMA`, `FIELDS_KEY_DEPRECATED`, and the
  advisory `FORMAT_ONLY_FIELD_ACCEPTS_EMPTY` (new `info` severity — never fails
  a lint) for fields with error-severity format rules and no presence rule.
- **Conformance corpus + library manifest.** `tests/fixtures/conformance/*.jsonl`
  now carry `{code, severity, message}` per finding, hand-written clean and
  warning-only rows (`scripts/conformance_clean_rows.py`), and are verified on
  the single path, as one-record batches and as a whole batch. The generator
  fails if a rule type in the validator's handler table has no probe.
  `library_manifest.json` (`scripts/library_manifest.py`, CI-checked) pins one
  SHA-256 per bundled contract's rules for downstream mirrors.
- **Regex semantics are unanchored search** (was `re.match`, which silently
  anchored the start): a pattern matches anywhere in the value, as ODCS,
  JSON Schema, RE2 and the code generators read it; use `^`/`$` to pin the
  ends. New advisory lint `REGEX_NOT_START_ANCHORED`. No bundled pattern
  changes meaning.
- **Length rules refuse non-strings:** `min_length`/`max_length` on a number
  report a typed message under the rule's code instead of measuring its
  decimal rendering.
- **D10 — cross-field rules fail on an absent or blank counterpart** (`compare`,
  `date_diff`, `age_match`, `cross_field_range`, `ratio_check`, `field_sum`,
  `geospatial_bounds`), on both paths; `ratio_check`/`field_sum` no longer
  silently treat a missing counterpart as 0. Batch path: any rule type without
  a native branch is evaluated per record with the single-path handler
  (`age_match` had none and passed silently).
- **Absence guard is structural:** no rule outside the presence class
  (`not_empty`, `not_empty_string`, `required_if`; plus `conditional_value`
  and `unique`) fires on an absent or blank value, on either path. Batch:
  cross-field counterparts are materialised, `compare` fails on an absent
  counterpart like the single path, `unique` never fabricates duplicates on
  a field nobody sent, `not_empty`/`required_if` recognise tab/newline blanks.
- **Explicit presence in the bundled library (CRT181):** 109 `<field>_required`
  not_empty rules across 27 contracts and one `optional: true`
  (`customer.loyalty_tier`), so a field's presence is always declared;
  `tests/test_library_presence_explicit.py` gates it. Linter: `required_if`
  counts as a presence decision and an `optional: true` or conditional rule
  raises no `FORMAT_ONLY_FIELD_ACCEPTS_EMPTY`. Batch path: every non-presence
  block treats a blank as absent (`checksum` did not). Fourth cross-engine run:
  137/137 identical on verdict, code and severity.
- **D6 closed on Core's own handlers:** `allowed_values`, `lookup` and `date_diff`
  no longer fire on a blank / whitespace-only value (they already skipped
  `None`); batch path aligned (`_batch_absent`), `forbidden_if` batch SQL trims
  before comparing. Found by the third cross-engine run; see
  `docs/contract_conformance.md`.
- **Engine-generated message wording** (cross-engine alignment): type names in
  `OPENDQV_TYPE_MISMATCH` and `not_empty_string` messages are JSON type names
  (`string`, `number`, `boolean`, `array`, `object`, `null`) instead of Python
  names (`str`, …); `OPENDQV_ADDITIONAL_PROPERTIES` and `not_empty_string`
  messages quote field names with double quotes. Codes, severities and
  contract-authored messages are unchanged.
- **JSON-Schema strict export with contexts** declares the union of every
  context's rule targets instead of refusing `additionalProperties: false`.

---
## [2.4.0] - 2026-09-02

ODCS compliance release (CRT179, minor tier — **breaking wire-format change**
on `export-odcs` / `GET /export/odcs/{name}` and `import-odcs` / `POST /import/odcs`).

**What was wrong.** Since v1.0 the ODCS importer/exporter claimed "ODCS 3.1" but
emitted and consumed an invented shape: an `info:` block (ODCS 3 has none —
`id`, `version`, `status` are required top-level fields), quality entries typed
`not_null` / `regex` / `min` / … (the ODCS enum is `text | library | sql | custom`)
and a `mustBeSatisfied` flag that does not exist in the standard. Verified against
the official ODCS v3.1.0 JSON schema and `datacontract lint` (datacontract-cli
1.1.2): every export failed on the first check, and a real ODCS document imported
as an empty contract named `imported_contract`.

**Export (now ODCS v3.1.0, schema-valid).** Top-level `id`/`name`/`version`/`status`
(lifecycle mapped to the ODCS vocabulary, original kept in
`customProperties[opendqv.status]`), `description.purpose`, `team` for owner.
Every rule is carried losslessly as a `quality` entry of `type: custom, engine:
opendqv` (severity, error_message and all cross-field parameters survive a round
trip). Error-severity rules are additionally projected onto the native fields
other tools read — `required`, `unique`, `logicalTypeOptions` (`pattern`,
`minLength`/`maxLength`, `minimum`/`maximum`, JDK date `format`) and a
`library invalidValues` metric for `allowed_values` lookups. Warning-severity
rules are deliberately never projected: a native ODCS constraint is a hard
constraint to every downstream consumer. One `logicalType` per field (numeric >
date > string); incompatible rules stay custom-only so the document remains valid.

**Import (ODCS v3.0.x / v3.1.0).** Reads real ODCS: top-level fields, `team` (3.1
object or 3.0 member list), `required`/`unique`, `logicalTypeOptions`, record-level
library metrics (`nullValues` / `duplicateValues` / `invalidValues` with `mustBe: 0`,
deprecated `rule:` spelling accepted) and `custom/opendqv` entries (authoritative —
native projections on that property are ignored). Everything dataset-level or
inexpressible (`text`, `sql`, other engines, object-level checks, `rowCount`,
percentage thresholds, `multipleOf`, date bounds, exclusive bounds treated as
inclusive, duplicate fields across flattened schema objects) is reported in
`skipped_checks` — nothing is dropped silently. Non-ODCS-3 documents (including
the old invented shape) and invalid rules return **HTTP 422** instead of 200/500.

**Import safety (Sonnet pre-implementation review).** A `custom/opendqv`
implementation is allow-listed against the `Rule` model and may not set
`inherited`, `federation_tier`, `provenance`, `severity_floor` or
`lookup_auth_header` — an import must not mint federation authority, audit
provenance or outbound-credential intent. Invalid rules fail the whole import.

**Verification gate (new, permanent).** `tests/test_odcs_import.py` validates every
bundled contract's export against the vendored official schema
(`tests/fixtures/odcs-json-schema-v3.1.0.json`), proves export → import → export
is idempotent on all 41 bundled contracts with zero skipped checks, imports the
spec's own `full-example.odcs.yaml`, and — when `datacontract` is on PATH or
`OPENDQV_DATACONTRACT_BIN` is set — runs `datacontract lint` on the output.

**Reference-implementation hardening (Mac Claude review, verified with
`datacontract test` on CSV fixtures).** Regex patterns with lookaround /
backreferences are not projected natively (RE2 consumers abort); built-in
pattern aliases are expanded; `allowed_values` (a distinct rule type the old
exporter never mapped) → `library invalidValues` with string-quoted values;
datetime formats → `logicalType: timestamp`; `unique` + `group_by` →
object-level `duplicateValues`; exclusive bounds are skipped rather than
loosened; `missingValues [null, '']` → `not_empty`; `text` entries carrying a
metric are executed as library; native-derived rules are validated through the
`Rule` model so a non-compiling pattern fails the import; `import_notes` reports
semantic caveats (e.g. `required` → `not_empty` is stricter). The clean CSV
fixture passes all 20 checks the reference implementation generates from the
projection; the bad fixture fails exactly the 8 planted fields.

**Ultrareview findings (2026-09-02, all three confirmed and fixed).** (1) Native
projection ignored rule qualifiers: a rule with `condition:` (19 bundled
error-severity rules), `regex` with `negate: true`, or `unique` with `group_by`
projected as an unconditional / inverted / stricter native constraint —
`datacontract test` would have rejected rows the OpenDQV engine legitimately
passes. Qualified rules now stay custom-only; a ledger-guard test proves every
projected native constraint on every bundled contract traces to an
unconditional, un-negated, ungrouped error rule. (2) JDK date patterns now quote
literal text (`yyyy-MM-dd'T'HH:mm:ss`), which Java consumers require, and the
importer un-quotes it. (3) `severity_floor` leaked as a `!!python/object` YAML
tag that `yaml.safe_load` rejects; the exporter now dumps in JSON mode and strips
the engine-stamped federation/credential fields the importer refuses, so a
federated rule round-trips.

Docs: `importers.md` (full export/import mapping tables, loss ledger,
verification recipe), `cli.md`, `api_reference.md`, `troubleshooting.md`, UI
import placeholder.

## [2.3.30] - 2026-08-06

Contract-governance release (CRT177 Tier 2, patch tier). Closes four paths that
bypassed ACTIVE-contract immutability, the maker-checker approval workflow, or
both. Design reviewed before implementation. No public API change; no contract
format change.

**Behaviour change worth noting:** `POST /import/*?save=true` now genuinely
persists as `draft`. The CSV and ODCS importers previously landed as `active`
because the status stamp was written to the wrong level of the YAML document —
the route already *documented* and *reported* `draft`, so this aligns disk with
the documented contract rather than changing it.

### Security

- **Profiler contract-save was unguarded and destructive.** `POST /profile?save=true`
  and `POST /profile/file?save=true` had no role guard — every `/import/*`
  sibling requires `editor`/`admin` (SEC-010) — and wrote with a bare
  `open(name.yaml, "w")` and no existence check. Because the name is
  caller-supplied, `?contract_name=customer&save=true` **replaced a live ACTIVE
  contract** with profiler-generated rules and reloaded it, defeating ACTIVE
  immutability and the approval workflow in one unprivileged request. Now
  requires `editor`/`admin`, and returns `409` rather than overwriting any
  existing non-DRAFT contract. Profiling *without* `save` is unchanged.
- **Contract status changes were authorized only when promoting to ACTIVE.**
  `POST /contracts/{name}/status` checked the caller's role solely for the
  ACTIVE target, so any authenticated principal — including `reader`,
  `auditor`, and `validator` — could archive or demote a production contract.
  Archiving a live contract is a validation outage; demoting one to DRAFT
  unlocks rule mutation, so demote-then-edit defeated maker-checker. Any
  transition **to** or **out of** ACTIVE now requires `approver`/`admin`; all
  other transitions require `editor`/`admin`.
- **Imports could persist as ACTIVE, skipping approval.** The import routes
  stamped `status`/`source`/`created_by` onto the top level of the YAML
  document while the loader reads them from the nested `contract:` block, so
  every stamp was a silent no-op. The CSV importer (hardcoded `active`) and the
  ODCS importer (caller-controlled `info.status`) therefore persisted as ACTIVE
  — live, immutable, never approved. Provenance is now recorded on all eight
  importers (`created_by` maps to `proposed_by`).
- **Imports could overwrite a live ACTIVE contract.** The contract name is
  caller-supplied and the import write had no existence check, so
  `POST /import/*?save=true` aimed at an existing contract replaced its rules
  wholesale — and, once imports correctly landed as DRAFT, demoted it too,
  which is precisely what the status guard above restricts to approver/admin.
  Both bulk-write surfaces (import and profiler) now share one guard: `409`
  unless the target contract is absent or already DRAFT. A read-only import
  preview (`save=false`) onto an existing name is unaffected. The guard matches
  names **case-insensitively**: the registry lookup is case-sensitive but the
  write is not, and on a case-insensitive filesystem (Windows and macOS
  defaults) `Customer.yaml` and `customer.yaml` are the same file — so a
  case-variant name would otherwise have slipped past the check and replaced the
  contract it was meant to protect.

### Fixed

- **Contract lifecycle state did not survive a reload.** The YAML serializer
  wrote only `rules` and `version`, so `submit_for_review`, `approve_contract`,
  and `reject_contract` updated memory and history but never reached disk — an
  approval reverted to the on-disk status on the next restart or
  `POST /contracts/reload` while the history chain claimed ACTIVE. Because
  `set_status` (the demote/archive path) *did* persist, the durability
  guarantee was inverted: the ungoverned transition was durable and the
  governed one was not. Status and provenance (`source`, `proposed_by/at`,
  `approved_by/at`, `rejected_by/at`, `rejection_reason`) are now serialized
  structurally on every transition, and rejection metadata is read back on load.
  This covers the legacy (flat `rules:` list) and onboarding (`fields:`)
  formats too — they have no `contract:` block, so their state is written at
  the top level of the document and read back from there.
- **A failed state write is no longer silent.** If a lifecycle transition
  cannot be written to disk (for example an unwritable contracts directory),
  the registry now raises `ContractPersistenceError` instead of logging and
  continuing — previously the API returned `200`, fired the
  `opendqv.contract.approved` webhook, and only a restart revealed that the
  approval had not been durable. A contract held purely in memory, with no YAML
  file to persist to, is unaffected.
- **Status write-back could corrupt a contract.** `set_status` persisted via an
  unanchored `^( +status: )\S+` regex that rewrote **every** indented `status:`
  line in the file — corrupting a rule field named `status` or a context
  override — and wrote non-atomically. Replaced with structured serialization
  through the shared atomic writer.

## [2.3.29] - 2026-08-06

Security and correctness release (CRT177 Tier 1). Three fixes surfaced in a
first-hand engine discovery pass; the SSRF rewrite was adversarially
red-teamed across four rounds before merge (see Security). All fixes are
independent of `AUTH_MODE` and apply in the default posture. No change to the
contract format.

### Fixed

- **NaN / infinity false-pass in numeric rules (correctness).** A `NaN`
  (or the string `"nan"`) passed `min`, `max`, and `range` rules on both the
  single-record and batch paths — `NaN` compares `False` to every bound, and a
  single-sided `min`/`max` rule also let `±inf` through. Non-finite values are
  now rejected as a type mismatch (`OPENDQV_TYPE_MISMATCH`) with a clear
  message. A genuinely-absent optional numeric field (missing key or `null`)
  still passes — the batch path reads the original record value so a missing
  field stays distinct from an explicit `NaN`.
- **Unhandled-exception DoS on checksum rules (CWE-248 → HTTP 500).** A field
  whose value contained a Unicode digit such as `²` (U+00B2) crashed the
  validator: `str.isdigit()` accepts it but `int()` raises. Affected
  `mod10_gs1`, `nhs_mod11`, `cpf_mod11`, and `isin_luhn`. Checksum inputs are
  now validated as ASCII digits (a clean "invalid checksum"), and the
  single-record path fails closed on any unexpected checker error rather than
  returning 500 — matching the batch path.

### Security

- **SEC-008 — SSRF guard IPv6 bypasses.** The shared `assert_url_public` guard
  (used by webhooks **and** the `lookup` rule fetcher) allowed several
  internal-reaching addresses: `0.0.0.0`, IPv4-mapped IPv6
  (`::ffff:169.254.169.254`), IPv6 link-local (`fe80::/10`), NAT64
  (`64:ff9b::…`), IPv4-compatible (`::a9fe:a9fe`), ISATAP (`::5efe:…`), and
  CGNAT (`100.64/10`). The guard was rewritten to an allowlist-by-
  classification: it blocks **every** IPv6→IPv4 transition/embedding form
  outright (IPv4-mapped, IPv4-compatible, NAT64 well-known prefix, 6to4,
  Teredo, ISATAP) and otherwise permits only globally-routable addresses. The
  same policy guards DNS-resolved addresses, closing DNS64/rebinding variants.
  Residual (disclosed, architecturally unclosable): NAT64 operator
  Network-Specific Prefixes and 6rd/MAP operator prefixes are indistinguishable
  from ordinary global IPv6.
- **SEC-008 — authenticated SSRF in `GET /federation/sync-status`.** The
  caller-controlled `peer` parameter was fetched with no SSRF guard, allowing
  any authenticated caller to make the server request an arbitrary internal
  URL. `peer` is now validated through `assert_url_public` before the request
  (HTTP 400 on a disallowed target).

## [2.3.28] - 2026-07-20

Security release closing a secret-exfiltration hole in the `lookup` rule's
authenticated-endpoint support. Found in review, researched against industry
prior art (dbt, GitHub Actions, Vault, OWASP), and adversarially red-teamed
before merge. No change to rule-evaluation semantics or contract format.

### Security

- **SEC-011 — `lookup_auth_header` environment-variable exfiltration (CWE-526).**
  The `lookup_auth_header` field expanded `${VAR}` references against the entire
  process environment into an outbound `Authorization` header. Because a contract
  author controls both the header template and the destination URL, a rule such
  as `lookup_auth_header: "Bearer ${AWS_SECRET_ACCESS_KEY}"` pointed at a public
  attacker URL exfiltrated any server secret (JWT signing key, database
  credentials, cloud keys). The SEC-008 SSRF guard did not prevent this — the
  destination is a legitimate public host; the leak is the credential in the
  header, not the network path. Substitution is now gated by three layered,
  fail-closed controls:
  1. **Prefix allowlist** — only environment variables named with the
     `OPENDQV_LOOKUP_` prefix are substitutable. A reference to any other name
     fails the lookup (no silent empty string).
  2. **`AUTH_MODE=open` posture** — under open auth (the shipped default, where
     the `editor` role is a no-op) secret substitution is **disabled entirely**
     unless the operator explicitly sets `OPENDQV_ALLOW_LOOKUP_SECRETS`.
  3. **Egress domain allowlist** — a secret-bearing lookup may only target a host
     listed in `OPENDQV_LOOKUP_EGRESS_ALLOWLIST` (empty ⇒ no authenticated lookup
     permitted). The host is taken from the parsed URL hostname and IDNA-
     canonicalised, defeating `user@evil.example` userinfo, case, trailing-dot
     and punycode-homoglyph bypasses. Redirects are **not** followed for
     secret-bearing lookups (a 3xx would forward the credential onward).

  The failure is enforced at fetch time, so one malformed lookup rule fails only
  its own validation (fail-closed) and never drops a contract's other rules.

  **Breaking change:** existing contracts using a bare `${VAR}` auth header (e.g.
  `"Bearer ${TOKEN}"`) now fail closed. Rename the environment variable to the
  `OPENDQV_LOOKUP_` prefix (`OPENDQV_LOOKUP_TOKEN`), add the endpoint host to
  `OPENDQV_LOOKUP_EGRESS_ALLOWLIST`, and — if running `AUTH_MODE=open` — set
  `OPENDQV_ALLOW_LOOKUP_SECRETS`. Literal (non-`${}`) auth headers are unaffected.

## [2.3.27] - 2026-07-08

Security hardening and correctness release from a first-hand discovery pass over
the engine, reviewed adversarially (three red-team rounds) before merge. No
change to the rule-evaluation semantics, contract format, or wire shape — the
fixes close gaps on the surfaces around the core (GraphQL, HTTP-lookup fetch,
version resolution, the MCP proxy).

### Security

- **SEC-008 — HTTP-lookup rule SSRF.** A `lookup` rule can fetch an HTTP
  endpoint whose URL comes from a contract author; that fetch previously had
  none of the private-IP/metadata/loopback protections the webhook dispatcher
  enforces. Applied the shared `assert_url_public` guard to the lookup fetch,
  **including re-validation of every HTTP redirect hop** (urllib follows 3xx by
  default, so a public URL that 302-redirects to `169.254.169.254` or an
  RFC-1918 host would otherwise bypass the check). Both lookup handlers now
  fail closed on a rejected URL.
- **GraphQL auth bypass.** The `/graphql` mutations (`validate`,
  `validateBatch`) were mounted without an auth dependency — an unauthenticated,
  uncapped path to the validation engine in `AUTH_MODE=token`. GraphQL now sits
  behind the same token gate as REST, enforces `MAX_BATCH_ROWS`, rejects empty
  and non-list batches, and caps root-field aliasing (counting through fragment
  spreads and inline fragments) to prevent request amplification.
- **SEC-001 — ReDoS protection visibility.** If the `regex` library is absent
  the engine falls back to stdlib `re` (no timeout); that degradation is now a
  loud `SEC-001 DEGRADED` warning instead of silent.

### Fixed

- **Contract "latest" version resolution.** The sort key collapsed every
  draft-suffixed version (`1.0-draft.N`) to a constant, making `get(name,
  "latest")` order-dependent once draft patch-counters existed. Replaced with a
  total ordering (numeric base, released-outranks-its-drafts, higher counter
  later, raw-string tiebreak for determinism on malformed input).
- **MCP proxy parameter parity.** The stdio proxy silently dropped `strict`
  (`get_contract_jsonschema`) and `include_system` (`get_quality_trend`) that
  the in-process server accepts. Both are now forwarded, and the proxy/in-process
  parity test compares full input-schema property sets, not just required fields.

### Chore / docs

- Untracked `.coverage` and `nohup.out` (accidentally committed run artifacts);
  added them to `.gitignore`.
- Corrected `CLAUDE.md` to the post-CRT163 package layout (version, `opendqv/`
  namespace, `routes.py` is a shim over 9 sub-routers, contract/test counts).

## [2.3.26] - 2026-06-30

Security and dependency maintenance roll-up. No engine behaviour change —
the rule engine, API surface, contract format, and wire shape are identical
to v2.3.25. This release tags the accumulated dependency hygiene that has
landed on `main` since v2.3.25, with several CVE clearances among it.

### Why this release exists

Since v2.3.25, `main` carried a run of dependency-maintenance commits
(custodian mode — keeping Core current and secure) without a tagged release.
This release consolidates them so `pip install opendqv` ships the patched
dependency set rather than trailing it.

### Security — CVEs cleared

- **cryptography 49.0.0** — GHSA-537c-gmf6-5ccf (HIGH)
- **starlette 1.3.1** — GHSA-82w8-qh3p-5jfq (HIGH), GHSA-jp82-jpqv-5vv3 (LOW)
- **pydantic-settings 2.14.2** — GHSA-4xgf-cpjx-pc3j (MEDIUM; transitive via mcp)
- **pyjwt 2.13.0** — four auth-library CVEs
- earlier security bumps folded in: idna, urllib3, gitpython, python-multipart

### Dependency bumps

- **Runtime:** fastapi 0.138.2, uvicorn 0.49.0, gunicorn 26.0.0 (major),
  httpx 0.28.1, strawberry-graphql 0.320.0, mcp 1.28.1, duckdb 1.5.4,
  pydantic 2.13.4, regex 2026.6.28, anyio 4.14.1
- **Dev/CI:** pytest 9.1.1, ruff 0.15.20, pytest-asyncio 1.x, actions/checkout 7,
  setup-python 6.3, codecov-action 7, plus the github-actions group

### Engineering notes

- fastapi 0.137 began wrapping included routers in an internal `_IncludedRouter`
  rather than flattening their routes onto `app.routes`; the one test that
  introspected `app.routes` directly now reads the OpenAPI schema instead
  (consumer-facing contract, stable across fastapi internals). API unaffected.
- Two latent test-isolation bugs surfaced by pytest-asyncio 1.x fixed (stale
  `sdk.` patch target; `asyncio.run` over an ambient loop).
- CI hardening: Dependabot PR grouping (cut weekly PR volume), time-boxed
  grype-ignore for CVE-2026-7210 (CPython expat, no stable fix on 3.13/3.14),
  link-check exclude for a WAF false positive, `__file__`-relative test paths.

### Held back (not regressions)

- **pandas 3.0.4** — wheel published but PyPI index metadata had not propagated
  to the resolver at release time; non-security patch, will land next cycle.
- **pydantic-core 2.47.0** — pydantic 2.13.4 exact-pins 2.46.4; unresolvable
  until pydantic itself bumps.

### Tests

4124 passed, 23 skipped. gunicorn + UvicornWorker boot validated
(`/health`, `/api/v1/audit/events`, `/graphql` all 200).

## [2.3.25] - 2026-04-29

Two related checksum-correctness fixes shipped together to harden the
LEI/ISIN check-digit work that landed in v2.3.23. Both found in the
post-v2.3.24 inside-check.

### `_validate_checksum` unknown-algorithm fallback now fails closed

**Before:** a typo'd YAML key (e.g. `ibn_mod97` for `iban_mod97`) silently
passed every record with only an engine-log warning — records flowed
downstream as if validated when no validation actually ran. A rule that
cannot be evaluated must not report success.

**After:** the rule fails the record, and the warning lists the supported
algorithms so an operator can spot the typo from the log alone:

> `Unknown checksum algorithm 'ibn_mod97' — rule fails closed. Check the
> contract YAML for typos in checksum_algorithm (supported: mod10_gs1,
> iban_mod97, isin_luhn, lei_mod97, vin_mod11, isrc_luhn, cpf_mod11,
> nhs_mod11).`

99-line regression suite added
(`test_v2_3_25_unknown_checksum_fails_closed.py`).

### `isin_mod11` → `isin_luhn` rename

The algorithm key was mathematically misnamed in v2.3.23: ISIN uses
**Luhn mod-10** over the expanded numeric encoding (A=10..Z=35), not
mod-11. Comments, error-message text, and the explainer template already
described the algorithm correctly — only the enum key was misleading.
**Hard rename, no alias:** the only caller was the bundled
`mifid_transaction_report` contract, updated in lockstep (4-day-old key,
beta OSS project, no upgrade path needed). Renamed across the validator,
rule parser, linter, explainer, contract, and docs.

## [2.3.24] - 2026-04-29

Single-concern hotfix on top of v2.3.23, found during post-tag MCP smoke.

### Why this release exists

v2.3.23 round-4 added a `curated_message` field to the `explain_rule()`
helper — the rule's authored `error_message` surfaced verbatim alongside
the auto-generated explanation, so consumers can prefer whichever fits
their UX. It often carries a real example or regulator citation the
synthesised explanation can't match.

The three response wrappers — REST route, MCP in-process, and MCP
remote-client — each built their payload from an explicit pick-list of
keys and **silently dropped the field**. The helper-level test in round-4
passed; the wire-level test didn't exist; the persona reviewer didn't
flag it because an absent-but-useful field doesn't break tool
composition. So the engine computed `curated_message` but no wire surface
emitted it.

### Fixed

Three-line additive change:

- `opendqv/api/models.py` — `ExplainErrorResponse` adds
  `curated_message: Optional[str]`.
- `opendqv/api/routes_contracts.py` — the REST
  `/contracts/{name}/explain/{field}/{rule_name}` route propagates
  `info.get("curated_message")`.
- `opendqv/mcp_server.py` — `_tool_explain_error` (both remote-client and
  in-process branches) mirrors the existing `lookup_source` pass-through
  pattern.

Wire-verified on the live engine; 4 regression tests pin the shape across
all three surfaces.

## [2.3.23] - 2026-04-28

Five Persona B outside-review rounds in one calendar day — iterate until
the reviewer's *What works* list outgrew the *What's broken* list. 15
fixes, ~150 new regression tests, Sonnet pre-implementation review on
every fix. (Tracked as CRT174.)

Final reviewer verdict (Persona B, senior data platform engineer at a
regulated FS firm):

> **Conditional yes** — pilot it as a runtime DQ layer in non-critical
> regulated workflows. **The rule engine itself I would adopt without
> reservation** — better-aligned to actual UK/EU regulation than most
> commercial DQ tools, and the hash-pinning + structured-diff combination
> is exactly the audit primitive a regulated firm needs.

### Round 3 — 9 fixes

- **`catalog_hint` URI prefix configurable** via
  `OPENDQV_CATALOG_URI_PREFIX` — works with DataHub, Unity Catalog,
  OpenMetadata, Atlan, Collibra. Default `marmot:assets/` preserved.
- **`top_failing_rules` entries carry a `severity` tag** so a warning
  failing 100× doesn't outrank an error failing 50× on dashboards.
- **`get_quality_trend by=rule`** emits `{key, violation_count, severity}`
  only — no spurious `date:null` or empty `top_failing_rules`.
- **`ctx_<context>_` prefix stripped** at all live emit boundaries (REST,
  MCP, `/api/v1/stats`) with a conservative guard and collision
  coalescing.
- **`agent_id` emits `null` for unattributed** across every wire surface
  (was a mix of `""` and `null`).
- **`effective_since` description** disambiguates default-window
  truncation from retention-boundary semantics.
- **LEI/ISIN check-digit verification** — `mifid_transaction_report`
  upgraded from shape-only regex to **ISO 17442 mod-97-10** (LEI) +
  **ISO 6166 Luhn-style** (ISIN). **MIC registry lookup** against a
  bundled **ISO 10383** starter list (~95 major operating MICs).
- **`explain_error` for `regex` rules** emits real synthesised samples via
  a vendor-free mini-walker; falls back honestly to "no example
  auto-generated" for complex patterns.
- **`latency_ms_avg` persisted** on `quality_stats`; hydrated rows now
  carry a real per-event latency proxy instead of `null`.

### Round 4 — 4 fixes

- Engine version 2.3.22 → 2.3.23 across `pyproject.toml` and the response
  envelope.
- **`top_failing_fields` scoped to the window** — closes the
  metrics-vs-trend reconciliation gap (was lifetime-leaking into windowed
  views); drops the hydration-era `days=1` augmentation crutch.
- **Severity reflects worst-case across context overrides** —
  `revenue_ceiling: warning` in default + `error` in billing surfaces as
  `error`, so ops escalation is correct.
- **`explain_error` checksum templates emit real LEI/ISIN/IBAN/GTIN
  examples**; every rule's curated `error_message` is surfaced verbatim
  as `curated_message`.

### Round 5 — 2 fixes

- **JSON Schema export `additionalProperties` is flippable** —
  `OPENDQV_JSON_SCHEMA_STRICT=true` engine-wide, or per-call `strict=true`
  on REST/MCP. Default permissive preserved.
- **`get_contract_latency`** emits `sample_source` always, and
  `sampling_caveat` when `sample_size < 30` — explains the dry-run /
  eviction / low-traffic causes of under-confident percentiles.

### Deployment posture

The reviewer flagged `AUTH_MODE=open` as the gating control for any FS
deployment. **OpenDQV ships with `AUTH_MODE=open` for local development;
production deploys must set `AUTH_MODE=token`** before any audit
attribution can be trusted.

### CI

- Replaced hardcoded absolute test paths with `__file__`-relative paths
  so the suite runs on CI's `/home/runner`.

### Deferred to v2.4 (reviewer-acknowledged)

- F-C version-collision-on-write (CAS pattern)
- F-K field-name preservation in audit storage (schema migration)
- CRT167 inherit-then-override refactor → unified
  `compute_summary_from_events`
- CRT172-K3 per-contract scoping for the multi-tenant trust boundary
- 10k deque ceiling → SQLite-backed windowed totals
- LEI/MIC/ISIN content-side authority (engine ships a starter taxonomy;
  operators replace ref files for production)

## [2.3.22] - 2026-04-27

Eight reviewer-driven defect clusters + one P0 + one CRT170-J family
closure caught in the inside-view persona probe before tag. 3860 tests
passing (+60 since v2.3.21), 24 skipped.

### P0

- **N-2** — `get_quality_trend(by=rule)` returned `no_data` while
  `by=date` showed real validations. MCP in-process path fix mirroring the
  v2.3.17 REST fix; a cross-path parity test now pins both surfaces.

### Reviewer-driven cluster fixes

- **Cluster A** — proxy-path `/api/v1/stats` now forwards `contract` +
  `agent_id` + `window_hours=0` (silently dropped pre-fix; the missing
  proxy-only test surface now exists).
- **Cluster F** — `pass_rate_pct` returns `null` on 0/0 across REST + MCP +
  storage. Empty dashboards now signal no-data, not "100% perfect."
- **Cluster H** — `caller_principal` end-to-end token-mode smoke:
  validate response → `quality_stats` row → `get_audit_event` → JWT `sub`
  preserved.
- **Cluster E** — `include_system` parameter on
  `get_quality_trend(by=agent)` and `get_agent_breakdown`. Default `False`
  honours the suppression contract already governing `list_agents` and
  `get_quality_metrics`.
- **Cluster D** — `explain_error` proxy-path `Rule` reconstruction passes
  the full constraint set (was dropping every constraint field, so
  regex/lookup branches emitted "matching None" / "(reference list)"
  placeholders). Constraint payload now identical across in-process and
  proxy paths.
- **Cluster C** — persist `effective_rule_hash` + `entry_hash` +
  `content_hash` on the audit row (F-J completion). Idempotent SQLite
  migration; existing rows get an empty-string sentinel — no false history
  via head-recompute.
- **Cluster K** — JSON Schema export: `not_empty` emits
  `{type: string, minLength: 1}` (was empty `{}`, which let downstream
  validators accept `""`). Lookup-rule unmapped reason now distinguishes
  external-ref-file from structurally-inexpressible.

### Inside-view persona probe catch

- **Proxy MCP `get_quality_metrics` shape parity** with in-process MCP —
  CRT170-J family drift since v2.3.13 (same tool name, two paths, two
  shapes). Closed before tag.

### Wire-shape notes for consumers

Defects under the prior shape, not breaking changes, but worth flagging:

- `pass_rate_pct: null` is the new empty-window value (was `100.0`). If a
  dashboard does `pass_rate_pct >= 95`, handle `null` explicitly.
- `get_audit_event` now includes `effective_rule_hash`, `entry_hash`,
  `content_hash` (empty string for pre-Cluster-C rows).
- Proxy MCP `get_quality_metrics` now returns the per-contract entry shape
  the in-process MCP has always returned.
- New `include_system` query param + MCP arg on `get_quality_trend` and
  `get_agent_breakdown` (default `False`).

## [2.3.21] - 2026-04-27

Single-concern follow-up to v2.3.20. Inside-view probe caught a
regression that pytest didn't.

### Why this release exists

v2.3.20's Cluster H added template-level attestation
(`proposed_by`/`approved_by`) to all 41 bundled YAML files plus engine
plumbing to flow those fields into history rows. Cluster H's pytest
suite passed because tests run in fresh tempdirs.

After v2.3.20 tagged, the inside-view probe pass (per the
release-blocking gate amended in v2.3.19's
`feedback_inside_before_outside_eval.md`) ran against the live engine's
persistent DB. Result: `list_versions` for `mifid_transaction_report`
showed all 4 history rows with `approved_by: null, proposed_by: null`.
Cluster H attestation didn't land in production state.

### Root cause

`record_version` dedupe (`opendqv/core/contracts.py`) compared
version, status, rules, contexts, description, owner, owner_email,
owner_team, asset_id, downstream_consumers — but NOT `proposed_by` or
`approved_by`. So when a YAML edit added attestation with everything
else unchanged, dedupe saw "no material change" and skipped the row
write. Live `list_versions` stayed stuck on the prior null-attestation
row.

### Fixed

- **`record_version` dedupe now compares `proposed_by` and `approved_by`.**
  Attestation IS material to change-control regimes (SoX, DORA); treat
  it as a comparison field. After this fix, the next `record_version`
  call after a YAML attestation edit writes a new row with populated
  fields. Older null-attestation rows stay null (historical truth — they
  were null at write time).

### Recurrence test

`tests/test_v2_3_20_h_template_attestation.py::test_record_version_dedupe_treats_attestation_change_as_material`
— write a contract without attestation, then add attestation only
(everything else unchanged), assert two history rows result. Pre-fix
dedupe would have skipped the second; this test catches that.

### Process — fourth-time-in-a-row protocol failure

The v2.3.19 amendment made inside-view probe pass a release-blocking
gate before any MCP-touching tag. v2.3.20 was MCP-touching (Cluster A
edited mcp_server.py; Cluster E removed include_metadata from MCP
proxy schema). BT-7274 shipped v2.3.20 without running the probe.
Same failure as v2.3.17 + v2.3.18 + (had to fix proxy version v2.3.19).

The probe pass that ran AFTER v2.3.20 tagged caught this regression
within seconds. The four-way alignment standard works when the gate
is actually pulled. v2.3.21 is what happens when the gate runs.

### Test suite

3800 passed, 21 skipped (+1 over v2.3.20's 3799).

## [2.3.20] - 2026-04-27

The Persona B 2026-04-27 outside reviewer (senior Data Platform Engineer
at a regulated FS firm) returned a "conditional yes for pilot, no for
production reg-reporting until P1.1–P1.6 fixed" verdict. v2.3.20 closes
**all six P1s** plus the inside-view findings I-1/I-2/I-4 plus reverses
v2.3.17 Q12 (engine_version opt-in default-off) on reviewer feedback.

Sonnet pre-implementation review reframed multiple clusters before code
was written — the working pattern this session established held through
the entire release.

### Fixed (P1)

- **P1.1 currency_valid lookup** — `mifid_transaction_report.currency`
  rule advertised "ISO 4217" but `ref/universal_currency.txt` only
  contained 12 codes. HKD/SGD/ZAR/NZD/AED rejected. **Fix:** expanded
  the lookup file to the full ISO 4217 active list (~170 codes). No
  engine change needed — Sonnet's pre-impl review reframed BT-7274's
  proposed "engine architectural change" as a content fix.

- **P1.2 trade_date_matches_execution_date** — rule name and error
  message claimed cross-field equality enforcement; v2.3.17 Q14
  shipped it as a regex on trade_date alone. Reviewer's repro:
  `trade_date=2024-01-15` with `execution_timestamp=2026-04-25` PASSED.
  **Fix:** new `compare_op: same_date` extracts the YYYY-MM-DD portion
  from each side before comparing. Rule now uses `compare` type with
  `compare_to: execution_timestamp, compare_op: same_date`. Linter
  allowlist updated.

- **P1.3 hash-pin metadata** — `validate(hash=X)` correctly applied
  historical rules (verified by `effective_rule_hash`) but the response
  echoed the LATEST contract identity in `contract_hash`/`entry_hash`/
  `content_hash`. **Fix:** `_contract_from_snapshot` now attaches
  `_snap_entry_hash` and `_snap_content_hash` to the rebuilt contract
  object; validate routes prefer those when present. Audit-replay
  metadata now matches what actually ran.

- **P1.4 approval workflow** — bundled exemplar `proposed_by` /
  `approved_by` were null on every history row. Pilot's framing:
  "they are templates" — the OpenDQV core team genuinely did propose
  and review these template versions; that IS honest attestation. **Fix:**
  YAML loader now reads `approved_by` + `approved_at` (was only reading
  `proposed_by`); `record_version` writes proposed/approved fields from
  the contract object when no explicit override is passed; new
  `approved_at` column migrated onto contract_history; all 41 bundled
  YAMLs declare template-level attestation
  (`proposed_by: opendqv-core-team`, `approved_by: opendqv-core-team`).
  Customer forks add THEIR organization's attestation when they go
  through their own approve workflow.

- **P1.5 by_agent filter scoping** — `get_quality_metrics(contract=X)`
  scoped totals + by_contract correctly (v2.3.17 Cluster 5) but the
  by_agent block ignored the filter and returned cross-contract per-agent
  totals. **Fix:** Sonnet's pre-impl review pinpointed `mcp_server.py:1504`
  fallback that passed the unscoped blob; one-line fix to suppress the
  fallback when a contract filter is active.

- **P1.6 caller_principal "anonymous"** — reviewer asked in writing
  whether the SDK/REST production path captures an authenticated
  principal. **Verified, NOT a blocker:** `auth.py:163-198` confirms
  AUTH_MODE=token captures JWT `sub` into `caller_principal`. Local
  AUTH_MODE=open without Bearer is the design-correct "anonymous"
  fallback the reviewer observed. Smoke test ships proving JWT-sub
  capture; no engine change needed.

### Changed

- **Q12 reversal — `engine_version` always emitted on validate
  response.** v2.3.17 Q12 (Sonnet's option iv) made `engine_version`
  opt-in via `include_metadata: true`, default-off. The reviewer's
  P2 finding "engine_version is empty string in every response" reframed
  the regulatory context: SoX/DORA/MiFIR audit-trail attribution
  requires it ON. Sonnet (this round) flipped position. **Fix:**
  `include_metadata` field removed from `ValidateRequest` and
  `BatchValidateRequest`; `engine_version` is always populated.
  Less code, less concept, less drift surface.

- **Mifid template-level honesty (I-1, I-2, I-4)** — N-5 description-
  honesty pattern extended to the inside-view findings the outside
  reviewer didn't surface but that were structurally similar to the LEI
  shape-only honesty fix:
  - `transaction_type_valid` error_message admits "starter taxonomy"
    and points at the proper RTS 22 `buy_sell_indicator` field.
  - `buyer_id_type_valid` / `seller_id_type_valid` admit the lookup
    values are starter taxonomy, not RTS 22 Annex Field 4 codes.
  - `reviewed_by_required` / `review_date_required` admit they are
    TEMPLATE-LEVEL (not MiFIR/RTS 22 mandated) so customers without
    internal-review workflow know they can remove the rules.

### Test suite

- 3799 passed, 21 skipped (+64 over v2.3.19's 3735).
- New test files (each cluster paired with its recurrence test):
  - `test_v2_3_20_a_by_agent_filter_scoping.py` (2 tests)
  - `test_v2_3_20_b_hash_pin_metadata.py` (1 test, real two-history-row
    smoke)
  - `test_v2_3_20_c_same_date_compare_op.py` (7 tests including the
    reviewer's exact repro and unit-level edge cases)
  - `test_v2_3_20_d_currency_iso4217_completeness.py` (45 tests, every
    reviewer-named currency + G10 + Asia + EMEA + LATAM + Africa)
  - `test_v2_3_20_f_mifid_template_honesty.py` (5 tests)
  - `test_v2_3_20_g_caller_principal_auth_mode_smoke.py` (2 tests)
  - `test_v2_3_20_h_template_attestation.py` (3 tests including a
    file-level invariant that every bundled YAML must carry attestation)
- Updated existing tests: `test_v2_3_17_cluster6_surface_hygiene.py`
  (Q12 reversal — `TestEngineVersionAlwaysPopulated`) and
  `test_p1_features.py::TestEngineVersionInResponse` (drop opt-in shape).

### Process

The protocol amendments shipped in v2.3.19 worked as intended on this
release: Sonnet pre-implementation review on every cluster reframed
BT-7274's plan substantially before code was written —
- Cluster D was reframed from architecture change to content fix.
- Cluster A was reframed to pinpoint the right file:line.
- Cluster G was reframed from "code change needed" to "verified safe."
- Cluster C had its highest-risk dep (`same_date` implementation)
  flagged before BT wrote the wrong shape.

Three of these reframings would have been wasted work if shipped
without Sonnet review.

### Deferred to v2.4

- All previously-deferred items remain v2.4 candidates: ISO 17442
  mod-97 LEI/ISIN check-digit capability; ISO 10383 MIC list lookup;
  CRT-N proxy unification; bundle-as-draft architectural change;
  Dependabot vulnerabilities audit.

## [2.3.19] - 2026-04-27

Single-concern release closing a three-release regression: the MCP
proxy hardcoded `serverInfo.version: "2.3.16"` and reported the wrong
version on every client's `initialize` call through v2.3.16, v2.3.17,
and v2.3.18. Found during a Pilot-requested inside-view probe pass
that ran AFTER v2.3.18 tagged but BEFORE the outside reviewer was
sent the lean prompt. Closes the surface-honesty regression and the
process gap that let it ship through three releases.

### Fixed

- **`opendqv_mcp_proxy.py` — proxy now resolves engine version
  dynamically.** The previous hardcode at line 599 made the proxy
  report `2.3.16` on every `initialize` handshake regardless of the
  running engine. The new `_resolve_engine_version()` queries the
  engine's `/openapi.json info.version` (the canonical version surface
  per v2.3.17 Q11) at module-import time. When the engine is
  unreachable, falls back to the `"unknown"` sentinel rather than
  reporting a confidently-wrong stale value.
  Startup-race caveat documented inline: `_ENGINE_VERSION` resolves
  ONCE at import; a long-lived proxy launched before the engine binds
  its port will report `"unknown"` for its lifetime. v2.4 proxy
  unification (CRT-N) is the structural fix; in the interim, restart
  the proxy when restarting the engine.

- **`mifid_transaction_report.venue_mic_format` error message now
  states SHAPE-only (I-3, same N-5 LEI treatment).** Previous text
  claimed "valid 4-character Market Identifier Code per ISO 10383"
  which implied list lookup the rule does not perform. New text:
  `"venue_mic must match ISO 10383 MIC shape — 4 uppercase letters.
  Note: this rule enforces the SHAPE only; full ISO 10383 list lookup
  against iso20022.org is a v2.4 capability"`. Closes a regulator-
  fidelity description over-claim that v2.3.17 Cluster 7 fixed for
  LEI rules but missed for MIC.

### Added

- **Three new recurrence tests** (Queen's Standard pairing):
  - `tests/test_v2_3_17_cluster6_surface_hygiene.py::TestVersionSourceConsistency::test_proxy_initialize_reports_unknown_when_engine_unreachable`
    — subprocess-spawned proxy with unreachable engine asserts
    `serverInfo.version == "unknown"`. Guards against regression to
    a SemVer-shaped hardcode.
  - `tests/test_v2_3_17_cluster6_surface_hygiene.py::TestVersionSourceConsistency::test_proxy_initialize_reports_real_engine_version_when_connected`
    — positive-path test: spawns a real uvicorn on a random free
    port, runs the proxy against it, asserts proxy's reported version
    equals `importlib.metadata.version("opendqv")`. Closes the F-S
    invariant ring for the proxy surface.
  - `tests/test_v2_3_17_cluster4_proxy_parity.py::TestProxyInprocessParity::test_initialize_serverinfo_version_does_not_drift`
    — unit-time belt-and-suspenders. Asserts the proxy module exposes
    `_ENGINE_VERSION` and refuses to return a SemVer-shaped string
    when the engine is unreachable.

- **`tests/test_v2_3_17_cluster7_contract_content.py::TestMicDescriptionHonesty`** — recurrence test for I-3.

### Process

- **Inside-view probe pass is now a release-blocking gate**, alongside
  the existing Q10 cold-client smoke. Documented in
  `feedback_inside_before_outside_eval.md` Amendment 2026-04-27 and
  `feedback_cold_client_mcp_smoke.md` v2.3.19 amendment. The Q10
  cold-client smoke checklist now requires `initialize.serverInfo`
  agreement as a fourth check (was: tools/list + routing + response
  shape). Both gates bind; either failing blocks the tag.

- **Tagged probe agent_id convention** for inside-view scripts:
  `agent_id="bt7274-inside-probe-<timestamp>"` so audit-store cleanup
  of probe writes is selectable rather than wholesale or none.

### Why this regression escaped three releases

- v2.3.16's proxy hardcode happened to match the v2.3.16 engine — the
  drift was invisible until the next release.
- v2.3.17's Q10 cold-client smoke release-blocking gate
  (`tests/test_v2_3_17_cluster4_proxy_parity.py`) snapshotted
  `tools/list` and error envelope shape, NOT `initialize.serverInfo`.
- v2.3.18's pass_rate_pct rename did not touch the proxy's version
  surface and so didn't trip any test.
- The v2.3.17 plan's Q15 inside-first protocol was scoped to external
  eval rounds, not release tags. The protocol gap is closed in this
  release.

The Pilot's call-out caught the process gap inside the same session
that shipped v2.3.17 + v2.3.18, before the outside reviewer was sent
the lean prompt. Inside-first sequencing did its job — when actually
applied.

## [2.3.18] - 2026-04-27

Focused single-concern release: the Q3 `pass_rate_pct` rename. Closes
the v2.3.17 deferred item — wire field unification across every
surface that exposes a pass-rate value, plus the storage column
migration. Single canonical name, single canonical scale (percent
0–100, 1dp).

### Changed

- **`pass_rate_pct` is now the single canonical wire field on every
  surface that exposes a pass-rate value.** REST `/api/v1/stats`,
  `/api/v1/agents`, `/api/v1/contracts/{name}/quality-trend`,
  `/api/v1/rejection-summary`, `/api/v1/analytics/summary`,
  `/api/v1/audit/events/{event_id}` (and the in-memory equivalents on
  the MCP in-process server: `get_quality_metrics`, `list_agents`,
  `get_quality_trend`). Single name, single scale; no surface returns
  the bare `pass_rate` or the redundant `pass_rate_ratio`.
- **DuckDB `quality_stats.pass_rate` column renamed to
  `pass_rate_pct`** with a one-time migration that multiplies existing
  ratio values × 100. Idempotent — re-running the migration on an
  already-migrated DB is a no-op (SQLite `OperationalError` on
  `RENAME COLUMN` is caught and skipped). After migration, no bare
  `pass_rate` column remains anywhere in the stored schema.
- **Audit-event payload (`get_audit_event(event_id)` and
  `AuditEventDetail`)** emits `pass_rate_pct`. Same source of truth as
  the wire surfaces; auditors who replay an event get the same field
  name they saw at write time.

### Removed

- **`pass_rate_ratio` companion field** removed from every surface that
  emitted it (was added in v2.3.14 as a transitional dual-shape
  alongside `pass_rate`). Single canonical name closes the dual-shape
  debt.
- **Bare `pass_rate` field** removed from every wire response and
  every model field. Was previously emitted as percent on some surfaces
  (`monitoring.py`) and as ratio on others (`mcp_server.py`,
  `routes_analytics.py`, `quality_stats.py`) — exactly the
  inconsistency Persona B's Q3 finding named.

### Recurrence test

- **`tests/test_v2_3_18_q3_pass_rate_pct_rename.py`** (8 tests):
  - DuckDB column is `pass_rate_pct` on a fresh DB.
  - Legacy DB with `pass_rate` column is migrated: column renamed AND
    existing ratio values multiplied × 100 (proves migration ran).
  - `get_summary`, `get_windowed_summary`, `list_agents` all return
    `pass_rate_pct` and absent of `pass_rate` / `pass_rate_ratio`.
  - REST `/api/v1/stats` and `/api/v1/agents` enforce the same.
  - Audit-event payload from `get_event(event_id)` returns
    `pass_rate_pct`.
  PR/release blocks if any wire surface re-introduces the legacy names.

### Queen's Standard four-answer block

1. **Easy:** ship `pass_rate_pct` only on new surfaces, leave existing
   `pass_rate` / `pass_rate_ratio` everywhere for back-compat. Two
   names, two scales, the dual-shape debt persists indefinitely.
2. **Hard:** rename storage column, rename wire field on every existing
   surface, drop `pass_rate_ratio`, ship the recurrence test that
   blocks future re-introduction.
3. **Take:** hard. There are no real users — back-compat for an
   internal-only field is theatre.
4. **Recurrence:** 8-test contract assertion in same release. Blocks
   regression at PR time.

## [2.3.17] - 2026-04-27

The Persona B re-evaluation round produced a 19-finding outside report
plus inherited Persona A items. Rather than chase each finding locally
(the v2.3.10–v2.3.16 sprint pattern that produced the 28-item punch
list this release was triggered by), v2.3.17 ships seven structural
clusters paired with their recurrence tests in the same release —
Queen's Standard / Protocol 32 mechanic 1.

Sonnet pre-implementation review is now the default working pattern.
On Cluster 1, Cluster 3, and Cluster 4, Sonnet's read of the actual
code reframed the cluster substantially before any production code was
written — reducing the four originally-claimed F-A/F-D/F-F bugs to one
real bug + one transparency fix; redirecting F-C from a wrong-shape
"history rewrite" to the correct at-row-insert demotion; and locking
in the parity test with an explicit `KNOWN_ASYMMETRIES` allowlist that
v2.4 must drain to empty.

### Added

- **`effective_rule_hash` on every validate response (REST + MCP, F-J
  / Q4).** A 4th hash field alongside `entry_hash`, `content_hash`,
  `contract_hash`. The existing triplet is invariant to context;
  `effective_rule_hash` hashes the resolved Rule set actually used by
  the validator after override application. Two validate calls with
  the same record but different contexts that produce different rule
  sets now produce different `effective_rule_hash` values, closing
  the audit-replay gap Persona B named in F-J.

- **`context_warning` field on validate response (F-D, Pilot decision
  c).** When a context is supplied but not declared on the contract,
  the engine continues to use base rules (fail-open by design —
  contexts double as stats-tagging metadata for "demo", "ci", "test"),
  but the response now carries a `context_warning` string identifying
  the divergence. Authors who typo a real context name (`prodd` for
  `prod`) can now see the typo without breaking metadata-tag use.

- **`include_metadata: bool = false` request flag on validate (Q12).**
  When true, `engine_version` is included on the wire response. Default-
  off matches MCP reference-server minimalism. Durable per-call engine
  version is preserved on the audit-event payload retrievable via
  `get_audit_event(event_id)`.

- **`record_id` on MCP `validate_record` schema (F-Q).** Both proxy
  and in-process MCP surfaces declare `record_id` in
  `inputSchema.properties`. Caller code using `record_id` against REST
  works identically via MCP.

- **`list_audit_events` and `get_audit_event` MCP tools on both
  surfaces (F-L).** Closes the v2.3.x gap where REST had K1+K2 audit-
  event surfaces but MCP had none.

- **Three temporal rules on `mifid_transaction_report` exemplar
  (Q14, hard path, severity:error):**
  `trade_date_matches_execution_date` (regex on shape),
  `trade_date_not_in_future` (`compare_to: today, lte`),
  `execution_timestamp_not_in_future` (`compare_to: now, lte`).
  Closes Persona B's N-4 — `trade_date: 2030-01-01` previously
  passed; the third rule catches the self-consistent future-trade
  case (2030 trade + 2030 timestamp). Sonnet/Grok right-of-reply
  round confirmed T+0 only is the regulatory norm per RTS 22 Annex
  Table 2 + ESMA Q&A TR 9.1/TR 10.2 + FCA Market Watch 57+62.

- **44 new recurrence tests across 7 cluster test files.**

### Changed

- **`mifid_transaction_report.execution_timestamp_format` is now RTS
  25 microsecond UTC (Q13, option a).** Format regex:
  `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$`. Closes Persona B's
  N-1 four-way contradiction — rule-required claim, format rule,
  `explain_error` text, and JSON Schema export now align.

- **`/api/v1/stats?contract=X` actually scopes the response (F-H /
  N-7).** The proxy passed `contract` as a query param but
  `/api/v1/stats` did not declare it; FastAPI silently dropped the
  parameter and returned the unfiltered summary. The endpoint now
  accepts and applies the filter, scoping `by_contract`,
  `top_failing_fields`, `top_failing_fields_by_agent`, `recent_history`,
  `dimensions.by_severity`, and totals.

- **`top_failing_fields_by_agent` no longer leaks `"?"` as a field
  name (F-K / N-8).** The SQLite hydration path emits `"?"` because
  the aggregate persists rule_failure_counts but not field names.
  Aggregator output now transforms `"?"` to `field: null` plus
  `field_provenance: "unavailable"`.

- **`get_quality_trend(by=rule)` reports honest `data_confidence`
  (N-2).** Previously returned `data_confidence: "no_data"` and
  `pass_rate: 1.0` even when violations were present. Route now
  fetches `by=date` aggregation to compute `total_validations` when
  `by=rule` was asked; `pass_rate` is `null` per-rule.

- **`approve_contract` invariant: at most one ACTIVE history row per
  (contract, version) (F-C).** Before INSERTing a new ACTIVE row,
  the history backend demotes prior ACTIVE rows for the same
  (contract_name, version) to ARCHIVED. History remains append-only
  for chain integrity; the `status` column is correctly updated when
  truth changes. Canonical terminal status: `archived`.

- **MCP-only `validate_record` historical-hash + context path applies
  Rule objects, not raw dicts (F-A on MCP in-process).** Both MCP
  `_tool_validate_record` and `_tool_validate_batch` route through
  the new `Registry.get_rules_with_context_status` method so REST
  and MCP converge on identical rule resolution.

- **Proxy returns the same structured error envelope as the in-process
  server (F-I, V-1).** The proxy's loose `{"error": "..."}` dict shape
  is replaced with `{error: {error_code, kind, status, detail,
  remediation}}`. Subsumes V-1: tools that use `arguments[required_key]`
  without `.get()` now produce `INVALID_REQUEST` envelopes instead of
  leaking `KeyError` strings.

- **Three-way version-source consistency invariant (F-S).**
  `pyproject.toml == importlib.metadata.version("opendqv") ==
  /openapi.json info.version`. Was four-way; `/config` no longer
  exposes the field per Q11.

- **`reporting_firm_lei_format` and `executing_entity_lei_format`
  error messages state SHAPE-only (N-5).** No longer claim ISO 17442
  check-digit verification (which the rule does not perform). Full
  mod-97 verification deferred to v2.4 capability.

### Removed

- **`engine_version` dropped from `GET /config` (Q11, Sonnet option
  iv).** `/openapi.json info.version` is REQUIRED by the OpenAPI 3.x
  spec — that's the canonical surface. `/config` remains the operator-
  diagnostic endpoint for non-version fields. Closes a duplicate-
  exposure CRT170-J violation.

### Security / Hardening

- **Reserved `OpenDQV_SA_*` agent_id prefix is now rejected at the
  write boundary on all four validate surfaces (F-B / Cluster 2).**
  REST `POST /api/v1/validate` and `POST /api/v1/validate/batch` use
  Pydantic field validators; MCP `validate_record` and `validate_batch`
  on the in-process server use explicit guards returning
  `INVALID_AGENT_ID` envelopes. Combined with the v2.3.15 output-side
  suppression, a spoofed `OpenDQV_SA_*` identity can no longer be
  accepted, persisted, then hidden by design.

- **Cold-client MCP smoke is now a release-blocking gate (Q10 /
  Protocol 32 mechanic 3).** Both proxy and in-process probes against
  the actual built artifact, before `git tag` or `gh release create`.

### Deferred to v2.3.18 / v2.4

- **`pass_rate_pct` rename (Q3) — v2.3.18.** Wire rename + DuckDB
  column migration deserves its own focused release rather than landing
  alongside seven other clusters.
- **F-M (`create_contract_draft` on proxy)** — requires a new REST
  endpoint that does not exist today. Tracked in `KNOWN_ASYMMETRIES`.
- **F-E (`get_contract_jsonschema` 4-min hang in Claude Desktop
  transport)** — engine returns in 0.4s; wrapper-transport problem,
  not engine. Investigation task only.
- **N-3 negative price_min vs price_type yield/spread/basis_points**
  — separate domain contract (not mifid).
- **N-9 JSON Schema export improvements** (lookup→enum,
  not_empty→minLength:1).
- **Bundle-as-draft architectural change** — v2.4 CRT.
- **CRT-N proxy unification** — v2.4; parity test is the load-bearing
  protection until then.
- **ISO 17442 mod-97 check-digit capability** for LEI/ISIN — v2.4.

## [2.3.16] - 2026-04-26

### Changed

- **MCP proxy (`opendqv_mcp_proxy.py`) catches up with v2.3.15.** The
  in-process MCP server (`opendqv/mcp_server.py`) shipped the
  `include_system` parameter on `get_quality_metrics` and `list_agents`
  in v2.3.15; the proxy did not. v2.3.16 brings the proxy's tool
  inputSchemas and dispatcher in line — the suppression now works
  identically whether a client connects in-process or through the proxy.

  *Why this matters.* The dual-path discipline
  (`feedback_release_mcp_dual_path.md`) exists precisely so
  client-visible tool surfaces don't drift between the two entry
  points. v2.3.15 missed the proxy. v2.3.16 closes that gap before
  the next external eval.

## [2.3.15] - 2026-04-26

### Added

- **Reserved `OpenDQV_SA_*` agent_id prefix for OpenDQV-owned system
  traffic.** Smoke probes, demos, MCP self-tests and perf harnesses
  now sit under a clearly-namespaced prefix
  (`OpenDQV_SA_[Category]_[Scope]`). Customer-facing metrics endpoints
  suppress these by default — `/api/v1/stats`, `/api/v1/agents`, MCP
  `get_quality_metrics`, MCP `list_agents`. Pass `include_system=true`
  to surface them; each agent row carries an `is_system_agent` flag
  for diagnostic views. An explicit `agent_id=` filter bypasses
  suppression so callers always get exactly what they ask for.
  CRT173 / Persona B findings 26, 27, 28.

  *Why this matters.* The Persona B reviewer reading "production-shaped"
  metrics saw `impostor`, `cursor-walk`, `smoke-v239` mixed into the
  agent listing and read it as a tenant-isolation smell. The leak was
  cosmetic (dev/test agent_ids in a single-tenant dev DB), but the
  signal was real: customer-visible surfaces should not advertise
  internal traffic. Suppression is at the read surface only — no
  write-path rejection, since the prefix is self-evidently ours.

## [2.3.14] - 2026-04-26

### Added

- **`pass_rate_ratio` (0–1, 4dp) on every quality surface** alongside the
  legacy `pass_rate` (percent, 1dp). Two integrations had already pushed
  ratios through fields named `pass_rate` after assuming the unit;
  naming the unit at the field name removes the ambiguity. Emitted on
  `get_summary`, windowed and per-agent summaries, the agents listing,
  and per-contract quality metrics. The legacy `pass_rate` continues
  unchanged. CRT173 / Persona B finding 20.

- **`mode` and `would_have_failed` always populated on validate
  responses.** Previously `null` in enforcement mode (the default),
  forcing every caller to defensively branch on null. Now `mode`
  always returns `"enforcement"` or `"observation_only"` and
  `would_have_failed` always returns `not valid` (single) or
  `summary.failed > 0` (batch). Wire shape is deterministic.
  CRT173 / Persona B finding 25.

### Changed

- **MCP errors return a structured envelope.** Every tool that
  previously emitted `{"error": "<string>"}` or `"Error: {exc}"` now
  returns `{"error": {error_code, kind, status, detail, remediation}}`.
  Stable, machine-readable error codes (e.g. `CONTRACT_NOT_FOUND`,
  `BATCH_TOO_LARGE`, `MISSING_CREATED_BY`, `DRAFT_RATE_LIMITED`,
  `INTERNAL_ERROR`) replace ad-hoc string matching, and every error
  carries an actionable `remediation` hint. Single source for all 22
  error sites in `mcp_server.py`. CRT173 / Persona B finding 24.

- **`confidence_note` always populated as a string.** `medium` and
  `high` bands now return `""` instead of `None`. The wire shape was
  previously three-state: null, absent, or a string — two states too
  many. `quality_confidence()` now returns `tuple[str, str]`. CRT173
  / Persona B finding 23.

### Documentation

- **`contract_hash` field marked deprecated** in API model
  descriptions. Preserved on the wire as an alias of `entry_hash` for
  v2.3.x; removal targeted for v2.4. New integrations should read
  `entry_hash` and `content_hash`. CRT173 / Persona B finding 21.

- **Window field semantics** documented inline in `monitoring.py`:
  `window_hours` is the canonical caller-requested window;
  `effective_window_seconds` reports actual data coverage from the
  oldest event to now; `requested_window_hours` is deprecated in
  favour of `window_hours`. CRT173 / Persona B finding 22.

## [2.3.13] - 2026-04-26

### Added

- **`total_error_violations` / `total_warning_violations`** in the
  metrics surface (`get_summary`, `get_quality_metrics`). Names what
  the math is — *rule-violation sums*, not record counts. The legacy
  keys `total_errors` / `total_warnings` continue to ship as aliases
  and will be removed in v2.4. Counter semantics are now documented
  on every MCP tool description: `total_validations` / `total_pass` /
  `total_fail` are RECORD counts; `total_error_violations` /
  `total_warning_violations` are VIOLATION sums (a single failing
  record with N broken rules contributes N). CRT173 / Persona B
  finding 14.

- **`p99_9_ms` and `max_ms` on every latency stats surface** — both
  the global `_latency_stats` and per-contract `get_contract_latency`.
  p99 alone hides outlier behaviour at high traffic; the long tail
  is what wakes ops at 3am. CRT173 / Persona B finding 18.

- **`top_failing_rules_ranked` array of `{rule, count}`** on every
  trend surface, alongside the legacy `top_failing_rules` dict. JSON
  dicts have no inherent ordering and cross-contract rule-name
  collisions silently overwrite — the ranked array is the canonical
  shape from v2.4. CRT173 / Persona B finding 19.

- **`GET /api/v1/agents`** — list the source-systems that emitted
  validation traffic in the window. Returns
  `[{agent_id, total_validations, total_pass, total_fail, pass_rate,
  last_seen}]`, sorted by traffic volume desc. Closes the gap where
  operators had to filter by `agent_id` without first being able to
  enumerate the values. New MCP tool `list_agents` mirrors it on both
  the in-process server and the proxy. CRT173 / Persona B finding 16.

- **Multi-dimensional quality trend.** `GET /contracts/{name}/quality-trend?by=date|agent|context|rule`
  regroups the same underlying batch validation history along whichever
  dimension the caller wants to diagnose. `by=date` (default) preserves
  the exact legacy shape; `by=agent`, `by=context`, `by=rule` return
  buckets keyed by `key` (rule mode adds a `violation_count` field and
  is sorted desc). Mirrored on the MCP tool `get_quality_trend`. CRT173
  / Persona B finding 17.

### Changed

- **Warning aggregation regression-pinned.** 26 bundled contracts have
  `severity: warning` rules; the path that increments
  `total_warning_violations` and `dimensions.by_severity.warning` is
  now under explicit invariant test (no behavioural change — just a
  regression net so a future refactor cannot silently zero out the
  warning bucket). CRT173 / Persona B finding 15.

## [2.3.12] - 2026-04-26

### Added

- **Uniform constraint exposure on `GET /api/v1/contracts/{name}`.**
  `RuleInfo` now surfaces `pattern`, `min`, `max`, `min_length`,
  `max_length`, `format`, `compare_to`, `compare_op`, `min_age`,
  `max_age`, `allowed_values`, `lookup_file`, `checksum_algorithm`,
  and `negate` on every rule. Previously each rule type bled different
  constraint fields onto the response — agents had to know the rule
  type before they could read its bound. Now the contract surface is
  uniform: the value is `null` when not applicable, populated when it
  is. CRT173 / Persona B finding 8.

- **`GET /api/v1/contracts/{name}/versions`** — lean version listing
  (metadata only, no rule bodies). Returns `version`, `status`,
  `entry_hash`, `content_hash`, `created_at`, `owner`, `owner_team`,
  `approved_by`, `proposed_by` for each historical snapshot. Use to
  drive a version picker or pin a downstream call to a specific hash
  via `validate_record(hash=...)` without paying the cost of streaming
  every rule body. New MCP tool `list_versions` mirrors it. CRT173 /
  Persona B finding 9.

- **`validate_record(hash=...)` and `validate_batch(hash=...)` accept a
  `content_hash` (or `entry_hash`) to pin validation to a specific
  historical contract version.** Returns 404 when the hash does not
  match a known history entry — silent fallback to the latest version
  is a regulator-grade hazard for point-in-time replay. Wired through
  REST, the bundled MCP server, and the proxy. CRT173 / Persona B
  finding 10.

- **`GET /api/v1/contracts/{name}/diff` accepts `hash_a` + `hash_b`.**
  Compares two historical snapshots identified by entry_hash or
  content_hash and returns `rules_added`, `rules_removed`,
  `rules_changed`, `metadata_changed`, plus `from_hash` / `to_hash`
  on the response so the payload is self-documenting. The existing
  version-pair mode is preserved for backward compatibility. New MCP
  tool `compare_contracts` exposes the hash-pair surface. CRT173 /
  Persona B finding 11.

- **`GET /api/v1/contracts/{name}/jsonschema`** — emits a JSON Schema
  draft 2020-12 document derived from the contract's rules. Maps
  `not_empty` → `required[]`, `regex` → `pattern`, `min`/`max` →
  `minimum`/`maximum`, `min_length`/`max_length` →
  `minLength`/`maxLength`, `allowed_values` → `enum`, `date_format` →
  `format: date` or `date-time`. Cross-field and stateful rules
  (`unique`, `compare`, `required_if`, `lookup`) cannot be expressed in
  plain JSON Schema and are surfaced under `x-opendqv-unmapped` —
  consumers see exactly what was lost in translation. Also accepts
  `?context=X` to emit the schema for a context's effective rule set.
  New MCP tool `get_contract_jsonschema`. CRT173 / Persona B finding 12.

- **`GET /api/v1/contracts/{name}` accepts `?context=X`.** Returns the
  effective rule set with the named context's overrides resolved —
  what `validate_record(context=X)` would actually run. Composes with
  `?hash=` and `?version=`. The MCP `get_contract` tool gains a
  matching `context` parameter. CRT173 / Persona B finding 13.

## [2.3.11] - 2026-04-26

### Fixed

- **`date_format` rule honours the contract's declared format strictly.**
  Previously a rule like `format: YYYY-MM-DD` would silently accept
  `"26/04/2026"` because the implementation fell through to a permissive
  default. The validator now translates human-readable patterns
  (`YYYY-MM-DD`, `DD/MM/YYYY`, `YYYY-MM-DD HH:MM:SS`) to strftime codes,
  so the rule enforces what its `error_message` claims. When no `format`
  is declared the default is ISO 8601 (date or datetime) — locale-ambiguous
  formats are never silently accepted. Both the Python single-record path
  and the DuckDB batch path (now using `TRY_STRPTIME` instead of
  `TRY_CAST AS DATE`) share the translator. CRT173 / Persona B finding 6.

- **Context overrides keyed by rule name no longer mint phantom rules.**
  Previously, a context override keyed by a rule name (e.g.
  `proof_of_play.yaml`'s `revenue_ceiling: { severity: error, ... }`)
  would not match any rule's `field` and would fall through to a
  fallback that synthesised a `not_empty` rule whose `field` was set
  to the rule name. The synthetic rule fired against a column that
  did not exist, producing error envelopes with `field` set to the
  rule name (e.g. `"revenue_ceiling"` instead of `"revenue_gbp"`),
  the wrong `error_code` prefix (`OPENDQV_NOT_EMPTY_*`), the wrong
  `suggested_fix` template, and poisoning `top_failing_fields[]`
  aggregation. Resolution order is now: rule-name match (specific,
  modifies one rule) → field-name match (broad, modifies all rules
  on that field, e.g. `customer.kids_app.age` → both `age_minimum`
  and `age_reasonable`) → mint a synthetic rule for genuinely new
  constraints. Both syntaxes are supported; the resolved error
  envelope always carries the original rule's `field`, `type`, and
  `error_code`. CRT173 / Persona B finding 7.

## [2.3.10] - bundled into 2.3.11 (no separate tag)

### Fixed

- **`/validate/batch` with empty records now returns HTTP 400.**
  Previously a request with `records: []` returned a silent
  `{summary: {total: 0, passed: 0, failed: 0}, results: []}` —
  CI assertions like "passed > 0 and failed == 0" passed on
  empty batches, masking upstream filter bugs. Matches Cloud's
  behaviour. Detail: `"records must not be empty"`.

- **`compare` rule's `suggested_fix` now branches on cross-time
  vs cross-field sub-cases.** Previously a rule like
  `created_date_not_future` (which compares a field to `now`)
  returned the cross-field template ("satisfies the cross-field
  comparison in the error message"), which was nonsensical for
  temporal comparisons. The template now consults the rule's
  `compare_to`: temporal sentinels (`today`, `now`) get a
  date/time-aware hint; named fields get a hint that names the
  other field; absent `compare_to` falls back to a generic line.

- **`uptime_seconds` is now returned as an integer.** Previously
  rendered with microsecond precision (`39710.428693`) which is
  meaningless on a process-uptime field.

### Changed

- **`validate_batch` MCP tool description** now documents the
  ~70ms fixed setup cost and the empty-batch rejection. For
  batches under ~70 records, individual `validate_record` calls
  are faster.

- **`validate_record` MCP tool description** now clarifies the
  trust distinction between `caller_principal` (server-derived
  from JWT `sub`, trustable) and `agent_id` (caller-asserted,
  not trustable).

Found via CRT173 / Persona B cross-engine evaluation. All five
items are 🟡 polish severity — no client migration required.

## [2.3.9] - 2026-04-26

### Added

- **`GET /audit/events` and `GET /audit/events/{event_id}` — auditor-readable
  surface over the `quality_stats` audit table.** Previously, every
  `/validate` and `/validate/batch` call wrote a row to `quality_stats`
  recording the contract, version, agent_id, server-derived
  `caller_principal`, mode, and pass/fail counts — but the only way to
  read those rows back was to open the SQLite file directly. There was
  no API surface for an auditor to ask "what did caller X submit
  against contract Y last week, and was any of it rejected?"
  - `GET /audit/events/{event_id}` (K1) returns one row by the
    `event_id` UUID emitted on the original validation response,
    including JSON-decoded `rule_failure_counts`. 404 if not found.
  - `GET /audit/events` (K2) lists rows in `recorded_at DESC, id DESC`
    order with cursor pagination. Filters: `contract`, `contract_version`,
    `context`, `since` (default: 24 hours ago), `until`, `agent_id`,
    `caller_principal`, `valid` (true ⇒ `failed=0 AND total_records>0`,
    false ⇒ `failed>0`), `mode`, `cursor`, `limit` (1–1000, default
    100). The list response echoes `effective_since` so a client can
    detect that the default 24h window was applied. `has_more` is
    computed via a `limit+1` lookahead so the boundary case where the
    last page is exactly `limit` rows is correct.
  - Per-record validation errors are not stored on the audit row —
    they live in the optional TRACE_LOG (`AUDIT_MODE=signed`).

  Both endpoints are auth-gated to **admin or auditor**, matching
  `/trace/verify` and `/config`.

  **v2.4 caveat — per-contract auditor scoping.** Today the auditor
  role is global. An auditor can pass any `contract` filter and read
  `caller_principal` values across all contracts. For multi-tenant SaaS
  deployments, per-contract auditor scoping must be added in
  `security/auth.py` before this endpoint can be safely exposed across
  tenants. Until then, this surface assumes a single-tenant trust
  boundary. The caveat is documented inline in
  `opendqv/api/routes_audit_events.py`.

  Found via CRT172 / K1 + K2 audit. Working principle (extends
  CRT170/J1, /J3, /J4, /J6, /J2): a response field's value must reflect
  what its name claims. Each filter is mapped 1:1 to a column on
  `quality_stats`; cursor pagination uses the `(recorded_at, id)`
  integer-PK tiebreaker so ordering is total even when rows share a
  millisecond.

  No client migration required — additive endpoints.

## [2.3.8] - 2026-04-26

### Added

- **`GET /config` — consolidated tenant configuration snapshot,
  auth-gated to admin or auditor.** Previously, an auditor wanting to
  confirm "what `AUTH_MODE`, `AUDIT_MODE`, federation state, and rate
  limits is this node actually running?" had to read three surfaces
  (`/`, `/health` extended, the `opendqv.config` module) and would
  still miss federation, MCP, and policy values. The new endpoint
  returns one structured response with named sections:
  - `auth` — mode, token expiry, secret-key insecurity flag
  - `audit` — mode (basic/signed), proxy header trust
  - `storage` — DB backend, contracts dir, presence of DB URL
  - `limits` — batch, isolation, SSE caps
  - `rate_limits` — default/validate/tokens, active flag
  - `federation` — federated mode, presence of upstream/join token
  - `mcp` — remote mode, presence of API URL/token
  - `policy` — strict-draft-validation, contract edit mode

  **Secrets are deliberately omitted.** `SECRET_KEY`, `DB_URL`,
  `JOIN_TOKEN`, and `MCP_TOKEN` values are never returned — only a
  boolean indicator of presence (e.g. `auth.secret_key_insecure`,
  `mcp.token_set`). Test guards in
  `tests/test_crt172_k5_config_endpoint.py::TestConfigSecretsNeverLeak`
  pin this contract.

  Found via CRT172 / K5 audit. Working principle (extends CRT170/J1,
  /J3, /J4, /J6, /J2): a response field's value must reflect what its
  name claims. Each section block is named for the regulatory concern
  it represents.

  No client migration required — additive endpoint.

## [2.3.7] - 2026-04-26

### Added

- **`caller_principal` is now returned on every validation response and
  recorded on every audit row — server-derived from the authenticated
  token, cannot be spoofed.** Previously, `agent_id` was the only
  caller-attribution field on a validation response. It is
  caller-asserted: any client could send `{"agent_id": "anyone"}` in
  the request body and have that string echoed in the response and
  written to the SQLite audit row. There was no field on the response
  whose value was provably the authenticated identity, so a downstream
  system could not use the response alone to attribute a validation
  back to a specific token.

  `caller_principal` closes that gap. It is derived server-side from
  the JWT `sub` claim (or `"anonymous"` in `AUTH_MODE=open`) and
  appears on:
  - `POST /api/v1/validate` → `ValidateResponse.caller_principal`
  - `POST /api/v1/validate/batch` → `BatchValidateResponse.caller_principal`
  - the `caller_principal` column on `quality_stats` (idempotent
    `ALTER TABLE` migration on first boot of v2.3.7)

  `agent_id` is preserved unchanged for self-labelling and session
  correlation. The two fields now have orthogonal semantics:

  | Field | Source | Trust | Use |
  |---|---|---|---|
  | `agent_id` | request body | caller-asserted | session/agent label |
  | `caller_principal` | JWT `sub` | server-verified | audit attribution |

  Found via CRT170 / J2 audit. Working principle (extends CRT170/J1,
  /J3, /J4, /J6): a response field's value must reflect what its name
  claims. `caller_principal` claims to be the authenticated identity
  and provably is.

  No client migration required — the new field is additive. Old call
  sites that don't pass `caller_principal` continue to work; the
  column defaults to empty string.

## [2.3.6] - 2026-04-26

### Changed (client-visible breaking change)

- **`error_code` is now rule-instance-shaped, not rule-type-shaped.**
  Previously, every rule of the same type collapsed to the same code:
  `valid_email`, `valid_phone`, and `username_format` (all `regex`) all
  returned `OPENDQV_REGEX_001`, so consumers using `error_code` as a
  routing key in dead-letter queues could not distinguish "bad email"
  from "bad phone number" — the response field's name (`error_code`)
  did not match its meaning. Codes now encode the actual rule:

  ```
  before: OPENDQV_<TYPE>_001
  after:  OPENDQV_<TYPE>_<RULE_NAME>
  ```

  | Rule | Before | After |
  |---|---|---|
  | `valid_email` (regex) | `OPENDQV_REGEX_001` | `OPENDQV_REGEX_VALID_EMAIL` |
  | `valid_phone` (regex) | `OPENDQV_REGEX_001` | `OPENDQV_REGEX_VALID_PHONE` |
  | `name_required` (not_empty) | `OPENDQV_NOT_EMPTY_001` | `OPENDQV_NOT_EMPTY_NAME_REQUIRED` |

  Single source of truth: `Rule.cached_error_code` (`rule_parser.py`).
  Both the single-record and batch (DuckDB) paths now read from the same
  cached value, so they cannot diverge.

  **Migration.** Clients matching exactly on the old code must update;
  clients matching on the type prefix continue to work:

  ```python
  # before: dead-letter on regex failure
  if err["error_code"] == "OPENDQV_REGEX_001":         # breaks
      ...
  # after — by rule type (prefix match, recommended for category routing)
  if err["error_code"].startswith("OPENDQV_REGEX_"):   # works
      ...
  # after — by specific rule (exact match, recommended for fine-grained routing)
  if err["error_code"] == "OPENDQV_REGEX_VALID_EMAIL": # works
      ...
  ```

  Found via CRT170 / J4 audit; covered by
  `tests/test_crt170_j4_error_code_instance.py` (15 tests) plus an
  inverted assertion in `tests/test_smoke.py::TestErrorCodesSmoke`.
  Documentation updated in `docs/error_codes.md`. Working principle
  (extends CRT170/J1, /J3, /J6): a response field's value must reflect
  what its name claims. `error_code` claims to identify the rule that
  failed; it now does.

## [2.3.5] - 2026-04-26

### Added

- **`data_confidence` band now appears on every quality analytics
  response.** Previously, the confidence band (`no_data` / `low` /
  `medium` / `high`) and accompanying `confidence_note` shipped only on
  `get_quality_metrics` (MCP) and the `/stats`-derived REST surface.
  `get_quality_trend` and `get_rule_velocity` returned numbers without
  any signal of how much underlying data they were derived from, so a
  client could not tell a 100% pass-rate built on 3 validations apart
  from one built on 30,000. Both tools, plus their REST counterparts
  `GET /api/v1/contracts/{name}/quality-trend` and
  `GET /api/v1/analytics/rule-velocity`, now return:
  - `data_confidence` — `no_data`, `low` (<10), `medium` (<100), `high`
  - `confidence_note` — caveat string when confidence is `no_data` /
    `low`, otherwise `null`
  - `total_validations` — the underlying count the band was computed
    from (sum across days for trend; window-scoped count for velocity)
  Single source of truth lives in
  `opendqv.core.quality_stats.quality_confidence(total)`; both MCP
  tools and both REST endpoints call it, so thresholds and copy stay
  in sync. Found via CRT170 / J6 audit. Working principle (extends
  CRT170/J1, /J3): a response surface that reports a metric must also
  report enough context for the consumer to judge that metric's
  reliability.

  No client migration required — the new fields are additive on the
  response.

## [2.3.4] - 2026-04-25

### Changed (client-visible behaviour)

- **`POST /api/v1/validate` with `observe_only=true` now returns the real
  `valid` value.** Previously, observation mode hardcoded `valid: true`
  in the response body even when the record failed every rule, forcing
  callers to read `would_have_failed` to recover the truth. The response
  field's name (`valid`) now matches its meaning. Observation mode's
  blocking semantic is unchanged: HTTP is always 200, downstream systems
  do not block, violations are still reported in `errors[]`. The
  redundant `would_have_failed` field is retained for backward
  compatibility — in observation mode it is the negation of `valid`.
  Found via CRT170 / J1 audit; covered by
  `tests/test_observe_only.py::TestJ1ValidCoherenceAcceptance` plus
  realigned assertions across `test_observe_only.py` and `test_smoke.py`.
  Working principle (extends CRT170/J3): a response field's value must
  reflect what its name claims. Observation mode is a *blocking* policy,
  not a truth policy.

  Migration: clients that read `valid` to mean "was this record valid in
  reality" already worked correctly under the prior shape *only* in
  enforcement mode and were silently broken in observation mode. They
  now work correctly in both. Clients that read `valid` to mean "did the
  request return 200" should switch to checking `r.status_code` directly.

## [2.3.3] - 2026-04-25

### Fixed

- **Format-class rules no longer double-fire on absent fields.** When a
  contract declared both `not_empty` and a format-class rule (e.g.
  `date_format`, `regex`, `min`, `max`, `range`, `min_length`,
  `max_length`, `compare`, `checksum`, `cross_field_range`,
  `conditional_lookup`, `geospatial_bounds`, `age_match`, `age`) on the
  same field, an empty record reported **two errors for the same fact**
  — one from `not_empty`, one from the format-class rule firing on the
  None / empty-string value. The format-class rules now skip absent
  values (None, missing key, whitespace-only string) and `not_empty` is
  the single catcher for absence. Both the single-record handlers and
  the batch DuckDB SQL queries are covered. The relational-class rules
  (`compare`, `cross_field_range`, etc.) skip when the **target** field
  is absent but still fail when a present target references an **absent
  counterpart** (a real cross-field error). Found via CRT170 / J3 audit;
  covered by `tests/test_rule_coverage.py::TestAbsentFieldSkipping` and
  realigned assertions across `test_rule_coverage.py`, `test_core.py`,
  `test_geospatial.py`, `test_p1_features.py`. Working principle: a
  presence-class rule is the single catcher for absence; format-class
  rules characterise the shape of a value and have nothing to say about
  an absent one.

## [2.3.2] - 2026-04-25

### Fixed

- **`GET /contracts/{name}?hash=<historical_hash>` now echoes the requested
  hash on the response.** Previously the endpoint correctly returned the
  historical contract body but reported the LATEST `entry_hash` /
  `content_hash` / `contract_hash` for that contract version, not the
  hashes of the snapshot whose body was returned. Cause: the response-
  shape code resolved the body by hash but then walked history matching
  by `version` only; when two history entries shared a version (e.g. a
  symmetric in-place description edit) it picked the most recent entry's
  hashes. The lookup now matches the snapshot whose `entry_hash` or
  `content_hash` equals the requested value, so the body and the hash
  fields always agree. Found by an external reviewer running a CRT169
  symmetric-edit round-trip; covered by
  `tests/test_versioning.py::TestHistoricalHashEcho`.

### Changed

- **`contexts` array in `GET /contracts/{name}` is now alphabetically
  sorted.** Previously the response used insertion order, which was
  deterministic within a single boot but could change across reloads
  if the YAML key order changed. Alphabetical ordering is stable across
  reloads and across nodes, which makes it safer for diffing audit
  responses. Clients that depended on insertion order for UI display
  should re-sort client-side if a different order is needed.

## [2.3.1] - 2026-04-25

### Fixed

- **`opendqv_mcp_proxy.py` advertised version string.** The proxy's
  `initialize` response reported `serverInfo.version: 2.2.5` even after
  the v2.2.6/v2.2.8/v2.3.0 releases — a hardcoded string that was
  missed during those bumps. Now reports `2.3.1`. No tool behaviour
  changed; this only affects the version string Claude Desktop and other
  MCP clients see at handshake time. Spotted by a stdio-level smoke
  test of the proxy after v2.3.0 shipped.

## [2.3.0] - 2026-04-25

### Changed — hash domain expansion (CRT169) — BREAKING for hash values

- **Hash domain now covers every semantically meaningful contract field.**
  `entry_hash` is computed over: `name`, `version`, `status`, `owner`,
  `owner_email`, `owner_team`, `asset_id`, `description`,
  `downstream_consumers`, `rules`, `contexts`, plus the chain fields
  (`prev_hash`, `opendqv_node_id`, `updated_at`). Pre-v2.3.0 chain entries
  hashed only `version`/`status`/`description`/`owner`/`rules`/`contexts`,
  so edits to `owner_email`, `owner_team`, `asset_id`, or
  `downstream_consumers` could update a contract without producing a new
  chain entry — the audit trail silently pointed at a stale snapshot.
- **New `content_hash` companion to `entry_hash`.** `content_hash` covers
  the content fields only (excludes `prev_hash`, `opendqv_node_id`,
  `updated_at`), so two byte-identical contracts share `content_hash`
  even when recorded at different times or on different nodes. Both
  hashes are returned on `validate`, `validate/batch`, and
  `GET /contracts/{name}` responses; `?hash=<value>` accepts either.
- **Canonical JSON serialisation for hash inputs.** `sort_keys=True`,
  `separators=(",", ":")`, `ensure_ascii=False` — guarantees byte-stable
  hashing across Python versions and dict insertion orders.
- **Scrub-and-restart migration.** On first boot under v2.3.0, the
  engine deletes all chain entries with `domain_version < 2` and
  re-records the current state of every contract under the v2 hash
  domain. Idempotent across boots; no manual intervention required.
- **CI guard against silent hash-domain drift.** A new test in
  `tests/test_versioning.py::TestHashDomainCompleteness` introspects
  `DataContract.model_fields` and fails CI if a new field is added
  without an explicit content/exclusion classification — preventing
  a future CRT169 from happening twice.
- **Response shape additions.** `entry_hash` and `content_hash` join
  the existing `contract_hash` (which is now an alias of `entry_hash`,
  retained for backward compatibility) on validate, batch validate, and
  `GET /contracts/{name}` responses.

This release is a deliberate breaking change to chain hash values,
not to the public API surface. Hashes captured under v2.2.x will not
match any chain entry after the upgrade — clients pinning to a prior
hash should re-fetch from `validate` or `GET /contracts/{name}` and
store the new value. OpenDQV is pre-launch; no external customers are
known to depend on pre-v2.3.0 hashes.

## [2.2.8] - 2026-04-25

### Fixed — MCP proxy dual-path consistency (CRT168 PR-A follow-up)

- **`opendqv_mcp_proxy.py` now exposes the `hash` parameter on
  `get_contract`.** v2.2.6 added `?hash=<contract_hash>` to the engine
  and to `opendqv/mcp_server.py`, but the standalone stdio bridge that
  ships for Claude Desktop integrations carries its own hand-maintained
  inputSchema and URL routing, and it was missed. Buyers connecting via
  the proxy saw only `name` and `version` on the tool schema, with no
  way to pin a contract by hash.
- **URL routing in the proxy was broken for `version` too.** The
  previous handler routed `version` through the `/at?version=` timestamp
  endpoint, which returned 422 without a timestamp. The proxy now hits
  `/api/v1/contracts/{name}` directly with `?hash=` taking precedence
  over `?version=`, matching the engine API.

No engine logic changed in this release; the version bump exists so
that buyers and reviewers can identify which `opendqv_mcp_proxy.py`
revision is on disk by checking `engine_version` on a validate
response.

## [2.2.7] - 2026-04-25

### Added — audit credibility part 2 (CRT168 PR-B + PR-C)

- **`lookup_source` field on explainer + `explain_error` API.** A logical,
  user-facing name for the reference list backing a `lookup` rule
  (e.g. `universal_currency`), separate from the engine-internal
  `lookup_file` constraint. Stops the server's `ref/<filename>.txt`
  filesystem path leaking into the human explanation that ships in
  audit/regulator-facing copy.
- **`OWNER_EMAIL_MISSING` linter warning.** Every contract should declare
  a contact in `contract.owner_email`; without one the audit trail is
  anonymous when a regulator follows up. Companion `OWNER_EMAIL_INVALID`
  warning catches obvious typos / placeholders.
- **`UNIQUE_RULE_MISSING_SCOPE_NOTE` linter warning.** `unique` rules
  must qualify scope in their `error_message` (batch / file / dataset /
  etc.). The engine de-duplicates within the input batch only — bare
  "must be unique" overstates coverage to a reviewer.
- All 41 bundled contracts now ship with
  `owner_email: opendqv@bgmsconsultants.com` and explicit batch-scope
  wording on every `unique` rule. Regulatory contracts (DORA, HIPAA,
  MiFID, SOX, ICH-GCP) carry an additional note that cross-batch
  uniqueness against the master register is the upstream system's
  responsibility.

### Fixed

- `lint_contract_yaml` previously read `rules` only at the YAML top
  level, which silently no-op'd rule-level checks on bundled contracts
  that nest under `contract.rules`. The linter now accepts both
  structures.

## [2.2.6] - 2026-04-25

### Added — audit credibility (CRT168, external-eval driven)

- **Server-generated `event_id` on every validate response.** Every
  `POST /api/v1/validate` and `POST /api/v1/validate/batch` response now
  carries a UUID v7 (RFC 9562) `event_id` — the audit primary key for that
  call. Batch responses additionally carry a per-record `event_id` on each
  `BatchResultItem`, so every record is independently addressable in the
  audit trail. Persisted on the corresponding row in `quality_stats` (new
  `event_id TEXT` column with index, idempotent migration).
- **`GET /api/v1/contracts/{name}?hash=<contract_hash>`** — retrieve the
  exact historical contract version that produced a given `contract_hash`
  on a prior validate response. Hash lookup takes precedence over
  `?version=`. Required for regulator-grade point-in-time audit retrieval
  (EMA, MiFIR, Basel III workflows). MCP `get_contract` tool exposes the
  same `hash` parameter.
- **`opendqv.core._uuid7.uuid7()`** — internal RFC 9562 §5.7 UUID v7 shim.
  Stays in place permanently; not contingent on the Python 3.14 stdlib
  addition.

### Why

External regulator-facing review (Data Governance Lead persona, MCP eval,
2026-04-25) flagged that responses returned `record_id: null` and that
`get_contract` could not retrieve a contract by its hash — both blockers
for credible point-in-time audit retrieval. CRT168 scoped the fix.

## [2.2.5] - 2026-04-18

### Added

- **`opendqv fork <src> <dst>`** — copy a contract to a new name as a clean DRAFT.
  Rewrites `name:`, `version: "1.0"`, `status: draft`, and `asset_id:` in place
  while preserving all comments, descriptions, and rules from the source. One
  command replaces the `cp + edit name: field + reset version` workflow — and
  removes the footgun where a forgotten `name:` edit caused `opendqv validate`
  to return "not found" despite `opendqv lint` passing.
- **Linter rule `FILENAME_NAME_MISMATCH`** — `opendqv lint` now errors when the
  filename stem differs from the YAML's internal `name:` field. Catches the
  same footgun for users who copy files manually instead of using `fork`.

## [2.2.4] - 2026-04-17

### Changed

- **Contracts now ship in the wheel.** The 43 bundled YAML contracts plus their
  reference lookup files have moved from `./contracts/` at repo root to
  `opendqv/contracts/` inside the package. Pip-install users get the full library
  as the default `CONTRACTS_DIR` — `opendqv list` works out of the box with zero
  configuration. Dev and Docker workflows unchanged in behaviour: `OPENDQV_CONTRACTS_DIR`
  still overrides, and the Docker compose mount points at the new path.
- **`opendqv init --all`** — new flag copies every bundled contract (43+ regulated
  domains) plus the reference lookup files into the target directory for a writable
  working copy. Default `opendqv init` still writes the single starter contract.
- Tagline unified across every user-facing surface: *"Trust is easier to build than
  to repair."* CLI `--version`, onboarding wizard, Streamlit sidebar, CLI docs, MCP
  docs — all aligned with README and Protocol 29.

## [2.2.3] - 2026-04-16

### Fixed

- **4 broken `max_length` rules** in banking_transaction (reference, 18 chars),
  fmcg_product (brand, 70), retail_product (product_name, 100), and media_content
  (title, 255). All used `max:` instead of `max_length:` in YAML — the Pydantic
  alias mapped `max` to `max_value`, leaving `max_length=None`. Rules silently
  never fired. Found via MCP-driven sample record audit.
- **proof_of_play sample records** — `SGMEDIA` exceeded `{2,6}` panel_id prefix
  limit, advertiser_id values padded to 8 digits after regex tightening (f959870).
- **16 sample record files** aligned with v1.1 contracts. 11 full rewrites
  (field name changes from v1.0→v1.1), 5 minor fixes (data/comment corrections).
  142/142 sample records now validate correctly against their contracts.
- **3 broken `min_length` rules** — same alias trap as `max_length`. banking_transaction
  (account_number, 6 chars) and logistics_shipment (origin/destination_country, 2 chars)
  used `min:` instead of `min_length:`.
- MCP proxy version hardcoded — updated to 2.2.3.
- CVE-2026-40347: bumped python-multipart 0.0.22 → 0.0.26.

### Added

- **Contract linter warnings** `MAX_LENGTH_ALIAS_CONFUSION` and
  `MIN_LENGTH_ALIAS_CONFUSION` — `opendqv lint` now catches `max:` on `max_length`
  rules and `min:` on `min_length` rules at author time.
- **`docs/rules/core_rules.md`** — YAML syntax reference for all 13 core rule types
  with correct field keys and a Common Pitfalls section.

## [2.2.2] - 2026-04-12

### Fixed

- MCP server version was hardcoded as `"1.8.4"` — now reads from `config.ENGINE_VERSION` dynamically

## [2.2.1] - 2026-04-12 — PICK Sprint: Engine Quality

Systematic code quality sprint using PICK methodology (ease × benefit quadrants).
32 findings audited, 15 shipped (12 Implement + 3 Challenge), zero regressions.

### Security

- **Removed `yaml.full_load()` fallback** in `core/contracts.py`. The fallback could
  deserialize arbitrary Python objects (RCE vector). Zero contracts used Python tags.
  Now raises `RuntimeError` with a clear remediation message. `yaml.safe_load()` only.

### Performance

- **O(n²) → O(n) grouped uniqueness** in `validate_batch()`. Replaced nested loop
  with single-pass `defaultdict` grouping. Benchmarks: 48× faster at 100 records,
  954× faster at 2,000 records. 10K records: ~55 min → 0.8s.
- **Hot-path micro-optimisations** — `_COMPARE_OPS` dict, `_UNSAFE_FIELD_CHARS` regex,
  and `_parse_date()` hoisted to module level. `fields_validated` moved above batch loop.

### Changed

- **Dispatch table for `_check_rule()`** — 417-line if/elif chain (23 branches)
  extracted into 23 handler functions + `_RULE_HANDLERS` dispatch dict. Adding a
  new rule type now requires one function + one dict entry. Hardcoded known-types
  tuple removed.
- `ValidationError` exported from `opendqv.sdk` — users of `guard()` decorator can
  now catch errors without importing from private submodules.
- PEP 561 `py.typed` marker added at package root (was only in subpackages).
- PyPI classifiers: `Framework :: FastAPI`, `Typing :: Typed`. Changelog URL added.
- `codecov-action` pinned to SHA in CI.
- 8 `write_text()` calls in `cli.py` fixed with `encoding="utf-8"` (Windows compat).
- 3 redundant local `datetime` imports removed from `contracts.py`.

### Fixed

- **62 broken import paths** across 27 docs files — all `from sdk import` →
  `from opendqv.sdk import`, all `python -m cli` → `python -m opendqv.cli`.
  Every pip user following any code example would have hit `ModuleNotFoundError`.
- `test_cli.py` bare import fixed (`from cli import` → `from opendqv.cli import`).
- `docs/observation_mode.md` incorrect SDK import path.
- `docs/quickstart.md` stale download link (v1.0.0 → v2.1.0).
- `CONTRIBUTING.md` stale paths, test counts, missing ruff section.
- Removed stale `e2e_audit_test.yaml` contract (zero references, test fixture).
- Fixed `social_media_age_compliance.yaml` version (draft counter artefact → "1.0").

## [2.1.0] - 2026-04-11 — Namespace Restructure

All code moved under `opendqv/` namespace for proper `pip install opendqv` support.
`opendqv init` CLI command added. `regex` library promoted to hard dependency.

## [2.0.0] - 2026-04-07 — First Beta Release

OpenDQV Core graduates from Alpha to **Beta**. No breaking changes from 1.9.8 —
this release is a status milestone, not an API break. Existing 1.9.x deployments
upgrade in place.

### What Beta means

- **Public API surface is stable.** REST endpoints, contract YAML schema, MCP
  tool names, and Python SDK signatures will not change without a deprecation
  cycle (one minor release of warnings before removal).
- **Security fixes are backported** to the latest 2.x line.
- **Coverage 93%, 3,398 tests** across the engine, importers, SDK, and routes.
- **Hot-path performance verified** on EC2 c6i.large at 482 req/s sustained
  (CRT161 benchmark, hot-path caches landed in 1.9.8).
- **All RT148 critical and high findings closed** (token priv-esc, contract
  state machine, routes.py split, SSRF DNS rebinding, require_role dead code).

### What Beta does NOT mean

- No production SLA. This is still a community OSS project with one maintainer.
- No formal third-party penetration test (disclosed in SECURITY.md).
- The hot-path is the bouncer; surrounding tooling (MCP, federation, importers,
  GraphQL, DuckDB analytics) is supported but earns its stability claims one
  release at a time.

### Changed

- Trove classifier: `Development Status :: 3 - Alpha` → `4 - Beta`
- README badge and positioning copy updated to reflect Beta status
- SECURITY.md and SUPPORT.md updated with Beta support commitments

## [1.9.8] - 2026-04-03

### Performance

- **4× regex throughput improvement** — `_safe_match()` in `core/validator.py` now calls
  `compiled_pattern.match(str_val, timeout=...)` directly on the pre-compiled `regex.Pattern`
  object instead of re-compiling the pattern string on every call. Eliminates redundant
  `regex._compile()` calls on the hot path. Valid-record mean latency: 0.161 ms → 0.040 ms.
  Invalid-record mean latency: 0.234 ms → 0.052 ms. (CRT156/A2/A5)

- **Rule parser compiles with `regex` library** — `core/rule_parser.py` now uses
  `_regex_lib.compile()` when the `regex` library is available, ensuring all
  `Rule.compiled_pattern` fields are `regex.Pattern` objects. Prerequisite for the
  `_safe_match` fix. (CRT156/A5)

### Bug Fixes

- **Latent ReDoS timeout bug** — `except _regex_lib.TimeoutError:` would raise
  `AttributeError` if a regex timeout actually fired, masking the security control.
  Fixed to `except TimeoutError:` (builtin — what `regex.match()` actually raises). (CRT156/A5)

### Reliability

- **Webhook dispatch moved to background tasks** — `api/routes_validation.py` now calls
  `background_tasks.add_task(webhook_manager.notify, ...)` instead of awaiting
  `webhook_manager.notify()` directly. Prevents webhook delivery (5s timeout) from
  blocking the HTTP response on validation failures. Aligns with the documented semantics
  of `notify()` ("Fire-and-forget — never raises"). (CRT156/A5)

- **`list_hooks()` in-memory cache** — `core/webhooks.py` `WebhookManager` now caches the
  webhook list in memory; cache is invalidated on `register()` and `unregister()`.
  Previously every failed validation triggered a synchronous SQLite read. (CRT156/A5)

### Documentation

- **`docs/benchmark_throughput.md`** — expanded platform comparison table with EC2 c5.large
  valid/invalid/mixed breakdown; sizing rule of thumb; key insight on 18% invalid-record
  slowdown; benchmark methodology notes (date, contract, auth mode). (CRT156/A3)

- **README Performance section** — replaced developer-laptop headline with EC2 mixed-workload
  figure (~341 req/s, c5.large, 2 workers) as the production capacity planning baseline.
  Six-platform table. Sizing rule. (CRT156/A4)

---

## [1.9.7] - 2026-04-02

### Quality

- **Coverage: 90.87% → 93.0%** — targeted sprint covering JSON decode exception handlers, auth function edge paths, Spark code generator fallback, batch validation edge cases, and file-based storage paths. Threshold raised from 90% to 93% (`fail_under = 93`).
- **3398 tests** (up from 3314 / +84 tests).

#### New / extended test classes
- `TestQualityAnalyticsInvalidJson` — covers `except (json.JSONDecodeError, TypeError): continue` branches in `rule_heatmap`, `rule_failure_velocity`, and `observation_fields` (lines 109-110, 174-175, 197-198, 368-369).
- `TestQualityStatsFileBased` — covers `conn.close()` in non-memory `get_windowed_totals` finally blocks (lines 235, 251).
- `TestAuthDirectFunctions` — covers open-mode invalid Bearer fallback (lines 170-171), non-Bearer 401 (line 178), and `get_current_role` validator fallback paths (lines 215, 221-222).
- `TestBatchValidationEdgeCases` — covers `compare_to="now"` sentinel, date-parse string fallback, null batch lookup, missing lookup file swallowed, and non-numeric cross_field_range.
- `TestValidatorEdgeCases` — covers checksum NHS/CPF/VIN/LEI edge cases, geospatial lon bounds, age_match edge cases, and unknown rule type path.
- `TestCodeGeneratorEdgeCases` — covers `_js_rule_check` default `age_checked=set()` init (line 212) and Spark `else` todo_note (line 340).
- `TestTokensExtended` — covers `POST /tokens/revoke/{username}` (line 94) and IS_OPEN_MODE role downgrade (line 43).
- `TestTraceLogMissedLines` extensions — rotation with 4+ segments, stat OSError early return, rename OSError logging, unlink OSError swallowed.

---

## [1.9.6] - 2026-04-02

### Quality

- **Coverage: 89.76% → 90.87%** — 3 CRT152 open items resolved. Threshold raised from 89% to 90% (`fail_under = 90`).
- **3314 tests** (up from 3251 / +63 tests).

#### Dead code removed
- `api/routes_contracts.py`: removed unreachable `except UnknownContextError` block in `generate_code_endpoint`. `get_rules_with_context()` never raises this exception — it falls back to base rules for unknown contexts. This was confirmed dead code and has been deleted.

#### New test file
- `tests/test_main.py` (14 tests): lifespan startup and shutdown, heartbeat flush on shutdown, heartbeat flush exception swallowed, `_maker_checker_enforced()` in open/token mode, root endpoint auth_mode field, health endpoint detail mode (HEALTH_DETAIL=true/false).

#### Extended test files
- `tests/test_onboarding.py` (+49 tests): `_read_workbench_lock` dead-pid and exception paths, `_write_workbench_lock` / `_write_api_lock`, `_load_first_lookup_value` (file found, comments filtered, OSError, field-name fallbacks), `_build_valid_from_regex` missing branches (loose phone pattern, postcode/phone/email keyword inference), `build_sample_records` for country/colour/color/_status fields, `build_sample_records_from_rules` for max/min_length/lookup/age_match rules, `_demo_governance` (happy path, 401/403 skip, already-active skip, exception swallowed), `_reload` (success, exception swallowed), `_start_docker` (missing .env.example, FileNotFoundError on Popen), `_list_templates` edge cases (missing dir, excluded template, null YAML, bad YAML), wizard `run()` inside-Docker path, session file write exception swallowed.

#### Per-file gains
| File | Before | After |
|------|--------|-------|
| `core/onboarding.py` | 80.8% | **91.9%** |
| `main.py` | 74.0% | **83.3%** |
| `api/routes_contracts.py` | 72.7% | **83.2%** (dead code removed) |

---

## [1.9.5] - 2026-04-02

### Quality

- **Coverage sprint: 80.4% → 89.8%** — aimed for 100%, landed at 89.8%. Threshold raised from 80% to 89% (`fail_under = 89`).

- **3251 tests** (up from 2933 / +318 tests). New test files and extensions:
  - `tests/test_cli_extended.py` (new, 69 tests): in-process `cmd_*` function calls covering all CLI commands — validate, lint, generate, audit-verify, workflow, token-generate, import-dir
  - `tests/test_explainer.py` (new, 63 tests): all 20+ rule type handlers in `explain_rule()` + `quick_fix()`. `core/explainer.py` → **100%**
  - `tests/test_linter_extended.py` (new → extended, 31 tests): invalid YAML structures, required_if, allowed_values, date_diff, age bounds, non-numeric bound edge cases
  - `tests/test_storage_extended.py` (new, 15 tests): PostgreSQL backend via psycopg2 mocking — `record_version`, `get_as_of`, `get_history`, `diff`. `core/storage.py` → **99.3%**
  - `tests/test_rule_coverage.py` extended (60 new batch tests): DuckDB `validate_batch()` paths for all 17 rule types — min/max/range, not_empty, lengths, date_format, unique (global + group_by), compare (numeric/date/sentinel), required_if, allowed_values, checksum, cross_field_range, field_sum, forbidden_if, conditional_value, date_diff, ratio_check, geospatial_bounds, min_age
  - `tests/test_mcp_server.py` extended: `call_tool` dispatcher for all 9 tools, `_tool_get_quality_metrics`, `_tool_get_quality_trend`, `_tool_get_rule_velocity`, governance tip edge cases
  - `tests/test_trace_log.py` extended: JSON parse error, prev_hash mismatch, HMAC mismatch, no-key-but-HMAC-in-log, pre-HMAC backward compat, rotation with existing segments, write failure
  - `tests/test_federation_api.py` extended: sync-status with unreachable peer, peer divergence detection, SSE stream connected event, 429 connection limit
  - `tests/test_contracts_extended.py` (new, 28 tests): explain_contract auth paths, rule description branches (all rule types), history/timestamp endpoints, diff errors, workflow role errors, rule mutation role errors, schema registry endpoints, generate endpoint
  - `tests/test_worker_heartbeat.py` extended: file-based DB (covers non-shared conn.close() paths), zero-pending flush skip, exception handling

- **`marmot_proxy.py` excluded from coverage** — infrastructure bridge to external Marmot service; not application logic. Removes 97 statements from measurement denominator for more meaningful coverage reporting.

## [1.9.4] - 2026-04-02

### Quality

- **Coverage threshold raised to 80%** — up from 77%. Measured baseline 80.4%. Threshold enforced via `[tool.coverage.report] fail_under = 80`.

- **Coverage improvements** — 101 new tests across 5 new/extended test files:
  - `tests/test_rule_coverage.py` (47 tests): `field_sum`, `forbidden_if`, `conditional_value`, `date_diff`, checksum algorithms (`mod10_gs1`, `iban_mod97`, `isin_mod11`, `isrc_luhn`, `lei_mod97`, `nhs_mod11`, `cpf_mod11`, `vin_mod11`), `compare` edge cases, profiler file upload
  - `tests/test_import_api_save.py` (23 tests): API-level import tests with `save=True` for dbt, soda, csv, CSVW, OTel, NDC, ODCS importers
  - Extended `tests/test_quality_analytics.py`: `rejection-summary`, `rule-velocity`, `stats?window_hours`, `observation/summary/trend/fields` endpoints
  - Extended `tests/test_profiler.py`: profiler API endpoint with `save=True`
  - Extended `tests/test_worker_heartbeat.py`: `flush()` method
  - Extended `tests/test_trace_log.py`: log rotation paths
  - Extended `tests/test_security.py`: `revoke_by_username`, `get_current_role` edge cases

- **README: positioning paragraph added** — defines enforcement telemetry vs. post-landing observability. Replaces imprecise "bouncer at the door, nothing else" with accurate framing that acknowledges the analytics layer.

- **README: API Stability section added** — documents what is stable within v1.x (REST API, YAML contract format, SDK public methods, MCP tools). Sets expectations for Beta transition.

- **README: Alpha notice updated** — version pinning recommendation added. External user condition resolved: Alpha's purpose was to prove OpenDQV is useful to its maintainer. That is done. The remaining Beta condition is the backwards compatibility commitment, now documented.

## [1.9.3] - 2026-03-31

### Quality

- **CRT150: `py.typed` markers added (PEP 561)** — `sdk/`, `core/`, `api/`, `security/` now
  ship `py.typed` files, enabling proper IDE autocomplete and type checking for downstream users.
  (`pyproject.toml` updated to include markers in package distributions.)

- **CRT150: Coverage threshold enforced (77%)** — `[tool.coverage.report] fail_under = 77`
  added to `pyproject.toml`. Measured baseline is 77.5%; threshold prevents silent regression.

- **CRT150: SDK unit tests added (`tests/test_sdk.py`)** — 70 new tests covering
  `OpenDQVClient`, `AsyncOpenDQVClient`, `LocalValidator`, `@guard()` decorator, contract
  caching, and `_extract_record`. SDK line coverage: 95.3%. (`tests/test_sdk.py`)

- **CRT150: `validate_config()` added to `config.py`** — validates all environment variables
  at startup: `AUTH_MODE`, `DB_BACKEND`, `DB_URL` (when postgres), integer bounds
  (`TOKEN_EXPIRY_DAYS`, `MAX_BATCH_ROWS`, `MAX_SSE_CONNECTIONS`, `MAX_ISOLATION_HOURS`), and
  rate-limit format strings. Raises `ValueError` with a clear message at startup instead of
  crashing mid-request. Called from `main.py` lifespan. (`config.py`, `main.py`)

- **CRT150: Config validation tests added (`tests/test_config_validation.py`)** — tests each
  bad env var value produces a clear `ValueError`, and all valid values produce no error.

- **CRT150: SDK README added (`sdk/README.md`)** — covers sync client, async client,
  `LocalValidator`, `@guard()`, auth, observation-only mode, and contract caching with
  copy-paste examples.

## [1.9.2] - 2026-03-31

### Security

- **N3 (RT149): `GET /tokens` restricted to `admin` role** — token metadata (usernames, expiry,
  roles) was visible to any authenticated user. Now requires `admin` role in `AUTH_MODE=token`.
  (`api/routes_tokens.py`)

- **N1 (RT149): SECURITY.md updated to reflect M1 and L2 fixes** — DNS rebinding section updated
  to document dispatch-time re-resolution; token revocation section updated from "no ownership
  check" to reflect admin-only requirement. (`SECURITY.md`)

### Bug Fixes

- **N4 (RT149): `encoding="utf-8"` added to 12 `open()` calls in refactored router files** —
  H1 refactor introduced `open()` calls without explicit encoding in `routes_imports.py` (8),
  `routes_profiler.py` (2), and `routes_contracts.py` (1). Windows cp1252 default could fail
  on non-ASCII content (CLAUDE.md convention). (`api/routes_imports.py`, `api/routes_profiler.py`,
  `api/routes_contracts.py`)

- **N8 (RT149): Webhook DNS re-resolution moved to thread pool** — `socket.getaddrinfo()` in
  `_send()` is a blocking syscall; wrapped in `asyncio.to_thread()` so the event loop is not
  stalled under high webhook volume. (`core/webhooks.py`)

- **N5 (RT149): `revoke_system_tokens` open-mode guard harmonised** — endpoint previously checked
  role unconditionally; now uses the same `if not config.IS_OPEN_MODE and role != "admin"` pattern
  as sibling token endpoints. (`api/routes_tokens.py`)

### Code Quality

- **N6 (RT149): `_ensure_db()` thread-safety documented** — added comment explaining why the
  benign race on `_db_initialized` is safe (SQLite serialises DDL; `CREATE TABLE IF NOT EXISTS`
  is idempotent). (`security/auth.py`)

- **N7 (RT149): `__all__` added to `api/routes.py` shim** — enumerates intentionally re-exported
  names, making the delegation boundary explicit. (`api/routes.py`)

- **N9 (RT149): Misleading test docstring corrected** — `TestSubmitReviewRoles` now correctly
  states "editor, admin only" to match the maker-checker separation. (`tests/test_rbac.py`)

## [1.9.1] - 2026-03-31

### Refactoring

- **H1 (RT148): `api/routes.py` split into 8 domain modules** — 2,764-line monolith replaced with
  `api/deps.py` (shared state/helpers) + 8 domain sub-routers. No URL paths or API behaviour
  changed. All 2790 tests pass. Contributor onboarding significantly improved.

### Security

- **M1 (RT148): Webhook SSRF — IP re-validated at send time** — `_check_resolved_ips()` now
  called in `_send()` before dispatch, mitigating DNS rebinding attacks where a hostname
  resolves to a public IP at registration but is changed to an internal IP before dispatch.
  (`core/webhooks.py`)

- **H2 (RT148): `require_role()` dead code removed** — unused dependency factory in
  `security/auth.py` deleted. All 20+ routes already use inline role checks; the factory
  created a false sense of centralised enforcement. (`security/auth.py`)

- **L1 (RT148): `auth.py` — `init_db()` no longer fires at module import** — replaced with lazy
  `_ensure_db()` guard called by each DB-touching function. Side-effect-free import; DB
  initialised on first use or application lifespan startup. (`security/auth.py`, `main.py`)

- **L2 (RT148): Token revocation restricted to `admin` role** — `POST /tokens/revoke` previously
  allowed any authenticated user to revoke any token, enabling DoS against integrations.
  Now requires `admin` role in `AUTH_MODE=token`. (`api/routes_tokens.py`)

### Tests

- `tests/test_rbac.py` — new `TestTokenRevokeRoles`: admin allowed, all 5 non-admin roles
  forbidden for `POST /tokens/revoke`.
- **2790 tests passing, 21 skipped** (+6 from v1.9.0)

## [1.9.0] - 2026-03-30

### Security

- **C2 fix (RT148): Contract state machine now enforces valid transitions** — `set_status()`
  previously accepted any transition including `archived → active`, allowing an approver to
  bypass the maker-checker review workflow entirely. A transition map is now enforced:
  archived contracts must re-enter via `draft`; `archived → active` returns HTTP 409.
  (`core/contracts.py`)

  Valid transitions:
  - `draft → active | archived`
  - `review → active | draft | archived`
  - `active → archived | draft`
  - `archived → draft` only (must re-enter lifecycle; cannot jump to active or review)

### Tests

- `tests/test_lifecycle.py` — new `TestStatusTransitionValidation` class: 5 tests covering
  `archived → active` blocked (API + registry), `active → archived` allowed, `active → draft`
  allowed, `archived → draft` allowed. Cleanup of `TestArchivedFilter` fixed to use
  valid `archived → draft → active` restore path.
- **2784 tests passing, 21 skipped** (+5 from v1.8.9)

## [1.8.9] - 2026-03-29

### Security

- **C1 fix (RT148): Token generation now requires `admin` role** — `POST /tokens/generate`
  previously had no role guard in `AUTH_MODE=token`, allowing any authenticated user to mint
  tokens for any role including `admin`. Now restricted to `admin` callers only. Open mode
  behaviour unchanged (elevated roles continue to be capped to `validator`).
  (`api/routes.py`, `security/auth.py`)

- **M2 fix (RT148):** `config.py` — `read_text(encoding="utf-8")` on `pyproject.toml` read.
  Was missing `encoding=` in violation of CLAUDE.md Windows portability rule. (`config.py:17`)

### Tests

- `tests/test_rbac.py` — new `TestTokenGenerateRoles` class: 1 admin-allowed test + 5 parametrised
  forbidden-for-non-admin tests. `test_rbac.py` now covers all role-gated endpoints including
  token generation.
- `tests/test_api.py` — `TestTokens` and `TestTokenRoles` updated to use `admin_headers` for
  token generation calls (required by C1 fix).
- **2779 tests passing, 21 skipped** (+6 from v1.8.8)

## [1.8.8] - 2026-03-28

### Features

- **Observation mode analytics** — three new API endpoints to analyse observation-only runs
  separately from enforcement runs:
  - `GET /api/v1/observation/summary?days=7&contract=X` — total observation records,
    would_have_failed_count, would_have_passed_count, enforcement_readiness_pct, by_contract breakdown
  - `GET /api/v1/observation/trend?contract=X&days=7` — daily time-series of observation
    violations (same shape as `/quality/trend`, mode-filtered)
  - `GET /api/v1/observation/fields?contract=X&days=7` — top failing rules/fields under
    observation mode, sorted by frequency
  - DuckDB-backed via three new `QualityAnalytics` methods: `observation_summary()`,
    `observation_trend()`, `observation_fields()`

- **Observation mode persistence** — `quality_stats` SQLite table now stores a `mode` column
  (`'enforcement'` or `'observation_only'`). Idempotent schema migration runs on startup
  (existing deployments upgrade automatically). Observation runs no longer pollute enforcement
  analytics.

- **Workbench Observation dashboard** — new "Observation" section in the Streamlit governance
  workbench. Two panels:
  - Real-time: KPI metrics (Observation Records, Would Fail, Would Pass, Enforcement Readiness %),
    filtered event table from in-memory stats
  - Historical: contract + day selector, daily trend line chart, top failing fields table,
    enforcement readiness score — all backed by the new DuckDB analytics endpoints

- **Observation mode documentation** — `docs/observation_mode.md` (new): practical guide
  covering the prospect workflow (observe → analyse → enforce), API/CLI/SDK usage examples,
  workbench dashboard interpretation, and `--output-failures` export.

### Tests

- 2773 passed, 21 skipped (was 2745 in v1.8.7; +28 new tests):
  - `TestObserveOnlyPersistence` (3 tests) — verify `mode` column written correctly to SQLite
    for both observation and enforcement calls
  - `TestObservationAnalyticsEndpoints` (6 tests) — all three new endpoints: shape, auth boundary,
    required params
  - `TestObservationModeSmoke` (3 tests) — 16th smoke coverage area; happy path + endpoint
    reachability

## [1.8.7] - 2026-03-27

### Features

- **Contract linter** (`opendqv lint <contract>` + `GET /api/v1/contracts/{name}/lint`) — static
  analysis of contract YAML before deployment. Works at raw-dict level (pre-Pydantic) to catch
  logical errors silently swallowed at runtime. 20+ check codes including `DUPLICATE_RULE_NAME`,
  `RANGE_MIN_GT_MAX`, `REGEX_INVALID_PATTERN`, `COMPARE_INVALID_OP`, `CHECKSUM_UNKNOWN_ALGORITHM`,
  `ALLOWED_VALUES_EMPTY`, and full coverage for cross_field_range, field_sum, geospatial_bounds,
  ratio_check, required_if, forbidden_if, conditional_value. HTTP 422 on errors (CI-gatable on
  status code). JSON output mode for pipeline integration. SDK `lint()` on both sync and async
  clients.

- **Spark SQL code generator** (`target="spark"`) — generates `WITH _dqv_checks AS (...)` CTE
  pattern with `FILTER()` + `SIZE()` for `_dqv_errors`/`_dqv_valid` output columns. Supports
  `not_empty`, `regex`, `min`, `max`, `range`, `min_length`, `max_length`, `date_format`,
  `allowed_values`, `unique`. Python strftime → Spark date format conversion built-in.
  SQL single-quote escaping on all error messages.

- **BigQuery JS UDF code generator** (`target="bigquery"`) — generates
  `CREATE OR REPLACE FUNCTION ... RETURNS STRUCT<valid BOOL, errors ARRAY<STRING>> LANGUAGE js`
  UDF. Accepts `row_json STRING` via `TO_JSON_STRING(t)`. Reuses `_js_rule_check()` from
  Snowflake/JS generators — no logic duplication. Supported targets now: `snowflake`, `salesforce`,
  `js`, `spark`, `bigquery`.

- **Async Python SDK parity** — `AsyncOpenDQVClient` was missing `contracts()` (gap vs sync
  client). Both clients now have `lint()`. 13 new async tests covering validate, validate_batch,
  contracts, contract detail, lint, context manager, and guard decorator.

### Performance

- **Async fire-and-forget storage on validation hot path** — SQLite writes (`quality_stats`,
  `heartbeat`) are now decoupled from the HTTP response on `/validate` and `/validate/batch`.
  `asyncio.to_thread()` wraps sync writes; `asyncio.create_task()` schedules them as background
  tasks. Response returns before disk write completes. Measured improvement: 208 req/s → 237 req/s
  sustained (+14%), p99 205ms → 163ms (−20%) on Dell XPS 13, 4 workers, zero errors across
  222,529 requests (1+5+10 minute runs, 2026-03-27).

  MacBook reference (updated macOS + Docker Desktop, 4 workers, 2026-03-27):

  | Run    | Total reqs | Throughput  | p95     | p99     | Errors |
  |--------|------------|-------------|---------|---------|--------|
  | 1-min  | 13,506     | 224.9 req/s | 127.1ms | 174.8ms | 0      |
  | 5-min  | 67,468     | 224.8 req/s | 123.7ms | 171.2ms | 0      |
  | 10-min | 133,926    | 223.2 req/s | 124.8ms | 174.0ms | 0      |

  Throughput ~5.5% lower than XPS 13/Ubuntu baseline (Docker-on-Mac virtualisation overhead).
  Zero errors, no degradation under sustained load.

### Tests

- **Smoke test suite** (`tests/test_smoke.py`, 39 tests) — wide-coverage, shallow-depth tests
  serving as both a first-gate CI check and living documentation of the API contract. Covers
  health, contracts, single validation, error codes, batch, contract linter, code generation
  (all 5 targets), quality trend, explain, stats, auth boundary, validate-file CLI, lint CLI,
  and LocalValidator SDK. Runs in ~8 seconds.

- **Test suite total:** 2745 passed, 6 skipped, 0 failed (77 tests added this sprint).

### Security

- **`cryptography` bumped to `>=46.0.6`** — fixes GHSA-m959-cc7f-wv43 (incomplete DNS name
  constraint enforcement on peer names; low severity).
- **`requests` bumped to `>=2.33.0`** — fixes GHSA-gc5v-m9x4-r6x2 (medium severity).
  `pyproject.toml` updated to `^2.33` accordingly.
- **`starlette` bumped to `>=1.0.0`** — covers GHSA-2c2j-9gv5-cj73 (fix: 0.47.2) and
  GHSA-7f5h-v6xp-fcq8 (fix: 0.49.1); also tracks new stable release.
- **Dockerfile: `pip>=26.0` added to pre-install step** — fixes CVE-2026-1703 in pip itself
  before requirements are installed.
- **`pygments` (transitive via `rich`)** — CVE-2026-4539 (GHSA-5239-wwwm-4pmq); no upstream
  fix available as of 2026-03-27. Acknowledged; will resolve when pygments ships a patch.

---

### Observation-Only Mode

- **`--observe-only` flag on `validate-file` CLI** — run full validation without blocking. Output labelled `OBSERVATION RUN`, exits 0 regardless of violations. `--output-failures` still works to export what would have been rejected.
- **`observe_only: bool` on POST /validate and POST /validate-batch** — when `true`, returns HTTP 200 with `"mode": "observation_only"` and `"would_have_failed": true/false`. Errors and warnings are still fully populated.
- **SDK: `observe_only=True`** on both `OpenDQVClient.validate()` / `validate_batch()` and `AsyncOpenDQVClient` equivalents.
- **Audit trail `mode` field** — `write_trace_entry()` accepts `mode` parameter. Observation-only runs are recorded with `mode=observation_only`; all existing enforcement runs default to `mode=enforcement`.
- **Streamlit workbench** — observation-only checkbox in validation workbench. Results display `OBSERVATION RUN` banner with "would have failed/passed" language.
- **13 new tests** (`tests/test_observe_only.py`) covering CLI exit code, output labelling, API response shape, batch mode, trace log mode field, and regression for enforcement mode.

---

## [1.8.6] - 2026-03-27

### Features

- **Typed error codes** — every validation failure now carries a stable `error_code` field
  (`OPENDQV_{RULE_TYPE}_001`, e.g. `OPENDQV_REGEX_001`). Derived deterministically from rule
  type. Present in single-record, batch, and GraphQL responses. Safe to use as a routing key
  in Kafka DLQs, PagerDuty rules, and ServiceNow auto-tickets. Full catalogue: `docs/error_codes.md`.

- **`opendqv validate-file` CLI** — validate a CSV, TSV, or Parquet file against a contract
  without starting the API server. `opendqv validate-file <contract> <path>`. Outputs pass/fail
  summary, failed-record count, per-rule failure breakdown. Optional `--output-failures <file>`
  flag writes failed records to CSV. Exits 1 on failures, 0 on clean data.

- **Benchmark suite — five standard workloads** — `tests/test_benchmark.py` extended with
  W1 (single-record, 1K sequential), W2 (batch 1K mixed), W3 (batch 10K mixed),
  W4 (batch 1K regex-heavy), W5 (batch 1K numeric-range). Workloads W2–W5 use the DuckDB
  batch path with inline Rule objects — no file I/O, reproducible in CI.
  `docs/benchmark_throughput.md` updated with five-workload table and comparative methodology
  for community-contributed tool comparisons.

### Changes

- **`CONTRIBUTING.md`** — added "Adding a New Importer" section with step-by-step pattern
  (reference: `core/importers/csv_rules.py`); CHANGELOG entry added to PR checklist;
  good-first-issue qualification criteria; Code of Conduct pointer.

- **`opendqv --version`** — was hardcoded `1.0.0`; now reads from `importlib.metadata`
  (matches `pyproject.toml` version).

- **pre-commit lint gate** — `.pre-commit-config.yaml` added. Mirrors CI ruff check exactly:
  `--select E,W,F --ignore E501,E402,E701 --fix`. Auto-fixes safe issues (unused imports)
  before commit.

### Bug Fixes

- **`ENGINE_VERSION` mismatch** (v1.8.5) — was hardcoded `"1.0.0"` since initial release.
  Every audit trail entry since v1.1.0 was stamped with the wrong version. Now derived from
  `pyproject.toml` at source installs and `importlib.metadata` at pip installs. CI assertion
  added. `tests/test_p1_features.py` updated to validate against `pyproject.toml`.

## [1.8.2] - 2026-03-25

### Features

- **Top-10 customer demo scripts** — nine new `scripts/customer_<contract>_demo.py` scripts
  covering the most commercially valuable contracts: `hr_employee`, `gdpr_dsar_request`,
  `healthcare_patient`, `mifid_transaction_report`, `dora_ict_incident`, `sox_control_test`,
  `companies_house_filing`, `martyns_law_venue`, `building_safety_golden_thread`.
  Each script ships a generic default menu (no trademarks or prospect names) with two passing
  records and four instructive failure modes. Customer-specific menus load from gitignored
  `scripts/<contract>_demo_customers.local.json` files.

- **Demo context persistence** — demo scripts use `context="demo"` (not `dry_run: true`) so
  records land in `quality_stats` during the demo. The analytics dashboard updates in real time
  as the prospect watches each record validate.

- **`scripts/_demo_utils.py`** — shared utilities extracted from `customer_ppds_demo.py`:
  `_validate`, `_first_error`, `_load_menu`, `run_demo`. All demo scripts import from here.

- **`scripts/teardown_demo.py`** — post-demo cleanup: deletes all `context='demo'`
  quality_stats rows via the new admin endpoint, then re-runs `push_quality_lineage.py` to
  sync Marmot back to the clean state. Run at home after returning from a customer visit.

- **`DELETE /api/v1/quality/stats?context=`** — new admin endpoint. Deletes all quality_stats
  rows with the given context tag. Returns `{"deleted": N, "context": "..."}`.

- **`quality_stats.delete_by_context(context)`** — new method on `QualityStats` backing the
  above endpoint.

### Changes

- **`.gitignore`** — single `scripts/ppds_demo_customers.local.json` entry replaced with
  glob `scripts/*_demo_customers.local.json` to cover all 10 demo scripts.

- **`scripts/customer_ppds_demo.py`** — refactored to import from `_demo_utils`; duplicate
  utility code removed; switched from `dry_run: true` to `context="demo"`.

## [1.8.1] - 2026-03-25

### Features

- **Customer PPDS demo script** (`scripts/customer_ppds_demo.py`) — parameterised by
  `--customer` (or `OPENDQV_CUSTOMER` env var). Seeds branded menu items through the
  `ppds_menu_item` contract with a deliberate mix of passes and four instructive failure
  modes: missing reviewer, sulphites without ppm, blank allergen field, gluten without
  cereal type. Customer menus loaded from `scripts/ppds_demo_customers.local.json`
  (gitignored); generic `_default` fallback ships in the repo.
  Prints a narration-ready summary for prospect demos.

### Changes

- **`allereasy_dish` hidden from Marmot catalog** — `catalog_visible: false` added to
  `contracts/allereasy_dish.yaml`. Contract remains active and functional; removed from
  `discover_data` MCP tool and catalog endpoint to avoid surfacing a placeholder
  integration during customer demos. Reversible by removing the flag.

## [1.8.0] - 2026-03-25

### Features

- **DuckDB OLAP analytics layer** — new `core/quality_analytics.py` completes the
  OLTP/OLAP split introduced in v1.7.1. DuckDB attaches the SQLite `quality_stats`
  table directly via its SQLite extension — zero data duplication from the OLTP write
  path. Two new REST endpoints:
  - `GET /api/v1/analytics/summary?days=N` — cross-contract pass rates sorted
    worst-first, backed by a DuckDB aggregation query over SQLite.
  - `GET /api/v1/analytics/rule-heatmap?days=N` — top-50 failing rules across all
    contracts ranked by failure count, for systemic data quality diagnosis.
- **Schema-driven demo seeder** (`scripts/seed_broad_demo.py` rewrite) — all 32
  contract generators replaced with a contract-aware engine that reads YAML rules
  directly. Generates valid records by priority: `allowed_values`/`lookup` → `regex`/
  `date_format` → numeric `min`/`max`/`range` → `not_empty` fallback. Handles `compare`,
  `required_if`, and `date_diff` rules. Previously produced ~100% failure rates due to
  field name and allowed_values mismatches; now generates realistic 80–88% pass rates.

### Tests

- 34 new tests in `tests/test_quality_analytics.py`: DuckDB OLAP unit tests (window
  filtering, pass-rate ranking, rule heatmap aggregation, 50-entry cap), API endpoint
  shape and auth tests, seeder helper unit tests (make_valid_record, make_invalid_record).
- **Total: 2,505 passing, 21 skipped.**

## [1.7.1] - 2026-03-25

### Bug fixes

- **Single-record validations now persist to SQLite** — `/validate` (single-record) previously
  wrote only to in-memory `ValidationStats`, so all per-contract pass rates were lost on API
  restart. Now also calls `_quality_stats.record_batch(total=1, ...)` into the `quality_stats`
  SQLite table — same path batch validation already used.
- **`push_quality_lineage.py` reads from SQLite, not in-memory stats** — replaced the call to
  `GET /api/v1/stats` (in-memory, resets on restart) with per-contract calls to
  `GET /api/v1/contracts/{name}/quality-trend?days=30` (SQLite-backed). Pass rates pushed to
  Marmot are now restart-safe.

## [1.7.0] - 2026-03-25

### Features

- **`get_contract` exposes constraint fields** — `allowed_values`, `pattern`, `min_value`,
  `max_value`, `min_length`, `max_length` now included in every rule dict returned by the
  `get_contract` MCP tool. Previously these were all omitted, forcing agents to trigger
  validation failures just to discover valid values.
- **`window_hours` is now a real filter in `get_quality_metrics`** — pass `window_hours=1`
  to receive stats computed only from validations in the last hour. Previously the parameter
  was echoed but ignored; all-time totals were always returned. Uses a new timestamped
  `_events` deque (`maxlen=10,000`) in `ValidationStats`. The REST `GET /api/v1/stats`
  endpoint now also accepts an optional `window_hours` query parameter for the same effect.
- **Sample size confidence indicator** — `data_confidence` (`no_data` / `low` / `medium` /
  `high`) and `confidence_note` (plain-English caution when n < 10) added to every entry in
  `get_quality_metrics` output. Prevents agents from treating 1-record pass rates as signal.

### Bug fixes / investigations

- **`window_hours` label-only (Issue 2)** — confirmed as a real gap; implemented above.
- **`dry_run` latency claim (Issue 4)** — verified NOT a bug via live test. The guard in
  `api/routes.py` (`if not body.dry_run: stats.record(...)`) is working correctly. Regression
  test added to confirm the guard remains in place.

## [1.6.0] - 2026-03-25

### Features

- **`downstream_consumers` on contracts** — optional list of Marmot MRNs for downstream
  consumers of a validated asset (e.g. Tableau dashboards, dbt models). When present,
  `push_quality_lineage.py` stitches direct lineage edges from the validated asset to each
  consumer, completing the full lineage graph: source → OpenDQV job → validated asset →
  downstream consumers.
- **`catalog_visible` on contracts** — boolean flag (default `true`). Set to `false` to
  exclude a contract from Marmot catalog discovery and `push_quality_lineage.py` pushes.
  The Marmot proxy also filters these from `discover_data` responses at runtime.
- **`owner_team` synced to Marmot** — `contractOwnerTeam` now included in the
  `opendqvQuality` OpenLineage facet pushed via `push_quality_lineage.py`.
- **Visual diff UI in Audit Trail workbench** — "Diff Versions" section upgraded from
  free-text inputs to selectbox dropdowns populated from loaded history. Diffs render
  colour-coded: added rules in green, removed rules in red, changed rules with per-field
  before/after values. Diff state persists across Streamlit rerenders; clears on contract
  switch.

## [1.5.5] - 2026-03-24

### Features

- **`latency_ms` on validate responses** — server-side validation latency in milliseconds
  on every `/validate` and `/validate/batch` response. Enables latency monitoring and SLA tracking.
- **`suggested_fix` on validation errors** — each `FieldErrorResponse` now includes a concise
  one-liner fix hint. Allows AI agents and downstream consumers to self-correct without a
  separate `/explain_error` call.
- **`dry_run` flag on `/validate` and `/validate/batch`** — pass `dry_run: true` to validate
  without recording results in quality metrics, stats, or triggering webhooks. Use for testing
  and demo calls.
- **Latency histogram in `/stats`** — `latency` field with `avg_ms`, `p50_ms`, `p95_ms`,
  `p99_ms`, and `sample_size` computed from the last 1,000 validations.

Remaining items from Mac Claude's feature wishlist after live MCP demo. All four items
identified during real integration use.

## [1.5.4] - 2026-03-24

### Features

- **`validated_at` on validate responses** — ISO 8601 UTC timestamp on every
  `/validate` and `/validate/batch` response. Enables time-series correlation
  with quality metrics windows.
- **`agent_id` on validate requests/responses** — optional caller identity field
  on `/validate` and `/validate/batch`. Pass your agent name, service name, or
  team; it echoes back in the response for session and caller attribution.
- **`failure_rate_pct` in `/rejection-summary`** — each rule in `top_failing_rules`
  now includes the percentage of total records failing that rule, not just raw count.
  Gives meaningful signal when batch sizes vary.

Feature requests from Mac Claude after live MCP demo session. All three items
identified during real integration use — not hypothetical.

## [1.5.3] - 2026-03-24

### Fixed

- **Batch validator `all_of` array handling** — lookup rules with `all_of: true` now
  correctly validate list values in batch mode. Previously `str(["wheat"])` became
  `"['wheat']"` which never matched the lookup set, causing a 97% failure rate on
  `ppds_menu_item` batches. Single-record validator was unaffected. Fix mirrors the
  existing `all_of` list iteration from the single-record path to the batch path.
  Defect found by Mac Claude during live MCP demo session; confirmed by Grok.
- **Marmot `discover_data` pagination** — `marmot_proxy.py` now injects `limit=100`
  alongside `providers=["opendqv"]`, preventing Marmot from returning a summary
  breakdown instead of the full asset list when >20 results match.
- **MCP server name** — `Server("opendqv")` corrected to `Server("OpenDQV")`.

## [1.5.2] - 2026-03-24

### Features

- **Marmot lineage diagrams** — `scripts/push_quality_lineage.py` pushes OpenLineage
  COMPLETE RunEvents to Marmot for all active contracts, populating interactive lineage
  diagrams showing `[source asset] → [validate:<contract>] → [Marmot asset]`. Includes
  pass_rate, fail_count, and top failing rules per contract in the run facets. Direct
  lineage stitching via `POST /api/v1/lineage/direct` bridges OpenLineage MRNs to
  existing OpenDQV Marmot assets.
- **`asset_id` on all 44 contracts** — every active contract now carries
  `asset_id: urn:opendqv:<name>` for upstream lineage anchoring. Previously only 3
  contracts had this field.
- **`marmot_proxy.py`** — stdio-to-HTTP bridge enabling Claude Desktop (Mac) to connect
  to Marmot's MCP server. Claude Desktop only supports stdio MCP configs; the proxy
  bridges to Marmot's HTTP endpoint. API key and URL configurable via env vars.

## [1.5.1] - 2026-03-24

### Maintenance

- **DRY refactoring** — 18 copy-paste violations eliminated across `api/routes.py`,
  `config.py`, `security/auth.py`, `main.py`, and `cli.py`: 5 route helper functions
  (`_get_contract_or_404`, `_get_contract_versioned_or_404`, `_get_contract_hash`,
  `_check_validate_in_states`, `_assert_contract_mutable`), `VALID_ROLES` centralised
  in `auth.py`, `_ensure_utc()` helper, `IS_OPEN_MODE` and `_RATE_LIMIT_OFF_VALUES`
  constants in `config.py`
- **Version single source of truth** — `pyproject.toml` is the only place to set the
  version; `main.py` reads it via `importlib.metadata` at startup
- **`X-Auth-Mode` header** — moved from 4 individual write endpoints to an ASGI
  middleware so every response carries it (better for monitoring systems)
- **Dependency bumps** (Dependabot) — pytest-playwright 0.4.4→0.7.2,
  pytest-cov 4.1.0→7.1.0, ruff 0.4.10→0.15.7, duckdb 1.5.0→1.5.1,
  strawberry-graphql 0.311.1→0.312.0, github/codeql-action 3.34.0→4.34.1,
  peter-evans/create-issue-from-file 5→6
- **Bug fix** — `NameError` in `get_quality_trend` after route helper refactor; lint
  fixes (F541 f-strings, E402 local import in `cli.py`)

## [1.5.0] - 2026-03-24

### Workbench UX Overhaul

- **Grouped sidebar navigation** — replaced flat radio with sectioned button nav:
  CORE (Contracts, Validate, Monitoring, Audit Trail), INTEGRATIONS (Catalogs & AI,
  Integration Guide, Code Export, Webhooks, Federation), CONTRACT TOOLS (Import Rules,
  Profiler, CLI Guide)
- **Validate** — "Validate Record" and "Validate Batch" merged into a single section
  with a mode toggle; sample JSON generation is now explicit opt-in (button), not
  auto-reset on contract change
- **Audit Trail** — "Version History" renamed to "Audit Trail"
- **Catalogs & AI** — "Catalog & Agents" renamed; Marmot onboarding message rewritten
  with context (what Marmot is, what you gain, concrete next step); `urn:opendqv:*`
  asset IDs show "OpenDQV Internal ID" instead of "Catalog: Custom"; asset_id
  optionality explained in caption
- **Profiler** — "Rule Profiler" renamed to "Profiler" (sidebar) / "Data Profiler" (header)
- **Monitoring** — bar chart fixed (red Fail / blue Pass, wide-format DataFrame);
  Refresh button moved to bottom of section; charts rendered before tables
- **Acronym display** — `_display_name()` helper with `_ACRONYMS` dict corrects
  `.title()` mangling: Qsr→QSR, Gdpr→GDPR, Fmcg→FMCG, Hipaa→HIPAA, Dora→DORA,
  Mifid→MiFID, Sox→SOX, Eu→EU, and more
- **Domain labels** — `_contract_domain()` now applies `_ACRONYMS`; new entries:
  `martyns→"Martyn's Law"`, `allereasy→"AllerEasy"`, `ppds→"Natasha's Law / PPDS"`

### Contract Rename — qsr_menu_item → ppds_menu_item

- **`ppds_menu_item`** — contract renamed from `qsr_menu_item`. PPDS (Pre-Packed for
  Direct Sale) is the correct legal scope: Natasha's Law applies to any food business
  making food on the same premises it is sold — not only QSRs. Cafés, bakeries, delis,
  school canteens, and hospital food services all fall in scope. Zero breaking change
  (no external users at time of rename)
- Contract description updated to reflect full PPDS scope beyond QSR
- `contracts/ppds_menu_item.yaml`, `examples/ppds/ppds_menu_item.yaml`,
  `core/onboarding.py`, `README.md`, `docs/integrations/natasha-law-compliance.md`,
  `docs/integrations/allereasy.md` all updated; `examples/qsr/` folder renamed to
  `examples/ppds/`

### Demo Data

- **`scripts/seed_demo_data.py`** — fixed three bugs causing 0% validation pass rate:
  `score` field used range 300–850 (contract enforces 0–100); `loyalty_tier` included
  "platinum" (not in `ref/loyalty_tiers.txt`); `sf_contact` records missing `Birthdate`
  (a severity:error rule). Seeded data now produces a realistic pass/fail split

### Tests

- **`tests/test_e2e.py`** — Playwright navigation updated for new sidebar button UI:
  `_navigate_to_version_history` now clicks `button[Audit Trail]`; heading assertion
  updated to "Contract Audit Trail"

---

## [1.4.0] - 2026-03-23

### Martyn's Law — Pretix event ticketing integration

- **`pretix_event` contract** — 26-rule Martyn's Law compliance contract for [Pretix](https://pretix.eu) (open-source AGPL v3 event ticketing platform). Enforces expected attendance (min: 200), duty tier declaration (standard/enhanced), evacuation/invacuation/lockdown procedures, pre-event staff briefing, enhanced-duty fields (Senior Responsible Person, SIA notification reference, Terrorism Protection Plan), and a compliance audit trail — all at the point of write via a Django `pre_save` signal and OpenDQV's `LocalValidator` SDK
- **`docs/integrations/pretix.md`** — full integration guide: the structural gap (Pretix has no capacity field or emergency procedure model), 14 new nullable fields, `pre_save` signal implementation, zero breaking changes, opt-in via `ENABLE_OPENDQV_VALIDATION=true`
- **`docs/integrations/martyns-law-compliance.md`** — OSS project integrations table added; Pretix cross-reference
- **`examples/pretix/`** — starter contract + valid standard event, valid enhanced event, invalid missing procedures samples

---

## [1.3.3] - 2026-03-23

### Natasha's Law — ppds_menu_item contract fixes

Two compliance gaps in the `ppds_menu_item` contract (Natasha's Law / PPDS enforcement) closed:

- **`sulphites_ppm` now required when sulphites declared** — added `required_if: {field: contains_sulphites, value: "true"}` rule. Previously, if `contains_sulphites = "true"` but `sulphites_ppm` was absent, the `min: 10` threshold check silently never fired — a record could pass validation with sulphites declared but no concentration recorded
- **`ppds_review_date` now enforces ISO 8601 format** — added `format: "%Y-%m-%d"` to the `date_format` rule. Previously any parseable date (including `"03/21/2026"`) was accepted; FSA audit requirements demand unambiguous ISO 8601 dates
- Contract version bumped: `1.0` → `1.1`

---

## [1.3.2] - 2026-03-22

### Windows Compatibility (Python 3.13.12, verified on real hardware)

- **Windows test runner** — `scripts/windows_test.bat`: 3-run benchmark, pre-flight disk space + Python 3.11+ checks, UTF-8 mode, summary block with per-run timing, full cleanup. Verified: 2387 passed, 6 skipped, ~4:48 per run on Python 3.13.12
- **UTF-8 encoding** — explicit `encoding="utf-8"` on all `read_text()` / `write_text()` calls touching YAML files across `core/contracts.py`, `core/onboarding.py`, `cli.py`, and test files. Windows defaults to cp1252 which cannot decode bytes outside ASCII range
- **PID liveness check** — replaced `os.kill(pid, 0)` with `_pid_alive()` helper in `core/onboarding.py` and `_pid_exists()` in `core/worker_heartbeat.py`. On Windows, signal 0 is `CTRL_C_EVENT` — calling `os.kill(os.getpid(), 0)` in tests sent Ctrl+C to the pytest process, causing consistent `KeyboardInterrupt` at test ~1902
- **Session file path** — replaced hardcoded `/tmp/.opendqv_session` with `tempfile.gettempdir()` in `core/onboarding.py`, `ui/app.py`, and test. `/tmp/` does not exist on Windows
- **Null byte path check** — `_check_lookup_path_safe()` now explicitly rejects null bytes. Linux pathlib raises `ValueError` automatically; Windows Python 3.13 does not
- **Windows event loop** — `tests/conftest.py` sets `WindowsSelectorEventLoopPolicy` on Windows. `ProactorEventLoop` (default on Windows 3.8+) triggers spurious `KeyboardInterrupt` through pytest internals
- **`asyncio_mode = "auto"`** — added to `pyproject.toml` pytest config for pytest-asyncio 0.23+ compatibility
- **CLAUDE.md** — Windows portability rules section added for AI teammates

### Documentation & Repository

- **README roadmap** — removed "REST-based lookup rules" from future work (fully implemented since v1.x with `cache_ttl`, thread-safe HTTP cache, auth header support)
- **README Quick Start** — replaced `https://api.yourcompany.com/` placeholder URLs with working local `ref/order_statuses.txt` and `ref/carriers.txt` lookups; added note that HTTP endpoints are also supported
- **README Project Structure** — updated to reflect actual layout: 42 contracts, 2387+ tests, `postman/`, all core modules, demo compose
- **`contracts/ref/order_statuses.txt`** + **`contracts/ref/carriers.txt`** — new lookup ref files for the Quick Start walkthrough

---

## [1.3.1] - 2026-03-22

### Developer Experience

- **Postman collection** — `postman/OpenDQV.postman_collection.json` + `postman/OpenDQV.postman_environment.json`: 10 folders, all 50 endpoints, collection-level pre-request script for auto-auth, 3 environment variables (`base_url`, `auth_token`, `contract_name`)
- **Demo Docker environment** — `docker compose -f docker-compose.demo.yml up -d` gives a pre-seeded environment on ports 8080/8502 in under 2 minutes; ~740 validation events across 7 contracts plus a full draft→review→active lifecycle demo
- **Demo seeder** — `scripts/seed_demo_data.py`: idempotent, deterministic (seed 42), realistic UK data with deliberate failure injection
- **`DEMO_MODE` env var** — startup banner when running the demo compose; no effect in standard deployments
- **`docs/postman.md`** — import guide, 5-request quickstart, folder reference
- **`docs/demo.md`** — launch guide, 5-step exploration path, reset and production migration instructions
- **README Quick Start** — demo compose and Postman rows added at the top of the Quick Start section

## [1.3.0] - 2026-03-22

### Contracts

Seventeen contracts upgraded from thin/weak presence checklists to production-grade
with deep domain-specific validation and regulatory commentary. AI team contract audit
(Opus) identified 14 of 40 domain contracts still as presence checklists post-v1.2.3.
This release clears the backlog completely — the contract portfolio is now 0 thin/weak.

**Bottom 5 upgraded (Weak/Thin → Solid):**

- **`automotive_vehicle`** — ISO 3779 VIN regex (17-char, excludes I/O/Q), DVLA
  fuel_type / transmission / body_type allowed_values, UK registration format,
  500k km anomaly warning
- **`pharma_clinical_trial`** — ClinicalTrials.gov NCT regex, ICH-GCP trial_phase
  values, CTCAE adverse_event_severity, informed_consent, dose_unit, subject_id
  uniqueness
- **`financial_trade`** — ISIN regex (ISO 6166), LEI regex (ISO 17442), trade_side
  values, MiFID II instrument_type taxonomy, CSDR settlement_status, settlement_date
  ≥ trade_date compare
- **`fmcg_product`** — GTIN-8/12/13/14 barcode regex, GS1 GPC category taxonomy,
  ISO 4217 currency, pack_unit standardisation, ISO 3166-1 country_of_origin
  (UK Food Information Regulations 2014)
- **`water_utility_reading`** — MOSL meter_status and read_type values (estimated
  reads invalid for billing disputes), Ofwat PR24 1,000 m3 anomaly warning,
  current ≥ previous monotonic compare

**Honourable mentions upgraded (Weak/Thin → Solid):**

- **`media_content`** — EIDR content_type taxonomy, BBFC/PEGI age rating, ISO 639-1
  language (AVMS Directive), ISO 3166-1 rights_territory, 24h duration anomaly
- **`technology_event`** — Segment Spec event_type taxonomy, platform values, UUID
  v4 event_id format, semver sdk_version validation
- **`agriculture_batch`** — AHDB crop_type taxonomy, certification scheme values
  (Red Tractor / LEAF Marque / Rainforest Alliance / Fairtrade / GlobalG.A.P.),
  ISO 3166-1 country_of_origin, yield anomaly warning
- **`retail_product`** — GTIN barcode regex, GS1 UK department taxonomy, ISO 4217
  currency, product_status lifecycle values, POS name max_length
- **`real_estate_property`** — RICS property_type taxonomy, EPC A-G values with
  MEES Regulations 2018 context, council_tax_band A-I, tenure values, listing_status

**Solid → Production-grade upgrades:**

- **`healthcare_patient`** — NHS 16+1 ethnicity, sex values (NHS Data Dictionary),
  HES admission_type, discharge_date ≥ admission_date compare, discharge_reason,
  blood_type annotated as NHS Never Event
- **`hr_employee`** — HMRC NI number regex (prefix exclusion rules), NMW/NLW salary
  warning, ISO 4217 salary_currency, employment_status lifecycle, right_to_work_status
  (Immigration Act 2014, £60k penalty context)
- **`insurance_claim`** — claim_date ≥ incident_date compare (Insurance Act 2015),
  ISO 4217 currency, IFB/IFED fraud_indicator taxonomy, excess_amount, extended
  claim_type including cyber, extended status values
- **`logistics_shipment`** — ICC Incoterms 2020 (DAT correctly replaced by DPU),
  HS tariff code regex (UK CDS), shipment_mode values, ISO 4217 currency,
  estimated_delivery ≥ dispatch compare, weight anomaly, extended status values
- **`manufacturing_iot`** — ISA-88/ISA-95 device_type taxonomy, ISA-95 status
  values, IEC 62682 alert_level, humidity 0-100% range, vibration ISO 10816 anomaly,
  OEE 0-100% bounds, pressure anomaly, extended unit_of_measure
- **`energy_meter_reading`** — MPAN 13-digit regex (ECOES/DCC), MPRN 6-10 digit
  regex (Xoserve), Ofgem BSCP read_type values, kWh anomaly, current ≥ previous
  compare, Ofgem BSC supply_type, extended meter_type (solar_export, ev_charger)
- **`telecoms_cdr`** — ITU-T E.164 MSISDN regex, GSMA IMEI 15-digit format, PLMN
  MCC-MNC format, call_end ≥ call_start compare, rating_status lifecycle,
  roaming_country ISO 3166-1, extended call_type (premium_rate, emergency)

### Fixes

- Remove extraneous `f` prefix from two string literals in `core/onboarding.py`
  (ruff F541)
- Rename ambiguous variable `l` → `ln` in `tests/test_core.py` (ruff E741)

### Tests

2,383 passing (was 2,261 in v1.2.3) — 122 new tests from upgraded contracts.

---

## [1.2.3] - 2026-03-22

### Features

- **`allowed_values` rule type** — validate that a field value is one of an inline
  list without needing a separate lookup file. Supports single-record and DuckDB
  batch validation.

  ```yaml
  - name: status_valid
    field: status
    type: allowed_values
    allowed_values: [active, inactive, pending]
    severity: error
    error_message: "status must be one of: active, inactive, pending"
  ```

- **Lifecycle webhooks** — three new webhook events fire on contract lifecycle
  transitions: `opendqv.contract.submitted` (DRAFT → REVIEW),
  `opendqv.contract.approved` (REVIEW → ACTIVE), `opendqv.contract.rejected`
  (REVIEW → DRAFT). Subscribers can notify approvers automatically.

### Contracts

Eight "adequate starter" contracts upgraded with domain-specific validation:

- **`telecoms_cdr`** — fixed `call_start`/`call_end` from date to datetime format
  (CDRs record to the second); added `call_type` allowed_values
- **`healthcare_patient`** — added ICD-10 `diagnosis_code` regex
- **`banking_transaction`** — added `transaction_type` allowed_values,
  `account_number` min_length
- **`hr_employee`** — added `contract_type` allowed_values
- **`insurance_claim`** — added `claim_type` and `claim_status` allowed_values
- **`logistics_shipment`** — added ISO 3166-1 alpha-2 country code regex,
  `shipment_status` allowed_values
- **`manufacturing_iot`** — fixed `timestamp` from date to datetime format;
  added `unit_of_measure` allowed_values
- **`energy_meter_reading`** — added `meter_type` and `reading_unit` allowed_values

Suite: 2,261 passing, 24 skipped.

---

## [1.2.2] - 2026-03-22

### Fixes

- **Code generator — silent gap eliminated:** Rule types not implemented by a
  generator target previously emitted nothing (silent drop). Now emit an explicit
  `// NOTE: requires API validation` comment for known API-only types
  (`required_if`, `lookup`, `compare`, `date_diff`, `checksum`, etc.) and a
  `// TODO` comment for any unknown future types. Users deploying generated code
  can now see exactly which rules are enforced and which require the live API.
- **Salesforce generator — `max` rule missing:** The `max` rule type was implemented
  in Snowflake and JS targets but silently dropped in Salesforce Apex. Fixed.
- **Code generator docstring:** Removed false claim "Covers all rule types."

### Tests

- **58 new parametric tests:** `TestCodeGeneratorRuleCoverage` — every rule type
  across all three targets (snowflake, salesforce, js) must produce at least one
  line of output. Silent drops will now fail CI immediately.

Suite: 2,242 passing, 24 skipped (+61 from generator coverage tests).

---

## [1.2.1] - 2026-03-22

### UI

- **Governance Audit Trail** — "Version History" tab renamed "Contract Audit &
  Lifecycle". Now shows hash chain integrity banner (✅ intact / ❌ broken),
  timeline view with proposed-by / approved-by / rejected-by / rejection-reason
  per entry, and raw history table in collapsible expander. All governance fields
  were already stored in the DB; this release surfaces them.

### Documentation

- **`docs/faq.md`** — new FAQ covering: LLM/Claude scripts vs OpenDQV, GE/Soda/dbt
  comparison, outsourced stored procedures, Databricks/Snowflake migrations, catalog
  complementarity, production readiness, and quickstart. Linked from nav bar.
- **README** — compute cost reality section, governance moat in first 200 words,
  shift-left solution framing, FAQ nav link.

### Fixes

- `core/contracts.py` + `core/storage.py`: `get_history()` now returns
  `proposed_by`, `proposed_at`, `rejected_by`, `rejected_at`, `rejection_reason`
- `api/models.py`: `ContractHistoryEntry` exposes all governance fields
- `tests/test_e2e.py`: `TestContractAuditLifecycle` — 7 Playwright E2E tests
- Lint: split import (E401) and unused hashlib import (F401) fixed

Suite: 2,181 passing, 24 skipped.

---

## [1.2.0] - 2026-03-21

### Contracts

- **`dora_ict_incident`** — EU DORA (Digital Operational Resilience Act), Articles 17-19.
  ICT incident reporting for EU financial entities (in force 17 January 2025). Enforces
  incident classification, 24h early warning and 72h notification windows via `date_diff`
  rule, root cause documentation for major/significant incidents, and remediation tracking.
  30 rules. 3 new reference files.

- **`hipaa_disclosure_accounting`** — US HIPAA 45 CFR 164.528. Accounting of disclosures
  for covered entities and business associates. Enforces recipient type, disclosure purpose,
  authorization reference (required for patient_authorization purpose), and minimum necessary
  determination (required for all non-treatment disclosures). 27 rules. 3 new reference files.

- **`sox_control_test`** — US Sarbanes-Oxley Act 2002, Sections 302/404. Internal control
  test record for US public companies. Three-level `required_if` cascade: ineffective test
  → deficiency classification → remediation plan + audit committee escalation for material
  weaknesses. 32 rules. 5 new reference files.

- **`eu_gdpr_processing_record`** — EU GDPR Article 30 ROPA. EU variant of the UK GDPR
  contract with EU Standard Contractual Clauses, 27-DPA supervisory authority lookup, and
  EU adequacy decision list. 31 rules.

- **`eu_gdpr_dsar_request`** — EU GDPR Article 15 DSAR. EU variant with EUR penalty
  references and EU supervisory authority. 31 rules.

- **`mifid_transaction_report`** — MiFID II / MiFIR Article 26. Transaction reporting for
  investment firms. LEI regex, ISIN regex, venue MIC regex enforced at point of write.
  30 rules. 3 new reference files.

Suite: 2,181 passing, 24 skipped (+239 from contract linter coverage of 6 new contracts).

---

## [1.1.0] - 2026-03-21

### Contracts

- **`gdpr_processing_record`** — UK GDPR Article 30 Record of Processing Activities
  (ROPA). Enforces lawful basis declaration (all 6 Article 6 bases), consent-specific
  fields (mechanism, timestamp, withdrawal) via `required_if`, Legitimate Interests
  Assessment gating, special category data basis (Article 9), international transfer
  safeguard, and DPO audit trail. 29 rules. 7 new reference files.

- **`gdpr_dsar_request`** — UK GDPR Article 15 Data Subject Access Request handling.
  Enforces 30-day response deadline recording at intake, identity verification gate,
  extension logic (`required_if extension_applied=true`), outcome and refusal tracking.
  31 rules.

- **Removed `books.yaml`** — accidental wizard output committed during testing.
  Contained a `merchant_category_code` artifact from an unrelated domain.

- **Removed `customer_onboarding.yaml`** — redundant with `customer` contract. Was
  in a legacy schema format incompatible with the standard contract loader.

### Security

- **Dependency floors tightened:** `PyJWT>=2.12.0` (CVE-2026-32597 — JWT algorithm
  confusion), `urllib3>=2.6.3` (4 CVEs), `cryptography>=44.0.1` (CVE-2024-12797).

### CI

- **Coverage reporting:** `pytest-cov` with `--cov-branch` now runs on every push.
  Coverage report uploaded to Codecov. Branch coverage: 74% across `core/`, `api/`,
  `security/`, `sdk/`.

- **Release automation:** `release.yml` workflow — trigger via GitHub UI
  (Actions → Create Release → Run workflow). Selects patch/minor/major bump,
  extracts CHANGELOG notes, creates tag and GitHub release. PyPI publish and
  Docker rebuild fire automatically from the release and tag events.

### Documentation

- New integration guide: `docs/integrations/gdpr-compliance.md`
- README: three-layer governance table moved to top; nav links repositioned above
  demo GIF; install script leads Option 2; ethos line labelled; GDPR callout block
  added.

### Badges

- Added: Ruff, OpenSSF Best Practices (100% passing), Coverage (74% branch).
- PyPI badge cache-busted (`?style=flat`).

Suite: 1,942 passing, 25 skipped.

---

## [1.0.7] - 2026-03-21

### Fixes

- **PyPI publish workflow** — all releases since v1.0.1 failed to publish to PyPI
  with `400 Bad Request` because `pyproject.toml` was never bumped from `1.0.0`.
  Fixed by: (a) adding a `poetry version ${GITHUB_REF_NAME#v}` step that derives
  the package version from the git tag automatically on every future release, and
  (b) adding `permissions: read-all` at the workflow top level in
  `docker-publish.yml` (Scorecard `TokenPermissions` check), and (c) pinning
  `poetry==2.3.2` in `publish.yml` (Scorecard `PinnedDependencies` check).
  The v1.0.7 release is the first to publish correctly since v1.0.0.

Suite: 1,876 passing, 25 skipped (no code changes).

---

## [1.0.6] - 2026-03-21

### Contracts

- **`martyns_law_event`** — Martyn's Law (Terrorism (Protection of Premises) Act
  2025) qualifying events contract. Distinct from `martyns_law_venue`: the
  responsible party is the event organiser, the SIA obligation is notification
  (not registration), staff obligation is a pre-event briefing (not ongoing
  training), and records are time-bounded with `event_start_date` /
  `event_end_date`. 33 rules. New reference file: `martyns_law_event_types.txt`.

### Fixes

- **Stale pip output file** — `=2.10.0` in repo root (stale artifact from v1.0.2
  PyJWT install, shell redirect mishap) removed.

Suite: 1,876 passing, 25 skipped (+43 from contract linter coverage of new contract).

---

## [1.0.5] - 2026-03-21

### Contracts

- **`building_safety_golden_thread`** — Building Safety Act 2022 Golden Thread
  compliance contract for higher-risk buildings (18m+ / 7+ storeys). Enforces
  accountable person appointment, BSR registration, safety case documentation,
  and golden thread audit trail at the point of write. 26 rules. New reference
  files: `building_safety_primary_uses.txt`.

- **`companies_house_filing`** — Economic Crime and Corporate Transparency Act
  2023 compliance contract for Companies House director and PSC identity
  verification. Enforces mandatory ID verification before a filing record is
  saved. 23 rules. New reference files: `companies_house_roles.txt`,
  `companies_house_id_verification_methods.txt`.

Suite: 1,780 passing, 25 skipped (no new tests — contract-only additions).

---

## [1.0.4] - 2026-03-21

### Contracts

- **`ppds_menu_item`** — Natasha's Law (Food Information (Amendment) (England)
  Regulations 2019) allergen compliance contract for Pre-Packed for Direct Sale
  (PPDS) food. All 14 major allergens are mandatory fields — omission triggers a
  422 before the record enters the system. 49 rules. New reference files:
  `allergen_boolean.txt`, `allergen_gluten_cereals.txt`,
  `allergen_tree_nut_types.txt`, `qsr_item_categories.txt`.

- **`martyns_law_venue`** — Terrorism (Protection of Premises) Act 2025
  compliance contract for venues and events. Two-tier enforcement: standard duty
  (200–799 capacity) and enhanced duty (800+, requires named SRP, SIA
  registration, Terrorism Protection Plan). 29 rules. New reference files:
  `martyns_law_duty_tiers.txt`, `martyns_law_venue_types.txt`.

Suite: 1,780 passing, 25 skipped (no new tests — contract-only additions).

---

## [1.0.3] - 2026-03-21

### Fixes

- **Three additional unprotected context endpoints** — `POST /generate`,
  `GET /export/gx/{name}`, and `GET /export/odcs/{name}` were missing the
  `UnknownContextError` try/except guard that existed on the three validate
  endpoints. An unknown `context` parameter on any of these would have
  produced an unhandled exception. Now returns 422 consistently.
- **Regex rule with no `pattern` now fails records** — previously a `regex`
  rule with no `pattern` field silently passed every value (no-op). Now
  returns `error_message` so the misconfiguration is visible immediately
  rather than silently corrupting data quality guarantees. This is the
  production-side fix that complements the contract linter (see below).
- **Misconfiguration warnings at contract load time** — `rule_parser.py`
  now logs a warning when rules are loaded with missing required fields:
  `regex` without `pattern`, `lookup` without `lookup_file`, `checksum`
  without `checksum_algorithm`, `date_diff` without `date_diff_field`.
  Makes broken contracts visible at startup rather than silently at
  validation time.

### Tests

454 net new tests. Suite: 1,679 passing, 25 skipped.

- **Contract linter** (`tests/test_contract_linter.py`) — 8 semantic
  completeness checks parametrised across all 29 standard contracts.
  Verifies regex rules have patterns, lookup rules have files, checksum
  rules have algorithms, compare rules have operands, date_format explicit
  formats are valid strftime, all rule types are known. A regression of the
  a regression of the `customer.yaml` no-op email rule would now be caught.
- **Endpoint consistency** (`tests/test_endpoint_consistency.py`) — unknown
  context → 422 parametrised across all 6 context-accepting endpoints.
  Adding a new endpoint without updating the list breaks the suite visibly.
- **Rule model field audit** (`tests/test_rule_model_fields.py`) — explicit
  behaviour tests for `format` (date_format), `cache_ttl`, and
  `lookup_auth_header`. Locks in that each field has the effect the model
  promises.
- **Auth mode matrix** (`tests/test_auth_modes.py`) — tests `/explain` in
  `AUTH_MODE=open` without a token (regression lock), open-mode
  bypass on key endpoints, token-mode enforcement. Tests the bypass, not
  just the block.
- **DB isolation** (`tests/conftest.py`) — test DB now uses a fresh temp
  directory per session. Eliminates false positives from stale history
  snapshots between runs.
- **Smoke test Part 4** (`scripts/run_smoke_tests.sh`) — verifies
  `PYTHON=python3.11 bash install.sh` works on a machine where `python3`
  is not in PATH (regression lock).

---

## [1.0.2] - 2026-03-21

### Security

- **Replace `python-jose` with `PyJWT`** — `python-jose` pulled `ecdsa` as a
  transitive dependency (CVE-2024-23342, Minerva timing attack on P-256). OpenDQV
  uses `HS256` exclusively; `ecdsa` was never exercised. Migrated to `PyJWT>=2.10.0`
  which has zero extra dependencies. `ecdsa`, `pyasn1`, and `rsa` are removed from
  the dependency tree. API surface unchanged — `jwt.encode`/`jwt.decode` signatures
  are identical.
- **Starlette `FileResponse` DoS alerts dismissed** (CVE-2025-62727, CVE-2025-54121)
  — OpenDQV uses neither `FileResponse` nor `StaticFiles`. Both vulnerable code paths
  are unreachable. Alerts dismissed with documented rationale.

### Documentation

- `README.md` — added *"The shift-left distinction that actually matters"* section
  to `## Why OpenDQV?`: direct comparison table contrasting industry "shift-left" tools
  with true pre-write validation.
- `README.md` — added three-layer governance architecture table to `## What OpenDQV
  is NOT`: write-time enforcement (OpenDQV) / catalog+stewardship (Atlan, Collibra,
  Purview) / pipeline testing+observability (GX, Soda, Monte Carlo). Answers the
  most common evaluator question — how does this fit with tools we already have?

---

## [1.0.1] - 2026-03-21

### Fixes

- **`date_format` validator** — `rule.format` (strftime syntax) is now used as the
  primary format when specified. Previously the field was accepted by the Rule model
  but silently ignored; only four hardcoded formats were tried. Custom formats such as
  `'%Y-%m-%d %H:%M:%S'` (space-separated datetime, common in SQL Server exports) now
  validate correctly.
- **`/explain` endpoint** — respects `AUTH_MODE=open`. The auth check order was
  inverted: an absent token raised 401 before the auth-mode check was reached, making
  the endpoint unreachable without a token even in open mode.
- **`/validate/batch/file`** — unknown `context` values now return `422` instead of
  an unhandled exception. The try/except for `UnknownContextError` was present on
  `/validate` and `/validate/batch` but missing on the file upload endpoint.
- **`contracts/customer.yaml`** — `valid_email` regex rule now includes the email
  pattern. The rule existed but had no `pattern` field, making it a no-op that
  accepted any value including invalid emails.
- **`install.sh`** — added `PYTHON` environment variable override. Users with Python
  3.11 installed under a non-default command (e.g. `python3.11` via Homebrew on macOS)
  can now run `PYTHON=python3.11 bash install.sh` instead of failing silently.

### Documentation

- `docs/rules/explain_endpoint.md` — corrected auth behaviour: documents
  `AUTH_MODE=open` vs `AUTH_MODE=token` behaviour and `OPENDQV_EXPLAIN_PUBLIC` flag.
- `README.md` — `date_format` rule entry clarified: `format` is optional, uses Python
  strftime syntax, tried before fallback list; all four fallback formats listed.
- `docs/troubleshooting.md` — added `PYTHON=python3.11 bash install.sh` override
  under Python version troubleshooting.
- `docs/quickstart.md` — same PYTHON override tip added to Python install section.
- `docs/runbook.md` — corrected token generation curl command to current API path.

---

## [1.0.0] - 2026-03-20

Initial public release.

### Core
- Single-record and batch validation engine (DuckDB-powered batch)
- 24 rule types: `regex`, `min`, `max`, `range`, `not_empty`, `min_length`, `max_length`, `date_format`, `unique`, `min_age`, `max_age`, `lookup`, `compare`, `required_if`, `age_match`, `checksum`, `cross_field_range`, `field_sum`, `forbidden_if`, `conditional_value`, `date_diff`, `ratio_check`, `conditional_lookup`, `geospatial_bounds`
- YAML data contracts with context-aware field overrides
- Contract lifecycle management (draft / review / active / archived) and version history

### API & Integrations
- FastAPI REST API with JWT PAT authentication (open / token modes)
- GraphQL API
- MCP server — exposes all six tools (`validate_record`, `validate_batch`, `list_contracts`, `get_contract`, `explain_error`, `create_contract_draft`) to Claude Desktop, Cursor, and any MCP-compatible agent framework
- MCP `create_contract_draft` write tool — agents can propose contracts; blocked from activation until human approves via review workflow
- Contract review workflow — `DRAFT → REVIEW → ACTIVE` lifecycle with `submit-review`, `approve`, `reject` endpoints; MCP-sourced drafts cannot bypass review
- Token role differentiation — `validator`, `editor`, `approver`, `auditor`, `admin` roles on PATs
- Importers: Great Expectations (v0.x + v1.x), dbt schema.yml, Soda Core checks, CSV rule definitions, ODCS 3.1, CSVW (W3C CSV on the Web), OTel semantic conventions, NDC (FDA National Drug Code)
- Webhook notifications for `opendqv.validation.failed`, `opendqv.validation.warning`, `opendqv.batch.failed`
- Push-down code generation (Salesforce Apex, JavaScript, Snowflake UDF)
- Python SDK with guard decorator
- Federation — publish contracts to a parent node

### Tooling
- Streamlit workbench UI (Contracts, Validate, Profiler, Webhooks, Version History, CLI Guide, and more)
- CLI tool with `list`, `show`, `validate`, `generate`, `import-*`, `export-gx`, `export-odcs`, `export-dbt`, `audit-verify`, `contracts-import-dir` commands
- CLI review commands — `submit-review`, `approve`, `reject`, `token-generate` subcommands
- Onboarding wizard — Docker detection, rule inference, starter contract, first validation in under 90 seconds
- Rule profiler — analyse datasets to auto-generate contracts with suggested rules
- Prometheus metrics and monitoring dashboard
- `scripts/run_smoke_tests.sh` — 43-check smoke test suite (isolated unit tests, full HTTP stack, pip install CLI) with pre-flight port check
- `Dockerfile.smoketest` — clean-room Python 3.11 container for unit test isolation

### Security
- Role validation whitelist at token generation — `/tokens/generate` now rejects unknown roles (e.g. `superadmin`) with HTTP 422. Only the six defined roles (`validator`, `reader`, `auditor`, `editor`, `approver`, `admin`) are accepted.
- RBAC enforcement on import, webhook, and reload endpoints — `POST /import/*` and `POST/DELETE /webhooks` now require `editor` or `admin`; `POST /contracts/reload` requires `admin`. Previously any authenticated user could trigger these operations.
- RBAC documentation corrected — all roles can validate (no role check on `/validate`); `reader` and `validator` are semantically distinct but functionally equivalent; `auditor` additionally has access to `GET /trace/verify`.

### Audit
- NTP clock synchronisation check at startup — OpenDQV queries `pool.ntp.org` at startup and records the result (`clock_status`, `skew_ms`, `ntp_source`) in the node health log. Gives auditors evidence that timestamps were accurate when the chain was written. Graceful failure if network unavailable.
- `opendqv audit-verify` upgraded — now outputs a **Clock Synchronization** section after chain integrity. Shows clock status for every startup event; warns if skew > 5 seconds or NTP was unavailable.
- `core/clock_sync.py` — new module. Pure socket NTP query, 2-second timeout, no external dependencies. RFC 3161 trusted timestamp anchoring is the documented commercial upgrade path for regulated environments.

### Fixes
- `compare_to: now` timezone handling — sentinel now uses `datetime.now(timezone.utc)` (was naive). Timezone-aware input values (e.g. `+01:00`, `Z`) are normalised to UTC before comparison. Previously raised `TypeError` when comparing aware and naive datetimes.
- `compare_to: today`, `min_age`, `max_age` — all `datetime.today()` calls replaced with `datetime.now(timezone.utc)`. Sentinel now resolves to the current UTC date consistently regardless of server timezone setting.
- `cli.py` `token-generate` command — fixed `KeyError: 'pat'` (key is `'token'`)
- `pyproject.toml` — added `cli.py`, `config.py`, `main.py` to `packages`; previously missing, causing `ModuleNotFoundError` after `pip install`

### Deployment
- Docker Compose with dev, prod, and perf overlays
- Production serving via Gunicorn + UvicornWorker
- GitHub Actions CI/CD pipeline
- SQLite persistence for contract history and webhooks

### Performance
- ~208 req/s sustained (4 Gunicorn workers, 5-minute stabilised), p50=19ms, p99=205ms, zero errors across 218K requests
- Benchmarked on Dell XPS 13 i5-7200U (Linux, native Docker)
- macOS (i7-1068NG7, Docker Desktop): 257.3 req/s sustained over 10 minutes, zero errors across 233K requests
- ARM64 (Raspberry Pi 400): 79.1 req/s sustained over 10 minutes, zero errors across 72K requests
- Windows 10 (i7, Docker Desktop): 185.1 req/s, zero errors
