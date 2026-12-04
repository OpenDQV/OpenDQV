import asyncio
import os
import logging
import threading

from fastapi import APIRouter, HTTPException
from slowapi import Limiter
from slowapi.util import get_remote_address

import opendqv.config as config
from opendqv.core.contracts import ContractRegistry
from opendqv.core.rule_parser import ContractStatus
from opendqv.core.worker_heartbeat import heartbeat
from opendqv.core.webhooks import WebhookManager
from opendqv.core.federation import FederationLog
from opendqv.core.node_health import NodeHealthStateMachine
from opendqv.core.isolation_log import IsolationLog
from opendqv.core.quality_stats import QualityStats
from opendqv.core.quality_analytics import QualityAnalytics
from opendqv.core.explainer import KEEP_ADVICE_ON_WARNING, WARNING_FIX, _is_warning, quick_fix

_federation_log = FederationLog(config.DB_PATH)
_node_health = NodeHealthStateMachine(config.DB_PATH)
_isolation_log = IsolationLog(config.DB_PATH)
_quality_stats = QualityStats(config.DB_PATH)
_quality_analytics = QualityAnalytics(config.DB_PATH)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["OpenDQV"])
limiter = Limiter(key_func=get_remote_address)


def _make_limit(rate_str: str):
    if rate_str.strip().lower() in config._RATE_LIMIT_OFF_VALUES:
        def _noop(func):
            return func
        return _noop
    return limiter.limit(rate_str)


_validate_limit = _make_limit(config.RATE_LIMIT_VALIDATE)
_default_limit = _make_limit(config.RATE_LIMIT_DEFAULT)
_tokens_limit = _make_limit(config.RATE_LIMIT_TOKENS)


def _get_contract_or_404(name: str):
    contract = registry.get(name)
    if not contract:
        raise HTTPException(status_code=404, detail=f"Contract '{name}' not found")
    return contract


def _get_contract_versioned_or_404(name: str, version: str):
    contract = registry.get(name, version)
    if not contract:
        raise HTTPException(status_code=404, detail=f"Contract '{name}' version '{version}' not found")
    return contract


def _get_contract_hash(contract_name: str):
    history = registry.get_history(contract_name)
    if not history:
        return None, None
    last = history[-1]
    return last.get("entry_hash"), last.get("content_hash")


def _check_validate_in_states(contract, contract_name: str, allow_draft: bool) -> None:
    if not allow_draft and hasattr(contract, 'validate_in_states') and contract.validate_in_states:
        if contract.status.value not in contract.validate_in_states:
            raise HTTPException(
                status_code=422,
                detail=f"Contract '{contract_name}' is in status '{contract.status.value}' which is not in validate_in_states {contract.validate_in_states}"
            )


def _assert_contract_overwritable(name: str, user: str, surface: str) -> None:
    """Refuse to replace a governed contract via a bulk file-write surface.

    CRT177 Tier 2. The import and profiler `save=true` paths write contract YAML
    with a bare `open(..., "w")` and then `registry.reload()`. They never went
    through the rule-mutation API, so `_assert_contract_mutable` (the 409 that
    protects ACTIVE contracts) never ran — and the contract name is
    caller-supplied. An `editor` could therefore point an import at the name of
    a live ACTIVE contract and replace its rules wholesale.

    That also bypasses the status-transition guard: because imports now
    correctly land as DRAFT, overwriting an ACTIVE contract would *demote* it —
    something `POST /contracts/{name}/status` deliberately restricts to
    approver/admin, since DRAFT unlocks rule mutation.

    Creating a new contract, or refreshing an existing DRAFT, stays allowed.
    """
    if not registry:
        return

    # Match case-insensitively. The lookup is a case-SENSITIVE dict, but the
    # write is `open(f"{name}.yaml", "w")` on a filesystem that may be
    # case-INSENSITIVE (Windows and macOS defaults — both supported targets).
    # There, "Customer" and "customer" are the same inode, so a case-sensitive
    # "doesn't exist" verdict would let the write silently replace a live ACTIVE
    # contract — the very hole this guard closes. On a case-sensitive
    # filesystem the same input instead plants a confusable near-duplicate
    # beside the governed contract. Both are refused. (CRT177 Tier 2)
    folded = name.casefold()
    for existing_name in list(registry._contracts.keys()):
        if existing_name.casefold() != folded:
            continue
        existing = registry.get(existing_name)
        if existing is None:
            continue
        if existing_name != name:
            logger.warning(
                "contract_overwrite_blocked contract=%s conflicts_with=%s surface=%s caller=%s",
                name, existing_name, surface, user,
            )
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Contract name '{name}' differs only by case from the existing contract "
                    f"'{existing_name}' and will not be written by {surface}. Use a distinct name."
                ),
            )
        if existing.status != ContractStatus.DRAFT:
            logger.warning(
                "contract_overwrite_blocked contract=%s surface=%s caller=%s status=%s",
                name, surface, user, existing.status.value,
            )
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Contract '{name}' already exists with status "
                    f"'{existing.status.value}' and will not be overwritten by {surface}. "
                    f"Use a different name, or create a draft version first via "
                    f"POST /api/v1/contracts/{name}/version."
                ),
            )


def _assert_contract_mutable(contract, name: str, user: str, op: str) -> None:
    if contract.status == ContractStatus.ACTIVE:
        logger.warning(
            "rule_mutation_blocked contract=%s op=%s caller=%s status=active",
            name, op, user,
        )
        raise HTTPException(
            status_code=409,
            detail=(
                f"Contract '{name}' is ACTIVE. Rule mutations are not permitted on active contracts. "
                f"To modify rules, use POST /api/v1/contracts/{name}/version to create a new draft version."
            ),
        )
    if contract.status == ContractStatus.REVIEW:
        # CRT178 #6: a contract under review is frozen — editing it after the
        # reviewer has looked at it is the maker-checker TOCTOU.
        logger.warning(
            "rule_mutation_blocked contract=%s op=%s caller=%s status=review",
            name, op, user,
        )
        raise HTTPException(
            status_code=409,
            detail=(
                f"Contract '{name}' is under REVIEW and frozen. Rule mutations are not permitted while a "
                f"contract awaits approval. Reject it back to DRAFT (POST /api/v1/contracts/{name}/reject) "
                f"to edit, or approve it."
            ),
        )
    if config.CONTRACT_EDIT_MODE != "auto":
        logger.info("contract_edit_mode=%s contract=%s op=%s", config.CONTRACT_EDIT_MODE, name, op)


MASK_RECORD_VALUES: str = os.environ.get("OPENDQV_MASK_RECORD_VALUES", "false").lower()

EXPLAIN_PUBLIC: bool = os.environ.get("OPENDQV_EXPLAIN_PUBLIC", "false").lower() == "true"

MAX_UPLOAD_MB: int = int(os.environ.get("OPENDQV_MAX_UPLOAD_MB", "10"))


async def _async_record_quality_stats(
    contract_name: str,
    contract_version: str,
    context,
    total: int,
    passed: int,
    failed: int,
    rule_failure_counts: dict,
    agent_id: str,
    mode: str = "enforcement",
    event_id: str = "",
    caller_principal: str = "",
    effective_rule_hash: str = "",
    entry_hash: str = "",
    content_hash: str = "",
    latency_ms_avg: float = 0.0,
) -> None:
    try:
        await asyncio.to_thread(
            _quality_stats.record_batch,
            contract_name=contract_name,
            contract_version=contract_version,
            context=context,
            total=total,
            passed=passed,
            failed=failed,
            rule_failure_counts=rule_failure_counts,
            agent_id=agent_id,
            mode=mode,
            event_id=event_id,
            caller_principal=caller_principal,
            effective_rule_hash=effective_rule_hash,
            entry_hash=entry_hash,
            content_hash=content_hash,
            latency_ms_avg=latency_ms_avg,
        )
    except Exception:
        logger.exception("async quality_stats.record_batch failed — stats may be incomplete")


async def _async_heartbeat(contract_name: str, contract_version: str) -> None:
    try:
        await asyncio.to_thread(heartbeat.record_validation, contract_name, contract_version)
    except Exception:
        logger.exception("async heartbeat.record_validation failed")


def _parse_upload(content: bytes, filename: str):
    import io
    import pandas as pd

    if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {MAX_UPLOAD_MB}MB limit. "
                   f"Set OPENDQV_MAX_UPLOAD_MB to increase. Received: {len(content) // 1024}KB",
        )
    # 3.0.6 (both engines): a CSV cell is text — 0012345678905 keeps its
    # leading zeros (read as the integer 12345678905 it failed every GTIN
    # check digit) — and a blank cell reads as "", which is absent, never NaN.
    # "NA", "null" and "NaN" cells are text too.
    csv_kwargs = {"dtype": str, "keep_default_na": False}
    try:
        if filename.endswith(".parquet"):
            return pd.read_parquet(io.BytesIO(content))
        elif filename.endswith(".csv"):
            return pd.read_csv(io.BytesIO(content), **csv_kwargs)
        else:
            try:
                return pd.read_csv(io.BytesIO(content), **csv_kwargs)
            except Exception:
                raise HTTPException(status_code=400, detail="Unsupported file format. Use CSV or Parquet.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid file format. Expected CSV or Parquet.")



from opendqv.core.contracts import CONTRACT_NAME_RE as _CONTRACT_NAME_RE  # single source of truth (CRT178 #10)

def _validate_contract_name(name: str) -> None:
    if not _CONTRACT_NAME_RE.match(name):
        raise HTTPException(
            status_code=422,
            detail=(
                f"Invalid contract name '{name}'. "
                "Names must contain only letters, digits, hyphens, and underscores (1–100 chars)."
            ),
        )


registry: ContractRegistry = None

webhook_manager = WebhookManager(config.DB_PATH)

_sse_lock = threading.Lock()
_sse_active = 0


def _mask_errors(errors: list, mask_mode: str = None) -> list:
    import hashlib as _hl
    mode = MASK_RECORD_VALUES if mask_mode is None else str(mask_mode).lower()
    if mode in ("false", "0", "no", ""):
        return errors
    result = []
    for e in errors:
        if "value" in e:
            raw = str(e["value"])
            if mode == "hash":
                masked = _hl.sha256(raw.encode()).hexdigest()[:12]
            else:
                masked = "[REDACTED]"
            e = {**e, "value": masked}
        result.append(e)
    return result


def _add_suggested_fixes(errors: list, rules: list) -> list:
    rule_meta = {
        r.name: (r.type, getattr(r, "compare_to", "") or "", getattr(r, "severity", None))
        for r in rules
    }
    result = []
    for e in errors:
        rule_type, compare_to, rule_severity = rule_meta.get(e.get("rule", ""), ("", "", None))
        # 3.0.11: the severity the engine reported is the effective one; the
        # rule's own is the fallback, and absent means error.
        severity = e.get("severity") or rule_severity or "error"
        if rule_type and _is_warning(severity) and rule_type not in KEEP_ADVICE_ON_WARNING:
            # A warning flags for review; it never rejects, so no advice to
            # move the value (this also outranks the type-mismatch hint).
            result.append({**e, "suggested_fix": WARNING_FIX})
            continue
        # v2.3.23 outside-review follow-on (Sonnet ae22a28117b2d4f7b):
        # OPENDQV_TYPE_MISMATCH errors must NOT inherit the rule's
        # generic min/max suggested_fix ("Increase the value...") —
        # the engineer needs a coercion hint, not a value-adjustment
        # hint. Inside-view agent caught this immediately after the
        # error_code+message swap shipped: code/message correct,
        # suggested_fix stale. Override here at the augmentation
        # layer so the validator stays pure.
        if e.get("error_code") == "OPENDQV_TYPE_MISMATCH":
            msg = e.get("message", "")
            type_name = msg.split("got ")[-1].strip() if "got " in msg else "unknown type"
            fix = (
                f"Check that the value is a numeric type (int or float). "
                f"Received {type_name} — coerce to a number before validating."
            )
        else:
            fix = (
                quick_fix(rule_type, e.get("message", ""), compare_to=compare_to, severity=severity)
                if rule_type
                else None
            )
        result.append({**e, "suggested_fix": fix})
    return result


def set_registry(reg: ContractRegistry):
    global registry
    registry = reg
