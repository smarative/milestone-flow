#!/usr/bin/env python3
"""Deterministic milestone-flow staffing resolver.

Python 3 standard library only. The helper validates normalized host/state/request JSON,
generates capability and decision artifacts, applies resolver-owned state mutations, and
validates copied tracker/reply artifacts. It performs no network access and writes only the
explicit output paths supplied on its command line.
"""

import argparse
import copy
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HOST_SCHEMA = "milestone-flow-staffing-host/1"
STATE_SCHEMA = "milestone-flow-staffing-state/1"
REQUEST_SCHEMA = "milestone-flow-staffing-request/1"
DECISION_SCHEMA = "milestone-flow-staffing-decision/1"

CANONICAL_EFFORT_RANKS = {
    "none": 0,
    "off": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "xhigh": 4,
    "max": 5,
    "ultrathink": 6,
}
POOL_RANK = {"loose": 0, "normal": 1, "unstated": 2, "tight": 3}
POOL_STATES = {"tight", "normal", "loose", "out"}
USER_LINE_KINDS = {"quota", "constraint", "staffing"}
USER_LINE_STRENGTHS = {"ranking", "hard", "choice", "out"}
ROLES = {"executor", "reviewer"}
STATUSES = {"OK", "HOLD", "ASK_USER", "AWAITING_RELAY", "PENDING_EXECUTOR"}
HOST_SOURCES = {"host-export", "user-supplied", "pm-transcribed"}
OBJECTION_BASES = {"capability", "context"}
POOL_BASES = {"pool", "quota"}
# Small work states short-edit or answer; large work kept in the session by the request channels states context.
SESSION_REASON_BASES = {"short-edit", "answer", "context"}
ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
CHANNEL_RE = re.compile(r"[A-Za-z0-9_-]+\Z")
BINDING_RE = re.compile(
    r"(?P<wrap>[`\"']?)(?<![A-Za-z0-9._/-])(?P<target>[A-Za-z0-9][A-Za-z0-9._/-]*):(?!//)"
    r"(?P<effort>[^\s`\"'()\[\]{}<>@]+)(?P<close>[`\"']?)(?:\s+(?P<extra>[A-Za-z0-9_-]+))?"
    r"\s+@(?P<channel>[A-Za-z0-9_-]+)(?P<trail>[`\"']?)"
)
CHANNELLESS_RE = re.compile(
    r"(?<![A-Za-z0-9._/-])(?P<target>(?P<route>[A-Za-z0-9][A-Za-z0-9._-]*)/(?P<model>[A-Za-z0-9][A-Za-z0-9._-]*))"
    r":(?P<effort>[A-Za-z0-9][A-Za-z0-9._/-]*)"
)
ROUTELESS_RE = re.compile(r"(?<![A-Za-z0-9._/-])(?P<target>[A-Za-z0-9][A-Za-z0-9._-]*):(?P<effort>[A-Za-z0-9][A-Za-z0-9._/-]*)")
# The user's own choice, `lanes: build→<model>:<effort> | check→...`: not a binding, so it needs no channel.
LANE = r"[\w-]+\s*(?:→|->)\s*`?[A-Za-z0-9][A-Za-z0-9._/-]*:[A-Za-z0-9][A-Za-z0-9._-]*`?"
LANES_RE = re.compile(rf"(?i)\blanes:\s*`?{LANE}(?:\s*\|\s*{LANE})*")
PUNCT_STRIP = "`~*_[](){}<>\"'.,;:!?“”‘’—–"
BAD_EFFORT_CHARS = set("`\"'()[]{}<>")
BEGIN_RE = re.compile(r"^<!-- milestone-flow-staffing:begin ([a-z-]+) -->$")
END_LINE = "<!-- milestone-flow-staffing:end -->"
SUMMARY_KIND = "capability-summary"
BLOCK_ORDER = ["decision-summary", "staffing-bindings", "staffing-proposals", "staffing-disclosure", "staffing-session", "staffing-scope"]
# Blocks the user must see: a decision reported this turn needs each unchanged in the reply.
REPLY_KINDS = ("staffing-disclosure", "staffing-session", "staffing-scope")
DISPATCH_KIND = "staffing-dispatch"
NOT_DISPATCHABLE = "validate failed; nothing here is dispatchable\n"
# Written by `validate --turn-start` at the start of a user turn; decisions reported after the last one are this turn's.
TURN_MARK = "milestone-flow-turn-start"


class InputError(Exception):
    pass


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def canonical_sha256(obj):
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InputError(f"{path}: cannot read valid JSON: {exc}") from exc


def write_bytes(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(p)


def write_json(path, obj):
    write_bytes(path, (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"))


def write_text(path, text):
    write_bytes(path, text.encode("utf-8"))


def read_text_exact(path):
    """Read without newline translation: the tracker is rewritten under append-only rules,
    so bytes the resolver did not add must survive unchanged (schema: existing tracker bytes are kept)."""
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


def file_line_ending(text):
    idx = text.find("\n")
    return "\r\n" if idx >= 1 and text[idx - 1] == "\r" else "\n"


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_str(value):
    return isinstance(value, str)


def opt_str(value):
    return value is None or isinstance(value, str)


def reject_unknown(obj, allowed, where, errors):
    if isinstance(obj, dict):
        for key in sorted(set(obj) - set(allowed)):
            errors.append(f"{where}.{key} is unsupported")


def binding_charset_error(value):
    if not is_str(value):
        return "not a string"
    if not value:
        return "is empty"
    if value.startswith("//"):
        return "begins //"
    if any(ch.isspace() or ch in "@:" or ch in BAD_EFFORT_CHARS for ch in value):
        return "contains whitespace, @, :, or wrapper/bracket characters"
    if value in {"default", "auto", "n/a"}:
        return "is reserved or non-dispatchable"
    return None


def validate_effort_ranks(value, where, errors):
    if value is None:
        return
    if not isinstance(value, dict):
        errors.append(f"{where}: effort_ranks must be an object or null")
        return
    for key, rank in value.items():
        if not is_str(key) or not key:
            errors.append(f"{where}: effort_ranks has an empty or non-string effort name")
        elif binding_charset_error(key):
            errors.append(f"{where}: effort_ranks key {key!r} {binding_charset_error(key)}")
        if not is_int(rank) or rank < 0:
            errors.append(f"{where}: effort rank for {key!r} must be a non-negative integer")


def validate_host_id(value, where, errors):
    if value is None:
        return
    if not is_str(value) or not value:
        errors.append(f"{where}: host_id must be a non-empty string or null")
        return
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        errors.append(f"{where}: host_id must not contain whitespace or control characters")


def validate_payload_fields(value, where, errors):
    if value is None:
        return
    if not isinstance(value, dict):
        errors.append(f"{where}: payload_fields must be an object or null")
        return
    paths = []
    for logical, path in value.items():
        if logical not in {"route", "model", "effort", "channel", "tool", "prompt"}:
            errors.append(f"{where}: unsupported payload_fields logical name {logical!r}")
        if not is_str(path) or not path:
            errors.append(f"{where}: payload path for {logical!r} must be a non-empty string")
            continue
        parts = path.split(".")
        if any(not part for part in parts):
            errors.append(f"{where}: payload path for {logical!r} has an empty segment")
        if any(part.isdigit() or "[" in part or "]" in part for part in parts):
            errors.append(f"{where}: payload path for {logical!r} uses unsupported array syntax")
        if logical == "effort" and path.count("{effort_option}") != 1:
            errors.append(f"{where}: payload_fields.effort must contain exactly one {{effort_option}} placeholder")
        elif logical != "effort" and "{effort_option}" in path:
            errors.append(f"{where}: payload_fields.{logical} must not contain {{effort_option}}")
        paths.append((logical, parts))
    for i, (a_name, a_parts) in enumerate(paths):
        for b_name, b_parts in paths[i + 1:]:
            n = min(len(a_parts), len(b_parts))
            if a_parts[:n] == b_parts[:n]:
                errors.append(f"{where}: payload path collision between {a_name!r} and {b_name!r}")


def validate_host(host):
    errors = []
    if not isinstance(host, dict):
        return ["host must be a JSON object"]
    if host.get("schema") != HOST_SCHEMA:
        errors.append(f"host schema must be {HOST_SCHEMA!r}")
    reject_unknown(host, {"schema", "source", "session", "routes"}, "host", errors)
    if host.get("source") not in HOST_SOURCES:
        errors.append("host.source must name who authored the manifest: " + ", ".join(sorted(HOST_SOURCES)))

    session = host.get("session")
    if not isinstance(session, dict):
        errors.append("host.session must be an object")
        session = {}
    reject_unknown(session, {"route", "model", "effort", "model_key", "maker", "price", "tier", "route_in_binding", "effort_ranks", "host_id"}, "host.session", errors)
    for key in ("route", "effort", "model_key", "maker"):
        if not opt_str(session.get(key)):
            errors.append(f"host.session.{key} must be a string or null")
    for key in ("price", "tier"):
        value = session.get(key)
        if value is not None and (not is_int(value) or value < 0):
            errors.append(f"host.session.{key} must be a non-negative integer or null")
    if not isinstance(session.get("route_in_binding"), bool):
        errors.append("host.session.route_in_binding must be boolean")
    if session.get("route") is not None and not ID_RE.fullmatch(session.get("route") or ""):
        errors.append("host.session.route is outside the binding-safe charset")
    # A live session that cannot be represented exactly is invalid, so the model is required.
    if not isinstance(session.get("model"), str) or not ID_RE.fullmatch(session.get("model")):
        errors.append("host.session.model must be the exact session spelling in the binding-safe charset")
    if session.get("route") is None and session.get("route_in_binding") is True:
        errors.append("host.session.route:null cannot use route_in_binding:true")
    effort = session.get("effort")
    if effort is not None:
        if not effort or effort.startswith("//") or any(ch.isspace() or ch in "@:" or ch in BAD_EFFORT_CHARS for ch in effort):
            errors.append("host.session.effort is empty or has characters unsafe for bindings")
    else:
        errors.append("host.session.effort is required; use 'n/a' when no effort control exists")
    validate_effort_ranks(session.get("effort_ranks"), "host.session", errors)
    validate_host_id(session.get("host_id"), "host.session", errors)

    routes = host.get("routes")
    if not isinstance(routes, list):
        errors.append("host.routes must be an array")
        routes = []
    seen_routes = set()
    null_routes = 0
    no_binding_routes = 0
    keyed_entries = {}

    def remember_key(key, maker, tier, price, where):
        if key is None:
            return
        fact = (maker, tier, price)
        if key in keyed_entries and keyed_entries[key][0] != fact:
            errors.append(f"{where}: model_key {key!r} has inconsistent maker/tier/price with {keyed_entries[key][1]}")
        else:
            keyed_entries.setdefault(key, (fact, where))

    remember_key(session.get("model_key"), session.get("maker"), session.get("tier"), session.get("price"), "host.session")

    for ri, route in enumerate(routes):
        where = f"routes[{ri}]"
        if not isinstance(route, dict):
            errors.append(f"{where}: route must be an object")
            continue
        reject_unknown(route, {"id", "label", "status", "status_reason", "complete", "omitted_count", "route_in_binding", "tools"}, where, errors)
        rid = route.get("id")
        if rid is None:
            null_routes += 1
            if route.get("route_in_binding") is True:
                errors.append(f"{where}: id:null cannot use route_in_binding:true")
        elif not is_str(rid) or not ID_RE.fullmatch(rid):
            errors.append(f"{where}: non-null route id is outside the binding-safe charset")
        elif rid in seen_routes:
            errors.append(f"{where}: duplicate route id {rid!r}")
        else:
            seen_routes.add(rid)
        if route.get("route_in_binding") is False:
            no_binding_routes += 1
        if not isinstance(route.get("route_in_binding"), bool):
            errors.append(f"{where}.route_in_binding must be boolean")
        if route.get("status") not in {"available", "unavailable", "disabled"}:
            errors.append(f"{where}.status must be available, unavailable, or disabled")
        if not opt_str(route.get("status_reason")):
            errors.append(f"{where}.status_reason must be a string or null")
        if not isinstance(route.get("complete"), bool):
            errors.append(f"{where}.complete must be boolean")
        if not is_int(route.get("omitted_count")) or route.get("omitted_count") < 0:
            errors.append(f"{where}.omitted_count must be a non-negative integer")
        if not opt_str(route.get("label")):
            errors.append(f"{where}.label must be a string or null")
        tools = route.get("tools")
        if not isinstance(tools, list):
            errors.append(f"{where}.tools must be an array")
            continue
        seen_tools = set()
        for ti, tool in enumerate(tools):
            tw = f"{where}.tools[{ti}]"
            if not isinstance(tool, dict):
                errors.append(f"{tw}: tool must be an object")
                continue
            reject_unknown(tool, {"call", "channel", "takes_model", "effort_option", "effort_ranks", "payload_fields", "models"}, tw, errors)
            call = tool.get("call")
            if not is_str(call) or not call:
                errors.append(f"{tw}.call must be a non-empty string")
            elif call in seen_tools:
                errors.append(f"{tw}: duplicate tool call {call!r} on route {rid!r}")
            else:
                seen_tools.add(call)
            channel = tool.get("channel")
            if not is_str(channel) or not CHANNEL_RE.fullmatch(channel):
                errors.append(f"{tw}.channel is outside the binding-safe charset")
            elif channel == "session":
                errors.append(f"{tw}.channel session is reserved for the session pseudo-placement")
            if not isinstance(tool.get("takes_model"), bool):
                errors.append(f"{tw}.takes_model must be boolean")
            elif tool.get("takes_model") is False and isinstance(tool.get("models"), list) and len(tool.get("models")) != 1:
                errors.append(f"{tw}: takes_model:false requires exactly one implicit model entry")
            if not opt_str(tool.get("effort_option")):
                errors.append(f"{tw}.effort_option must be a string or null")
            validate_effort_ranks(tool.get("effort_ranks"), tw, errors)
            validate_payload_fields(tool.get("payload_fields"), tw, errors)
            models = tool.get("models")
            if not isinstance(models, list):
                errors.append(f"{tw}.models must be an array")
                continue
            seen_models = set()
            for mi, model in enumerate(models):
                mw = f"{tw}.models[{mi}]"
                if not isinstance(model, dict):
                    errors.append(f"{mw}: model must be an object")
                    continue
                reject_unknown(model, {"id", "label", "maker", "model_key", "price", "tier", "status", "status_reason", "effort_option", "effort_ranks", "effort_values", "default_effort", "host_id"}, mw, errors)
                mid = model.get("id")
                if not is_str(mid) or not ID_RE.fullmatch(mid):
                    errors.append(f"{mw}.id is outside the binding-safe charset")
                elif mid in seen_models:
                    errors.append(f"{mw}: duplicate model id {mid!r} in tool")
                else:
                    seen_models.add(mid)
                if not opt_str(model.get("label")):
                    errors.append(f"{mw}.label must be a string or null")
                for key in ("maker", "model_key"):
                    if not opt_str(model.get(key)):
                        errors.append(f"{mw}.{key} must be a string or null")
                for key in ("price", "tier"):
                    value = model.get(key)
                    if value is not None and (not is_int(value) or value < 0):
                        errors.append(f"{mw}.{key} must be a non-negative integer or null")
                if model.get("status") not in {"available", "unavailable", "disabled"}:
                    errors.append(f"{mw}.status must be available, unavailable, or disabled")
                if not opt_str(model.get("status_reason")):
                    errors.append(f"{mw}.status_reason must be a string or null")
                if not opt_str(model.get("effort_option")):
                    errors.append(f"{mw}.effort_option must be a string or null")
                if not opt_str(model.get("default_effort")):
                    errors.append(f"{mw}.default_effort must be a string or null")
                validate_effort_ranks(model.get("effort_ranks"), mw, errors)
                validate_host_id(model.get("host_id"), mw, errors)
                if model.get("host_id") is not None and tool.get("takes_model") is False:
                    errors.append(f"{mw}: host_id is invalid on takes_model:false, whose implicit model is never sent in a payload")
                values = model.get("effort_values")
                if not isinstance(values, list):
                    errors.append(f"{mw}.effort_values must be an array")
                    values = []
                seen_values = set()
                for value in values:
                    why = binding_charset_error(value)
                    if why:
                        errors.append(f"{mw}.effort_values value {value!r} {why}")
                    elif value in seen_values:
                        errors.append(f"{mw}.effort_values duplicates {value!r}")
                    else:
                        seen_values.add(value)
                effective_option = model.get("effort_option") or tool.get("effort_option")
                if values and tool.get("payload_fields") and "effort" in (tool.get("payload_fields") or {}) and not effective_option:
                    errors.append(f"{mw}: non-empty effort_values has no effective effort option")
                remember_key(model.get("model_key"), model.get("maker"), model.get("tier"), model.get("price"), mw)
            spelling_owner = {}
            for mi, model in enumerate(models):
                if isinstance(model, dict) and is_str(model.get("id")):
                    spelling_owner.setdefault(model.get("id"), mi)
            for mi, model in enumerate(models):
                if not isinstance(model, dict):
                    continue
                hid = model.get("host_id")
                if not (is_str(hid) and hid):
                    continue
                owner = spelling_owner.get(hid)
                if owner is not None and owner != mi:
                    errors.append(f"{tw}.models[{mi}]: host_id {hid!r} collides with the exact spelling of models[{owner}] in the same tool")
                else:
                    spelling_owner.setdefault(hid, mi)
    if null_routes > 1:
        errors.append("host has multiple null route objects")
    if no_binding_routes > 1:
        errors.append("host has multiple route objects whose route_in_binding is false")
    if host.get("source") == "pm-transcribed" and price_copied(host):
        errors.append(PRICE_COPIED)
    return errors


PRICE_COPIED = ("host: every stated tier equals price; tier is never derived from price, so leave tiers null "
                "unless the host or user states them")


def price_copied(host):
    """Tier is never inferred from price. True when at least two entries carry a tier and every
    priced or tiered entry (session included) has tier == price. Fails for `pm-transcribed`, warns otherwise."""
    entries = [host.get("session") or {}] + [m for r in host.get("routes") or [] if isinstance(r, dict)
                                             for t in r.get("tools") or [] if isinstance(t, dict)
                                             for m in t.get("models") or [] if isinstance(m, dict)]
    stated = [e for e in entries if isinstance(e, dict) and (e.get("price") is not None or e.get("tier") is not None)]
    tiered = [e for e in stated if e.get("tier") is not None]
    return len(tiered) >= 2 and all(e.get("tier") == e.get("price") for e in stated)


def host_warnings(host):
    """manifest-check warnings for legal but suspicious authoring."""
    warnings = []
    if host.get("source") != "pm-transcribed" and price_copied(host):
        warnings.append(PRICE_COPIED + "; kept because the host or user stated these tiers")
    for r in host.get("routes") or []:
        for t in r.get("tools") or []:
            for name in ("tool", "channel"):
                if name in (t.get("payload_fields") or {}):
                    warnings.append(f"route {r.get('id')} tool {t.get('call')}: payload_fields.{name} is mapped; the call itself "
                                    "names the tool, so keep it only if the tool documents such a parameter")
    return warnings


def routeless_host(host):
    routes = host.get("routes") or []
    return not routes or (len(routes) == 1 and routes[0].get("id") is None)


def iter_placements(host):
    out = []
    for ri, route in enumerate(host.get("routes") or []):
        for ti, tool in enumerate(route.get("tools") or []):
            for mi, model in enumerate(tool.get("models") or []):
                ranks = dict(CANONICAL_EFFORT_RANKS)
                ranks.update(tool.get("effort_ranks") or {})
                ranks.update(model.get("effort_ranks") or {})
                out.append({
                    "route_index": ri,
                    "route": route.get("id"),
                    "route_label": route.get("label"),
                    "route_status": route.get("status"),
                    "route_status_reason": route.get("status_reason"),
                    "route_complete": route.get("complete"),
                    "omitted_count": route.get("omitted_count"),
                    "route_in_binding": route.get("route_in_binding"),
                    "tool_index": ti,
                    "tool": tool.get("call"),
                    "channel": tool.get("channel"),
                    "takes_model": tool.get("takes_model"),
                    "tool_effort_option": tool.get("effort_option"),
                    "payload_fields": copy.deepcopy(tool.get("payload_fields")),
                    "model_index": mi,
                    "model": model.get("id"),
                    "host_id": model.get("host_id"),
                    "label": model.get("label"),
                    "maker": model.get("maker"),
                    "model_key": model.get("model_key"),
                    "price": model.get("price"),
                    "tier": model.get("tier"),
                    "status": model.get("status"),
                    "status_reason": model.get("status_reason"),
                    "effort_option": model.get("effort_option") or tool.get("effort_option"),
                    "effort_ranks": ranks,
                    "effort_values": list(model.get("effort_values") or []),
                    "default_effort": model.get("default_effort"),
                })
    return out


def validate_state(state, host=None):
    errors = []
    if not isinstance(state, dict):
        return ["state must be a JSON object"]
    if state.get("schema") != STATE_SCHEMA:
        errors.append(f"state schema must be {STATE_SCHEMA!r}")
    allowed_root = {"schema", "user_lines", "unmatched", "constraints", "pools", "staffing", "redispatches"}
    for key in sorted(set(state) - allowed_root):
        errors.append(f"state.{key} is unsupported in v1")
    for name in ("user_lines", "unmatched", "constraints", "pools", "staffing", "redispatches"):
        if not isinstance(state.get(name), list):
            errors.append(f"state.{name} must be an array")

    for i, line in enumerate(state.get("user_lines") or []):
        if not isinstance(line, dict) or not is_str(line.get("raw")):
            errors.append(f"user_lines[{i}] must contain raw string")
            continue
        reject_unknown(line, {"raw", "kind", "strength"}, f"user_lines[{i}]", errors)
        if line.get("kind") not in USER_LINE_KINDS:
            errors.append(f"user_lines[{i}].kind is invalid")
        if line.get("strength") not in USER_LINE_STRENGTHS:
            errors.append(f"user_lines[{i}].strength is invalid")

    unmatched_names = set()
    for i, item in enumerate(state.get("unmatched") or []):
        if not isinstance(item, dict) or not is_str(item.get("name")) or not item.get("name"):
            errors.append(f"unmatched[{i}] must contain a non-empty name")
            continue
        reject_unknown(item, {"name", "reported", "note"}, f"unmatched[{i}]", errors)
        if item["name"] in unmatched_names:
            errors.append(f"unmatched[{i}] duplicates name {item['name']!r}")
        unmatched_names.add(item["name"])
        if not isinstance(item.get("reported"), bool):
            errors.append(f"unmatched[{i}].reported must be boolean")
        if not opt_str(item.get("note")):
            errors.append(f"unmatched[{i}].note must be a string or null")

    for i, item in enumerate(state.get("constraints") or []):
        if not isinstance(item, dict):
            errors.append(f"constraints[{i}] must be an object")
            continue
        typ = item.get("type")
        allowed_constraint_keys = {
            "exclude_route": {"type", "route"},
            "allow_only_routes": {"type", "routes"},
            "exclude_maker": {"type", "maker"},
            "allow_delegation": {"type", "value"},
        }.get(typ, {"type"})
        reject_unknown(item, allowed_constraint_keys, f"constraints[{i}]", errors)
        if typ == "exclude_route":
            if not opt_str(item.get("route")):
                errors.append(f"constraints[{i}].route must be a string or null")
        elif typ == "allow_only_routes":
            if not isinstance(item.get("routes"), list) or not all(is_str(r) or r is None for r in item.get("routes", [])):
                errors.append(f"constraints[{i}].routes must be an array of strings/null")
        elif typ == "exclude_maker":
            if not is_str(item.get("maker")) or not item.get("maker"):
                errors.append(f"constraints[{i}].maker must be a non-empty string")
        elif typ == "allow_delegation":
            if not isinstance(item.get("value"), bool):
                errors.append(f"constraints[{i}].value must be boolean")
        else:
            errors.append(f"constraints[{i}].type is unsupported")

    pool_scopes = {}
    for i, item in enumerate(state.get("pools") or []):
        where = f"pools[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be an object")
            continue
        if not opt_str(item.get("route")) or not opt_str(item.get("maker")) or not opt_str(item.get("model_key")):
            errors.append(f"{where}: route, maker and model_key must be strings or null")
        allowed_pool_keys = {"route", "maker", "model_key", "state", "source", "session_only", "note"}
        for key in sorted(set(item) - allowed_pool_keys):
            errors.append(f"{where}.{key} is unsupported in v1 route-local pool state")
        if item.get("maker") is not None and item.get("model_key") is not None:
            errors.append(f"{where}: maker and model_key cannot both be non-null")
        if item.get("state") not in POOL_STATES:
            errors.append(f"{where}.state must be tight, normal, loose, or out")
        if item.get("source") not in {"user", "quota_rejection"}:
            errors.append(f"{where}.source must be user or quota_rejection")
        if not isinstance(item.get("session_only"), bool):
            errors.append(f"{where}.session_only must be boolean")
        if not opt_str(item.get("note")):
            errors.append(f"{where}.note must be a string or null")
        scope = (item.get("route"), item.get("maker"), item.get("model_key"), item.get("session_only"))
        prior = pool_scopes.get(scope)
        if prior is not None and prior != item.get("state"):
            errors.append(f"{where}: conflicting equal-specificity pool entries")
        pool_scopes[scope] = item.get("state")

    for i, item in enumerate(state.get("staffing") or []):
        where = f"staffing[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be an object")
            continue
        reject_unknown(item, {"task", "role", "raw_model", "model_key", "route", "effort", "channel", "route_explicit"}, where, errors)
        if not opt_str(item.get("task")):
            errors.append(f"{where}.task must be a string or null")
        if item.get("role") not in ROLES:
            errors.append(f"{where}.role must be executor or reviewer")
        for key in ("raw_model", "model_key", "route", "effort", "channel"):
            if not opt_str(item.get(key)):
                errors.append(f"{where}.{key} must be a string or null")
        if not isinstance(item.get("route_explicit"), bool):
            errors.append(f"{where}.route_explicit must be boolean")
        if item.get("route") is not None and item.get("route_explicit") is not True:
            errors.append(f"{where}.route may be non-null only when route_explicit is true")
        if item.get("channel") == "session" and item.get("role") == "reviewer":
            errors.append(f"{where}: channel session is invalid for a reviewer")

    redispatch_scopes = set()
    for i, item in enumerate(state.get("redispatches") or []):
        where = f"redispatches[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be an object")
            continue
        reject_unknown(item, {"task", "role", "model_key", "effort", "count", "session_only", "last_sequence"}, where, errors)
        if not is_str(item.get("task")) or not item.get("task"):
            errors.append(f"{where}.task must be a non-empty string")
        if item.get("role") not in ROLES:
            errors.append(f"{where}.role must be executor or reviewer")
        if not is_str(item.get("model_key")) or not item.get("model_key"):
            errors.append(f"{where}.model_key must be a non-null string")
        if not is_str(item.get("effort")) or not item.get("effort"):
            errors.append(f"{where}.effort must be a non-empty string")
        if not is_int(item.get("count")) or item.get("count") < 0:
            errors.append(f"{where}.count must be a non-negative integer")
        if not isinstance(item.get("session_only"), bool):
            errors.append(f"{where}.session_only must be boolean")
        if not is_int(item.get("last_sequence")) or item.get("last_sequence") <= 0:
            errors.append(f"{where}.last_sequence must be a positive integer")
        scope = (item.get("task"), item.get("role"), item.get("model_key"), item.get("effort"))
        if scope in redispatch_scopes:
            errors.append(f"{where}: duplicate redispatch identity")
        redispatch_scopes.add(scope)

    if host is not None:
        valid_routes = {r.get("id") for r in host.get("routes") or []}
        null_route_valid = None in valid_routes or not (host.get("routes") or [])
        for i, item in enumerate(state.get("pools") or []):
            route = item.get("route") if isinstance(item, dict) else None
            if route is None:
                if not null_route_valid:
                    errors.append(f"pools[{i}].route:null is invalid on a route-named host")
            elif route not in valid_routes:
                errors.append(f"pools[{i}].route {route!r} is not in the host manifest")
    return errors


def dedupe_dicts(items):
    out = []
    seen = set()
    for item in items:
        key = canonical_json(item)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def effective_pool_entries(state):
    exact = dedupe_dicts(state.get("pools") or [])
    by_scope = {}
    for item in exact:
        scope = (item.get("route"), item.get("maker"), item.get("model_key"))
        prior = by_scope.get(scope)
        if prior is None or (item.get("session_only") and not prior.get("session_only")):
            by_scope[scope] = item
    return by_scope


def pool_state(state, route, maker, model_key):
    pools = effective_pool_entries(state)
    if model_key is not None:
        item = pools.get((route, None, model_key))
        if item:
            return item.get("state")
    if maker is not None:
        item = pools.get((route, maker, None))
        if item:
            return item.get("state")
    item = pools.get((route, None, None))
    return item.get("state") if item else "unstated"


def constraints(state):
    return state.get("constraints") or []


def delegation_allowed(state):
    return not any(c.get("type") == "allow_delegation" and c.get("value") is False for c in constraints(state))


def hard_allows(route, maker, state, delegated=True):
    for c in constraints(state):
        typ = c.get("type")
        if typ == "exclude_route" and c.get("route") == route:
            return False
        if typ == "allow_only_routes" and route not in (c.get("routes") or []):
            return False
        if typ == "exclude_maker" and (maker is None or maker == c.get("maker")):
            return False
        if typ == "allow_delegation" and delegated and c.get("value") is False:
            return False
    return True


def channel_index(channels, channel):
    try:
        return channels.index(channel)
    except ValueError:
        return len(channels)


def effort_values(placement):
    return placement.get("effort_values") or []


def select_effort(placement, target, explicit=False):
    values = effort_values(placement)
    if not values:
        if explicit and target != "n/a":
            return None
        return "n/a"
    if explicit:
        return target if target in values else None
    if target in values:
        return target
    ranks = placement.get("effort_ranks") or {}
    target_rank = ranks.get(target)
    if target_rank is None:
        return None
    ranked = []
    for value in values:
        rank = ranks.get(value)
        if rank is None:
            continue
        if value in {"none", "off"}:
            continue
        ranked.append((abs(rank - target_rank), rank, value))
    if not ranked:
        return None
    ranked.sort(key=lambda x: (x[0], x[1], x[2]))
    return ranked[0][2]


def adequate(model_key, tier, spec):
    overrides = spec.get("adequacy_overrides") or {}
    if model_key is not None and model_key in (overrides.get("exclude_model_keys") or []):
        return False
    if model_key is not None and model_key in (overrides.get("include_model_keys") or []):
        return True
    return tier is not None and spec.get("minimum_tier") is not None and tier >= spec.get("minimum_tier")


def note_shape_errors(note, where):
    if not is_str(note) or not note.strip() or (note.strip().startswith("<") and note.strip().endswith(">")):
        return [f"{where}.note must state the reason in words"]
    if any(ord(c) < 32 or ord(c) == 127 for c in note):
        return [f"{where}.note must be one line with no control character"]
    return []


def session_reason_errors(reason, where, bases=None):
    if not isinstance(reason, dict):
        return [f"{where} must be an object with basis and note"]
    errors = []
    reject_unknown(reason, {"basis", "note"}, where, errors)
    allowed = bases or sorted(SESSION_REASON_BASES)
    if reason.get("basis") not in allowed:
        errors.append(f"{where}.basis must be {' or '.join(allowed)}; pool or quota state is never the reason")
    return errors + note_shape_errors(reason.get("note"), where)


def validate_role_spec(spec, name, required_key=True):
    errors = []
    if not isinstance(spec, dict):
        return [f"request.{name} must be an object"]
    reject_unknown(spec, {"required", "minimum_tier", "effort", "channels", "session_fit", "work_larger_than_brief", "adequacy_overrides",
                          "objections", "executor_context", "reason", "session_reason"}, f"request.{name}", errors)
    if required_key and not isinstance(spec.get("required"), bool):
        errors.append(f"request.{name}.required must be boolean")
    if spec.get("minimum_tier") is not None and (not is_int(spec.get("minimum_tier")) or spec.get("minimum_tier") < 0):
        errors.append(f"request.{name}.minimum_tier must be a non-negative integer or null")
    if not opt_str(spec.get("effort")):
        errors.append(f"request.{name}.effort must be a string or null")
    if not opt_str(spec.get("reason")):
        errors.append(f"request.{name}.reason must be a string or null")
    if not isinstance(spec.get("channels"), list) or not all(is_str(c) and CHANNEL_RE.fullmatch(c) or c == "session" for c in spec.get("channels", [])):
        errors.append(f"request.{name}.channels must be an array of channel strings")
    if name == "reviewer" and "session" in (spec.get("channels") or []):
        errors.append("request.reviewer.channels cannot include session")
    overrides = spec.get("adequacy_overrides")
    if overrides is not None:
        if not isinstance(overrides, dict):
            errors.append(f"request.{name}.adequacy_overrides must be an object")
        else:
            reject_unknown(overrides, {"include_model_keys", "exclude_model_keys"}, f"request.{name}.adequacy_overrides", errors)
            for key in ("include_model_keys", "exclude_model_keys"):
                if not isinstance(overrides.get(key), list) or not all(is_str(x) for x in overrides.get(key, [])):
                    errors.append(f"request.{name}.adequacy_overrides.{key} must be an array of strings")
    objections = spec.get("objections", [])
    if not isinstance(objections, list):
        errors.append(f"request.{name}.objections must be an array")
        objections = []
    for i, item in enumerate(objections):
        where = f"request.{name}.objections[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be an object")
            continue
        reject_unknown(item, {"model_key", "channel", "basis", "note"}, where, errors)
        targets = [item.get(k) for k in ("model_key", "channel")]
        if sum(t is not None for t in targets) != 1 or not all(t is None or (is_str(t) and t) for t in targets):
            errors.append(f"{where} must name exactly one non-empty model_key or channel")
        if item.get("basis") in POOL_BASES:
            errors.append(f"{where}.basis: pool or quota state cannot justify an adequacy or channel exclusion; pools rank only after price")
        elif item.get("basis") not in OBJECTION_BASES:
            errors.append(f"{where}.basis must be capability or context")
        errors.extend(note_shape_errors(item.get("note"), where))
    if spec.get("session_reason") is not None:
        errors.extend(session_reason_errors(spec.get("session_reason"), f"request.{name}.session_reason"))
    return errors


def validate_request(request):
    errors = []
    if not isinstance(request, dict):
        return ["request must be a JSON object"]
    if request.get("schema") != REQUEST_SCHEMA:
        errors.append(f"request schema must be {REQUEST_SCHEMA!r}")
    if request.get("operation") not in {"staff", "quota_rejection", "resume", "state_update"}:
        errors.append("request.operation must be staff, quota_rejection, resume, or state_update")
    op_for_keys = request.get("operation")
    allowed_request_keys = {
        "staff": {"schema", "operation", "sequence", "task", "task_kind", "executor", "reviewer"},
        "quota_rejection": {"schema", "operation", "sequence", "task", "role", "ready_for_review", "prior_decision", "rejection"},
        "resume": {"schema", "operation", "sequence"},
        "state_update": {"schema", "operation", "sequence", "append_user_lines", "set_constraints", "upsert_pools", "clear_user_pool_scopes", "set_staffing", "upsert_unmatched", "mark_unmatched_reported"},
    }.get(op_for_keys, {"schema", "operation", "sequence"})
    reject_unknown(request, allowed_request_keys, "request", errors)
    seq = request.get("sequence")
    if not is_int(seq) or seq <= 0:
        errors.append("request.sequence must be a positive integer")
    op = request.get("operation")
    if op == "staff":
        if not is_str(request.get("task")) or not request.get("task"):
            errors.append("staff.task must be a non-empty string")
        if not opt_str(request.get("task_kind")):
            errors.append("staff.task_kind must be a string or null")
        executor = request.get("executor")
        reviewer = request.get("reviewer")
        errors.extend(validate_role_spec(executor, "executor"))
        errors.extend(validate_role_spec(reviewer, "reviewer"))
        if isinstance(executor, dict) and isinstance(reviewer, dict) and not executor.get("required") and not reviewer.get("required"):
            errors.append("staff requires executor.required or reviewer.required")
        if isinstance(executor, dict) and "session" in (executor.get("channels") or []) and not isinstance(executor.get("session_fit"), bool):
            errors.append("staff.executor.session_fit must be boolean when session is allowed")
        if isinstance(executor, dict) and executor.get("required") and not isinstance(executor.get("work_larger_than_brief"), bool):
            errors.append("staff.executor.work_larger_than_brief must be boolean when executor is required")
        if isinstance(reviewer, dict) and reviewer.get("required") and not (isinstance(executor, dict) and executor.get("required")):
            ctx = reviewer.get("executor_context")
            if not isinstance(ctx, dict):
                errors.append("reviewer-only staff requires reviewer.executor_context object")
            else:
                reject_unknown(ctx, {"model_key", "singleton", "maker", "route", "channel"}, "reviewer.executor_context", errors)
                if not opt_str(ctx.get("model_key")) or not opt_str(ctx.get("maker")) or not opt_str(ctx.get("route")) or not is_str(ctx.get("channel")) or not ctx.get("channel"):
                    errors.append("reviewer.executor_context has invalid model_key/maker/route/channel")
                singleton = ctx.get("singleton")
                if ctx.get("model_key") is not None and singleton is not None:
                    errors.append("reviewer.executor_context.singleton must be null when model_key is non-null")
                if ctx.get("model_key") is None and singleton is None:
                    errors.append("reviewer.executor_context requires model_key or singleton placement identity")
                if singleton is not None:
                    if not isinstance(singleton, dict):
                        errors.append("reviewer.executor_context.singleton must be an object or null")
                    else:
                        reject_unknown(singleton, {"route", "tool", "model"}, "reviewer.executor_context.singleton", errors)
                        if not opt_str(singleton.get("route")) or not opt_str(singleton.get("tool")) or not opt_str(singleton.get("model")):
                            errors.append("reviewer.executor_context.singleton route/tool/model must be strings or null")
                        if not singleton.get("model"):
                            errors.append("reviewer.executor_context.singleton requires a non-empty model")
    elif op == "quota_rejection":
        if not is_str(request.get("task")) or not request.get("task"):
            errors.append("quota_rejection.task must be a non-empty string")
        if request.get("role") not in ROLES:
            errors.append("quota_rejection.role must be executor or reviewer")
        ready = request.get("ready_for_review")
        if request.get("role") == "reviewer" and not isinstance(ready, bool):
            errors.append("quota_rejection.ready_for_review must be boolean for reviewer")
        if request.get("role") == "executor" and ready is not None:
            errors.append("quota_rejection.ready_for_review must be null for production roles")
        if not is_str(request.get("prior_decision")) or not request.get("prior_decision"):
            errors.append("quota_rejection.prior_decision must be a path string")
        rejection = request.get("rejection")
        if not isinstance(rejection, dict):
            errors.append("quota_rejection.rejection must be an object")
        else:
            reject_unknown(rejection, {"route", "maker", "model_key", "raw_message"}, "quota_rejection.rejection", errors)
            for key in ("route", "maker", "model_key"):
                if not opt_str(rejection.get(key)):
                    errors.append(f"quota_rejection.rejection.{key} must be a string or null")
            if rejection.get("maker") is not None and rejection.get("model_key") is not None:
                errors.append("quota_rejection.rejection cannot name both maker and model_key")
            if not is_str(rejection.get("raw_message")):
                errors.append("quota_rejection.rejection.raw_message must be a string")
    elif op == "state_update":
        mutation_present = False
        for key in ("append_user_lines", "upsert_pools", "clear_user_pool_scopes", "upsert_unmatched", "mark_unmatched_reported"):
            value = request.get(key)
            if value is not None and not isinstance(value, list):
                errors.append(f"state_update.{key} must be an array or null")
            if value:
                mutation_present = True
        for key in ("set_constraints", "set_staffing"):
            value = request.get(key)
            if value is not None and not isinstance(value, list):
                errors.append(f"state_update.{key} must be an array or null")
            if value is not None:
                mutation_present = True
        if not mutation_present:
            errors.append("state_update requires at least one mutation")
        if (request.get("upsert_pools") or request.get("clear_user_pool_scopes") or request.get("upsert_unmatched")) and not request.get("append_user_lines"):
            errors.append("state_update pool changes need the user line that states them: append it in append_user_lines "
                          "(pool scopes are user facts and the staffing-scope block quotes the line)")
        for i, item in enumerate(request.get("append_user_lines") or []):
            where = f"state_update.append_user_lines[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{where} must be an object")
                continue
            reject_unknown(item, {"raw", "kind", "strength"}, where, errors)
            if not is_str(item.get("raw")):
                errors.append(f"{where}.raw must be a string")
            if item.get("kind") not in USER_LINE_KINDS:
                errors.append(f"{where}.kind is invalid")
            if item.get("strength") not in USER_LINE_STRENGTHS:
                errors.append(f"{where}.strength is invalid")
        for i, item in enumerate(request.get("upsert_unmatched") or []):
            where = f"state_update.upsert_unmatched[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{where} must be an object")
                continue
            reject_unknown(item, {"name", "note"}, where, errors)
            if not is_str(item.get("name")) or not item.get("name"):
                errors.append(f"{where}.name must be a non-empty string")
            if not opt_str(item.get("note")):
                errors.append(f"{where}.note must be a string or null")
        for i, name in enumerate(request.get("mark_unmatched_reported") or []):
            if not is_str(name) or not name:
                errors.append(f"state_update.mark_unmatched_reported[{i}] must be a non-empty string")
        clear_scopes = set()
        for i, item in enumerate(request.get("clear_user_pool_scopes") or []):
            where = f"state_update.clear_user_pool_scopes[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{where} must be an object")
                continue
            for key in sorted(set(item) - {"route", "maker", "model_key"}):
                errors.append(f"{where}.{key} is unsupported in v1")
            if not opt_str(item.get("route")) or not opt_str(item.get("maker")) or not opt_str(item.get("model_key")):
                errors.append(f"{where}: route, maker and model_key must be strings or null")
            if item.get("maker") is not None and item.get("model_key") is not None:
                errors.append(f"{where} cannot name both maker and model_key")
            clear_scopes.add((item.get("route"), item.get("maker"), item.get("model_key")))
        upsert_scopes = {}
        for i, item in enumerate(request.get("upsert_pools") or []):
            if not isinstance(item, dict):
                errors.append(f"state_update.upsert_pools[{i}] must be an object")
                continue
            for key in sorted(set(item) - {"route", "maker", "model_key", "state", "note"}):
                errors.append(f"state_update.upsert_pools[{i}].{key} is unsupported in v1")
            if not opt_str(item.get("route")) or not opt_str(item.get("maker")) or not opt_str(item.get("model_key")):
                errors.append(f"state_update.upsert_pools[{i}]: route, maker and model_key must be strings or null")
            if not opt_str(item.get("note")):
                errors.append(f"state_update.upsert_pools[{i}].note must be a string or null")
            if item.get("maker") is not None and item.get("model_key") is not None:
                errors.append(f"state_update.upsert_pools[{i}] cannot name both maker and model_key")
            if item.get("state") not in POOL_STATES:
                errors.append(f"state_update.upsert_pools[{i}].state is invalid")
            scope = (item.get("route"), item.get("maker"), item.get("model_key"))
            encoded = canonical_json({k: item.get(k) for k in ("route", "maker", "model_key", "state", "note")})
            if scope in upsert_scopes and upsert_scopes[scope] != encoded:
                errors.append(f"state_update.upsert_pools[{i}] conflicts with another upsert at the same scope")
            upsert_scopes[scope] = encoded
            if scope in clear_scopes:
                errors.append(f"state_update.upsert_pools[{i}] is also cleared in the same request")
    return errors


def empty_state():
    return {
        "schema": STATE_SCHEMA,
        "user_lines": [],
        "unmatched": [],
        "constraints": [],
        "pools": [],
        "staffing": [],
        "redispatches": [],
    }


def applicable_staffing(state, task, role):
    matches = []
    seen = set()
    for item in state.get("staffing") or []:
        if item.get("role") == role and item.get("task") in (None, task):
            key = canonical_json(item)
            if key not in seen:
                seen.add(key)
                matches.append(item)
    return matches


def placement_hard_available(p, state):
    if p["route_status"] != "available" or p["status"] != "available":
        return False
    if not delegation_allowed(state):
        return False
    return hard_allows(p["route"], p["maker"], state, delegated=True)


def prepare_candidates(host, state, spec, role, explicit=None, exact_effort=False, admit_unknown_tier=False):
    channels = list(spec.get("channels") or [])
    if explicit and explicit.get("channel"):
        channels = [explicit.get("channel")]
    target_effort = explicit.get("effort") if explicit and explicit.get("effort") is not None else spec.get("effort")
    explicit_effort = bool(explicit and explicit.get("effort") is not None) or exact_effort
    route_filter = explicit.get("route") if explicit and explicit.get("route_explicit") else None
    out = []
    unknown_material = False
    if delegation_allowed(state):
        for route in host.get("routes") or []:
            if route.get("status") != "available" or route.get("complete") is not False:
                continue
            route_allowed = True
            for constraint in constraints(state):
                if constraint.get("type") == "exclude_route" and constraint.get("route") == route.get("id"):
                    route_allowed = False
                if constraint.get("type") == "allow_only_routes" and route.get("id") not in (constraint.get("routes") or []):
                    route_allowed = False
            channel_possible = any((tool.get("channel") in channels) for tool in route.get("tools") or []) or not (route.get("tools") or [])
            if route_allowed and channel_possible and pool_state(state, route.get("id"), None, None) != "out":
                unknown_material = True
    overrides = spec.get("adequacy_overrides") or {}
    for p in iter_placements(host):
        if route_filter is not None and p["route"] != route_filter:
            continue
        if p["channel"] not in channels:
            continue
        hard_available = placement_hard_available(p, state)
        effective_pool = pool_state(state, p["route"], p["maker"], p["model_key"])
        effort_possible = select_effort(p, target_effort, explicit=explicit_effort) is not None
        key = p.get("model_key")
        excluded_by_key = key is not None and key in (overrides.get("exclude_model_keys") or [])
        included_by_key = key is not None and key in (overrides.get("include_model_keys") or [])
        if hard_available and effective_pool != "out":
            if p["route_complete"] is False:
                unknown_material = True
            if (p["tier"] is None and spec.get("minimum_tier") is not None and effort_possible
                    and not excluded_by_key and not included_by_key):
                unknown_material = True
        if not hard_available:
            continue
        if effective_pool == "out":
            continue
        explicit_model_choice = bool(explicit and (explicit.get("raw_model") is not None or explicit.get("model_key") is not None))
        if not explicit_model_choice and not adequate(p["model_key"], p["tier"], spec):
            # Proposals only (never automatic selection): null-tier entries stay visible, labeled.
            if not (admit_unknown_tier and p["tier"] is None and not excluded_by_key):
                continue
        effort = select_effort(p, target_effort, explicit=explicit_effort)
        if effort is None:
            continue
        q = dict(p)
        q["effort"] = effort
        q["pool"] = pool_state(state, p["route"], p["maker"], p["model_key"])
        q["channel_preference"] = channel_index(channels, p["channel"])
        out.append(q)
    return out, unknown_material


def identity_key(p):
    if p.get("model_key") is not None:
        return ("key", p["model_key"])
    return ("singleton", p["route"], p["tool"], p["model"])


def placement_order_key(p, session_route):
    return (
        POOL_RANK.get(p["pool"], 2),
        p["channel_preference"],
        0 if p["route"] == session_route else 1,
        p["route_index"],
        p["tool_index"],
    )


def group_best_placements(candidates, session_route):
    groups = {}
    for p in candidates:
        groups.setdefault(identity_key(p), []).append(p)
    best = []
    for key, items in groups.items():
        chosen = min(items, key=lambda p: placement_order_key(p, session_route))
        chosen = dict(chosen)
        chosen["identity"] = list(key)
        best.append(chosen)
    return best


def price_key(price):
    return (0, price) if price is not None else (1, 0)


def tier_key(tier):
    return (0, -tier) if tier is not None else (1, 0)


def stable_identity_text(p):
    return p.get("model_key") or f"{p['route']}/{p['tool']}/{p['model']}"


def common_model_key(p, session_route):
    return (
        price_key(p["price"]),
        tier_key(p["tier"]),
        POOL_RANK.get(p["pool"], 2),
        0 if p["route"] == session_route else 1,
        p["route_index"],
        p["tool_index"],
        stable_identity_text(p),
    )


def reviewer_rank(candidate, executor_context):
    cm = candidate.get("maker")
    em = (executor_context or {}).get("maker")
    ck = candidate.get("model_key")
    ek = (executor_context or {}).get("model_key")
    if cm is not None and em is not None and cm != em:
        return 0
    if cm is not None and em is not None and cm == em and ck is not None and ek is not None and ck != ek:
        return 1
    return 2


def reviewer_independence_key(candidate, executor_context):
    """(rank, 0 for a confirmed different model else 1). Ranks 0 and 1 already prove a different model, so the
    sub-key orders only rank 2: both model keys non-null and unequal sorts before the executor's own model or an
    unconfirmed identity (either key null). Unknown maker stays rank 2."""
    rank = reviewer_rank(candidate, executor_context)
    ck = candidate.get("model_key")
    ek = (executor_context or {}).get("model_key")
    return (rank, 0 if rank < 2 or (ck is not None and ek is not None and ck != ek) else 1)


NO_REVIEWER_KEY = (3, 1)  # no adequate reviewer: worse than every real independence key


def reviewer_rank_for_candidate(host, state, reviewer_spec, executor_binding):
    """Best reviewer independence key an adequate reviewer leaves with this executor (the executor tie-break)."""
    candidates, _unknown = prepare_candidates(host, state, reviewer_spec, "reviewer")
    return min((reviewer_independence_key(p, executor_binding) for p in candidates), default=NO_REVIEWER_KEY)


def choose_identity(host, state, candidates, role, spec, executor_context=None, include_reviewer_availability=False, reviewer_spec=None):
    session_route = (host.get("session") or {}).get("route")
    best = group_best_placements(candidates, session_route)
    if not best:
        return None, []

    def key(p):
        common = common_model_key(p, session_route)
        if role == "reviewer":
            return reviewer_independence_key(p, executor_context) + common
        if include_reviewer_availability and reviewer_spec is not None:
            pseudo = {"maker": p.get("maker"), "model_key": p.get("model_key")}
            rank = reviewer_rank_for_candidate(host, state, reviewer_spec, pseudo)
            return common[:3] + (rank,) + common[3:]
        return common

    ordered = sorted(best, key=key)
    return ordered[0], ordered


def redispatch_count(state, task, role, model_key, effort):
    if model_key is None:
        return 0
    count = 0
    for item in state.get("redispatches") or []:
        if (item.get("task"), item.get("role"), item.get("model_key"), item.get("effort")) == (task, role, model_key, effort):
            count = max(count, item.get("count") or 0)
    return count


def record_redispatch(state, task, role, model_key, effort, sequence):
    """Record the one automatic reroute: update the identity's entry (a schema-valid `count: 0` one may exist)
    or append one, so the identity stays unique. Shared by resolve and validate's recomputation."""
    entry = {"task": task, "role": role, "model_key": model_key, "effort": effort,
             "count": 1, "session_only": True, "last_sequence": sequence}
    items = state.setdefault("redispatches", [])
    for item in items:
        if (item.get("task"), item.get("role"), item.get("model_key"), item.get("effort")) == (task, role, model_key, effort):
            item.update(entry)
            return
    items.append(entry)


def binding_text(route, route_in_binding, model, effort, channel):
    target = f"{route}/{model}" if route_in_binding and route is not None else model
    return f"{target}:{effort} @{channel}"


def binding_from_placement(p, state, task, role, route_origin, effort_origin):
    count = redispatch_count(state, task, role, p.get("model_key"), p["effort"])
    text = binding_text(p["route"], p.get("route_in_binding"), p["model"], p["effort"], p["channel"])
    return {
        "route": p["route"],
        "model": p["model"],
        "effort": p["effort"],
        "channel": p["channel"],
        "tool": p["tool"],
        "maker": p.get("maker"),
        "model_key": p.get("model_key"),
        "singleton": None if p.get("model_key") is not None else {"route": p["route"], "tool": p["tool"], "model": p["model"]},
        "price": p.get("price"),
        "tier": p.get("tier"),
        "pool_state": p.get("pool", "unstated"),
        "route_origin": route_origin,
        "effort_origin": effort_origin,
        "redispatch_count": count,
        "binding": text,
        "session": False,
    }


def session_binding(host, state, task, role, route_origin, effort_origin):
    s = host.get("session") or {}
    pool = pool_state(state, s.get("route"), s.get("maker"), s.get("model_key"))
    count = redispatch_count(state, task, role, s.get("model_key"), s.get("effort"))
    return {
        "route": s.get("route"),
        "model": s.get("model"),
        "effort": s.get("effort"),
        "channel": "session",
        "tool": None,
        "maker": s.get("maker"),
        "model_key": s.get("model_key"),
        "singleton": None if s.get("model_key") is not None else {"route": s.get("route"), "tool": None, "model": s.get("model")},
        "price": s.get("price"),
        "tier": s.get("tier"),
        "pool_state": pool,
        "route_origin": route_origin,
        "effort_origin": effort_origin,
        "redispatch_count": count,
        "binding": binding_text(s.get("route"), s.get("route_in_binding"), s.get("model"), s.get("effort"), "session"),
        "session": True,
    }


def set_nested(obj, path, value):
    cur = obj
    parts = path.split(".")
    for part in parts[:-1]:
        if part not in cur:
            cur[part] = {}
        if not isinstance(cur[part], dict):
            raise InputError(f"payload path collision at {path}")
        cur = cur[part]
    if parts[-1] in cur:
        raise InputError(f"payload path collision at {path}")
    cur[parts[-1]] = value


def payload_for_binding(p, binding):
    logical = {
        "route": binding.get("route"),
        "model": (p or {}).get("host_id") or binding.get("model"),
        "effort": binding.get("effort"),
        "channel": binding.get("channel"),
        "tool": binding.get("tool"),
        "prompt": "<prompt>",
    }
    if binding.get("session"):
        return {"logical": logical, "host": None}
    if p and p.get("takes_model") is False:
        logical["model_implicit"] = True
    fields = p.get("payload_fields") if p else None
    if not fields:
        return {"logical": logical, "host": None}
    host_payload = {}
    for name, path in sorted(fields.items()):
        if name == "model" and p.get("takes_model") is False:
            continue
        if name == "effort" and binding.get("effort") == "n/a":
            continue
        value = logical.get(name)
        actual_path = path.replace("{effort_option}", p.get("effort_option") or "") if name == "effort" else path
        set_nested(host_payload, actual_path, value)
    return {"logical": logical, "host": host_payload}


def result_base(status, reason):
    return {
        "status": status,
        "reason": reason,
        "binding": None,
        "proposals": [],
        "warnings": [],
        "payload": None,
    }


def proposal_binding(p, state, task, role, effort_origin="pm"):
    return binding_from_placement(p, state, task, role, "pm", effort_origin)


def make_proposals(host, state, spec, role, task, exact_effort, executor_context=None, exclude_identity=None,
                   lower=False, focus_model_key=None, focus_maker=None, user_resolved_tier=None,
                   include_reviewer_availability=False, reviewer_spec=None):
    temp_spec = copy.deepcopy(spec)
    temp_spec["effort"] = exact_effort
    temp_spec["minimum_tier"] = 0
    candidates, _unknown = prepare_candidates(host, state, temp_spec, role, exact_effort=True, admit_unknown_tier=True)
    # A PM objection rules a candidate out of proposals too (the focus model stays: a user or prior decision chose it).
    objections = [o for o in spec.get("objections") or [] if isinstance(o, dict)]
    objected_keys = {o.get("model_key") for o in objections if o.get("model_key") is not None}
    objected_channels = {o.get("channel") for o in objections if o.get("channel") is not None}
    candidates = [p for p in candidates if p["channel"] not in objected_channels
                  and (p.get("model_key") not in objected_keys or p.get("model_key") == focus_model_key)]
    included = set((spec.get("adequacy_overrides") or {}).get("include_model_keys") or [])
    session_route = (host.get("session") or {}).get("route")
    grouped = group_best_placements(candidates, session_route)
    known = [p for p in grouped if p.get("tier") is not None]
    unknown = [p for p in grouped if p.get("tier") is None]

    def key(p, independence=False):
        common = common_model_key(p, session_route)
        if role == "reviewer" and independence:
            return reviewer_independence_key(p, executor_context) + common
        if role == "executor" and include_reviewer_availability and reviewer_spec is not None:
            pseudo = {"maker": p.get("maker"), "model_key": p.get("model_key")}
            rank = reviewer_rank_for_candidate(host, state, reviewer_spec, pseudo)
            return common[:3] + (rank,) + common[3:]
        return common

    def ident(p):
        if p.get("same_route_slot"):
            return canonical_json(["placement", p["route"], p["tool"], p["model"]])
        return canonical_json(identity_key(p))

    def null_key(p, independence=False):
        # Under null tiers adequacy is the PM's include list, so included keys rank first.
        return (0 if p.get("model_key") in included else 1,) + key(p, independence)

    # §8 step 9 / §7.6 rule 6 chain; within each group null-tier entries rank after known tiers.
    base_floor = spec.get("minimum_tier") or 0
    proximity_floor = max(base_floor, user_resolved_tier or 0)
    same_model = []
    if focus_model_key is not None:
        # The same model elsewhere: its best allowed placement on each route, in placement order (H4).
        per_route = {}
        for p in sorted((p for p in candidates if p.get("model_key") == focus_model_key),
                        key=lambda p: placement_order_key(p, session_route)):
            per_route.setdefault(p["route"], dict(p, same_route_slot=True))
        same_model = list(per_route.values())
    same_maker = []
    if focus_maker is not None:
        maker_pool = [p for p in grouped if p.get("maker") == focus_maker and (focus_model_key is None or p.get("model_key") != focus_model_key)]
        same_maker = (sorted((p for p in maker_pool if p.get("tier") is not None and p.get("tier") >= proximity_floor), key=lambda p: key(p))
                      + sorted((p for p in maker_pool if p.get("tier") is None), key=lambda p: null_key(p)))
    used = {ident(p) for p in same_model + same_maker} | {canonical_json(identity_key(p)) for p in same_model}
    proximity = sorted(
        (p for p in known if ident(p) not in used and p.get("tier") >= proximity_floor),
        key=lambda p: key(p, independence=True),
    )
    adequate = []
    if not proximity:
        adequate = sorted(
            (p for p in known if ident(p) not in used and base_floor <= p.get("tier") < proximity_floor),
            key=lambda p: key(p, independence=True),
        )
    tier_unknown = sorted((p for p in unknown if ident(p) not in used), key=lambda p: null_key(p, independence=True))
    lower_group = []
    if lower and not proximity and not adequate:
        chosen_tiers = {p.get("tier") for p in same_model + same_maker + proximity + adequate}
        lower_group = sorted(
            (p for p in known
             if ident(p) not in used and p.get("tier") < base_floor and p.get("tier") not in chosen_tiers),
            key=lambda p: key(p, independence=True),
        )
    ordered = same_model + same_maker + proximity + adequate + tier_unknown + lower_group
    lower_ids = {ident(p) for p in lower_group}
    out = []
    seen = set()
    for p in ordered:
        pid = ident(p)
        if pid in seen or (exclude_identity is not None and pid == canonical_json(exclude_identity)):
            continue
        seen.add(pid)
        item = proposal_binding(p, state, task, role)
        if pid in lower_ids:
            item["lower_tier"] = True
        if p.get("tier") is None:
            item["tier_unknown"] = True
        out.append(item)
        if len(out) >= 3:
            break
    return out


def objection_scan(host, state, spec, role, binding, executor_context=None, entry=None):
    """When an automatic delegated selection is costlier than a
    candidate that PM inputs excluded or omitted (adequacy overrides under null tier/minimum, or the channel
    list / session_fit), each such candidate needs a structured non-pool objection. A null-price winner owes
    one for every numeric-price candidate. A known tier below a known minimum_tier is itself the declared
    objection. `entry` is constraint-only user staffing: what it rules out is the user's exclusion, not a
    PM omission. Returns [{"text", "objection", "covered", "pool"}] for every such candidate: `covered` items carry
    the request objection that removed them, the others a skeleton objection."""
    price = binding.get("price")
    if binding.get("session"):
        return []
    objections = [o for o in spec.get("objections") or [] if isinstance(o, dict)]
    entry = entry or {}
    user_channel = entry.get("channel")
    user_route = entry.get("route") if entry.get("route_explicit") else None
    user_effort = entry.get("effort")
    channels = [user_channel] if user_channel else (spec.get("channels") or [])
    target_effort = user_effort if user_effort is not None else spec.get("effort")
    rank = reviewer_independence_key(binding, executor_context) if role == "reviewer" else None

    def cheaper(x):
        return x is not None and (price is None or x < price)

    def bypass(key, tier):
        if adequate(key, tier, spec):
            return None
        if tier is not None and spec.get("minimum_tier") is not None and tier < spec.get("minimum_tier"):
            return "floor"  # the declared tier floor already rules it out
        return "floor" if key is None else "model"  # a null key has no adequacy lever

    def missing_item(text, by_channel, reason, channel, key, pool):
        if not (by_channel or reason == "model"):
            return None
        for o in objections:
            if ((by_channel and channel is not None and o.get("channel") == channel)
                    or (reason == "model" and key is not None and o.get("model_key") == key)):
                return {"text": text, "objection": copy.deepcopy(o), "covered": True, "pool": pool}
        target = {"model_key": key, "channel": None} if reason == "model" else {"model_key": None, "channel": channel}
        return {"text": text, "objection": dict(target, basis="<capability|context>", note="<why>"), "covered": False, "pool": pool}

    missing = []
    for p in iter_placements(host):
        if not cheaper(p.get("price")):
            continue
        if (user_route is not None and p["route"] != user_route) or (user_channel and p["channel"] != user_channel):
            continue  # the user's own restriction excludes it
        pool = pool_state(state, p["route"], p["maker"], p["model_key"])
        if not placement_hard_available(p, state) or pool == "out":
            continue
        effort = select_effort(p, target_effort, explicit=user_effort is not None)
        if effort is None or (rank is not None and reviewer_independence_key(p, executor_context) > rank):
            continue
        reason = bypass(p.get("model_key"), p.get("tier"))
        if reason == "floor":
            continue
        text = binding_text(p["route"], p.get("route_in_binding"), p["model"], effort, p["channel"])
        item = missing_item(f"`{text}` (price {p['price']})", p["channel"] not in channels, reason, p["channel"], p.get("model_key"), pool)
        if item:
            missing.append(dict(item, label=f"`{text}`", key=p.get("model_key"), price=p["price"], tier=p.get("tier")))
    s = host.get("session") or {}
    user_excludes_session = ((user_channel and user_channel != "session") or (user_route is not None and user_route != s.get("route"))
                             or (user_effort is not None and user_effort != s.get("effort")))
    if role == "executor" and cheaper(s.get("price")) and session_hard_allowed(host, state) and not user_excludes_session:
        session_pool = pool_state(state, s.get("route"), s.get("maker"), s.get("model_key"))
        session_out = session_pool == "out"
        reason = bypass(s.get("model_key"), s.get("tier"))
        if not (spec.get("work_larger_than_brief") and session_out) and reason != "floor":
            removed = "session" not in channels or spec.get("session_fit") is not True
            text = binding_text(s.get("route"), s.get("route_in_binding"), s.get("model"), s.get("effort"), "session")
            item = missing_item(f"session `{text}` (price {s['price']})", removed, reason, "session", s.get("model_key"), session_pool)
            if item:
                missing.append(dict(item, label=f"session `{text}`", key=s.get("model_key"), price=s["price"], tier=s.get("tier")))
    return missing


def objection_errors(host, state, spec, role, binding, executor_context=None, entry=None):
    """Uncovered candidates only; any one of them fails the selection."""
    return [m for m in objection_scan(host, state, spec, role, binding, executor_context, entry) if not m["covered"]]


def objection_label(o):
    target = f"model:{o.get('model_key')}" if o.get("model_key") is not None else f"channel:{o.get('channel')}"
    return f"{target}={o.get('basis')} ({o.get('note')})"


def objection_note_errors(host, request):
    """Notes render inside the exempt decision-summary block, so each must pass the prose scans and name no
    binding at all (design §10: nothing binding-like enters a generated block unvalidated)."""
    errors = []
    for role in ("executor", "reviewer"):
        spec = request.get(role) if isinstance(request, dict) else None
        objections = spec.get("objections") if isinstance(spec, dict) else None
        notes = [(f"request.{role}.objections[{i}].note", item.get("note") if isinstance(item, dict) else None)
                 for i, item in enumerate(objections if isinstance(objections, list) else [])]
        reason = spec.get("session_reason") if isinstance(spec, dict) else None
        if isinstance(reason, dict):
            notes.append((f"request.{role}.session_reason.note", reason.get("note")))
        for where, note in notes:
            if not is_str(note):
                continue
            found = []
            if any(ord(c) < 32 or ord(c) == 127 for c in note):
                found.append("control character")
            if BINDING_RE.search(note):
                found.append("names a binding-like form; write the reason in plain words")
            found += scan_binding_like(host, note) + scan_channelless(host, note) + scan_embedded_options(host, note) + scan_drift(host, note)
            found += banned_capability_errors(host, note)
            errors.extend(f"{where}: {e}" for e in found)
    return errors


def objection_message(role, binding, missing):
    if binding.get("price") is None:
        lead = f"{role} `{binding['binding']}` has unknown price, so every priced candidate the request excluded or omitted"
    else:
        lead = f"{role} `{binding['binding']}` (price {binding['price']}) is costlier than candidates the request excluded or omitted"
    return (f"{lead} without a structured non-pool objection: {', '.join(m['text'] for m in missing)}; include them, or add "
            f"{role}.objections entries naming model_key or channel with basis capability or context (pool/quota state is "
            "never an adequacy reason)")


def objection_skeleton(role, missing):
    entries = []
    for m in missing:
        if m["objection"] not in entries:
            entries.append(m["objection"])
    return (f"{role}.objections skeleton (set each basis to capability or context and write each note; pool/quota is never a basis):\n"
            + json.dumps({"objections": entries}, ensure_ascii=False))


def staff_objection_scan(host, state, request, roles, contexts):
    """(role, binding, objection_scan items) for each automatic OK delegated staff selection."""
    out = []
    for role in ("executor", "reviewer"):
        result = roles.get(role)
        if not result or result.get("status") != "OK" or not result.get("binding"):
            continue
        entries = applicable_staffing(state, request.get("task"), role)
        if any(e.get("raw_model") is not None or e.get("model_key") is not None for e in entries):
            continue  # a user-named model replaces the PM's adequacy and channel judgment
        executor_context = (contexts.get(role) or {}).get("executor_context") if role == "reviewer" else None
        out.append((role, result["binding"], objection_scan(host, state, request.get(role) or {}, role, result["binding"],
                                                            executor_context, entries[0] if entries else None)))
    return out


def staff_disclosures(host, state, request, roles, contexts):
    """Each cheaper candidate a request objection removed from an OK staff selection (G3: the user sees it)."""
    return [{"role": role, "candidate": m["text"], "pool": m["pool"], "objection": m["objection"]}
            for role, _binding, items in staff_objection_scan(host, state, request, roles, contexts)
            for m in items if m["covered"]]


INDEPENDENCE_TEXT = {  # closed (case, models) set of a rank-2 reviewer; reviewer_rank fixes which pairs occur
    ("maker-unknown", "differ"): "maker independence unknown (no maker stated on at least one side); models differ",
    ("maker-unknown", "same"): "maker independence unknown (no maker stated on at least one side); same model, so blind spots are shared",
    ("maker-unknown", "unconfirmed"): "maker independence unknown (no maker stated on at least one side); model identity unconfirmed (no model key on at least one side)",
    ("same-maker-same-model", "same"): "same maker and same model: fresh context only, so blind spots are shared",
    ("same-maker-model-unconfirmed", "unconfirmed"): "same maker; model identity unconfirmed (no model key on at least one side), so no model independence is shown",
}


def independence_disclosure(roles, contexts):
    """R4-1 (design §7.4, item 7): an OK reviewer in independence rank 2 carries the shared-blind-spot or unknown-maker
    limitation, so the user is told. Uses the executor context the rank used; a null maker is unknown, never another
    maker. Ranks 0 and 1 return None."""
    result = roles.get("reviewer")
    binding = result.get("binding") if isinstance(result, dict) and result.get("status") == "OK" else None
    context = contexts.get("reviewer") if isinstance(contexts, dict) else None
    executor = context.get("executor_context") if isinstance(context, dict) else None
    executor = executor if isinstance(executor, dict) else {}
    if not isinstance(binding, dict) or reviewer_rank(binding, executor) < 2:
        return None
    ck, ek = binding.get("model_key"), executor.get("model_key")
    models = "unconfirmed" if ck is None or ek is None else "same" if ck == ek else "differ"
    if binding.get("maker") is None or executor.get("maker") is None:
        case = "maker-unknown"
    else:
        case = "same-maker-same-model" if models == "same" else "same-maker-model-unconfirmed"
    singleton = executor.get("singleton") if isinstance(executor.get("singleton"), dict) else {}
    identity = ek if ek is not None else "/".join("null" if singleton.get(k) is None else str(singleton[k]) for k in ("route", "tool", "model"))
    return {"reviewer": binding.get("binding"), "executor": identity, "case": case, "models": models}


def pool_preference_items(host, state, spec, binding, items):
    """An objection whose every removed cheaper candidate sits on a pool strictly tighter
    than the winner W's is pool-aligned, and cannot be told apart from a pool preference for a candidate X whose
    declared tier is not below W's (a null X tier under a known W tier is below; any other null comparison is not
    below). An objection that also removes a candidate on a pool no tighter than W's is spared with everything it
    covers; a spared model-key objection spares its key wherever an item is credited (first match). Exempt: X in the
    lightest price class among usable placements when the role declares no model of that price adequate: a judgment
    against a whole price class, made on every pool alike."""
    s = host.get("session") or {}
    usable = [p for p in iter_placements(host)
              if placement_hard_available(p, state) and pool_state(state, p["route"], p["maker"], p["model_key"]) != "out"]
    usable += [s] if session_hard_allowed(host, state) else []
    lightest = min((p["price"] for p in usable if p.get("price") is not None), default=None)
    class_wide = not any(p.get("price") == lightest and adequate(p.get("model_key"), p.get("tier"), spec)
                         for p in iter_placements(host) + [s])
    w_rank, w_tier = POOL_RANK.get(binding.get("pool_state"), 2), binding.get("tier")
    covered = [m for m in items if m["covered"]]
    neutral = [m["objection"] for m in covered if POOL_RANK.get(m["pool"], 2) <= w_rank]
    neutral_keys = {o["model_key"] for o in neutral if o.get("model_key") is not None}
    out = []
    for m in covered:
        if m["objection"] in neutral or m["key"] in neutral_keys:
            continue
        below = (m["tier"] is None and w_tier is not None) or (None not in (m["tier"], w_tier) and m["tier"] < w_tier)
        if not below and not (m["price"] == lightest and class_wide):
            out.append(m)
    return out


def pool_preference_message(role, binding, m):
    def shown(value):
        return "null" if value is None else value
    return (f"{role} objection {objection_label(m['objection'])} removes cheaper {m['label']} (price {m['price']}, pool "
            f"{m['pool']}, tier {shown(m['tier'])}) while `{binding['binding']}` (price {shown(binding.get('price'))}, pool "
            f"{binding.get('pool_state')}, tier {shown(binding.get('tier'))}) wins: the candidate's pool is tighter and its "
            "declared tier is not below the winner's, so the objection cannot be told apart from a pool preference "
            "; drop the objection and let the candidate compete (include its model key or restore its "
            "channel), or hold the role and ask the user; a user `staffing:` line naming a model is honoured")


def staff_objection_errors(host, state, request, roles, contexts, skeleton=False):
    errors = []
    for role, binding, items in staff_objection_scan(host, state, request, roles, contexts):
        missing = [m for m in items if not m["covered"]]
        if missing:
            message = objection_message(role, binding, missing)
            errors.append(message + ("\n" + objection_skeleton(role, missing) if skeleton else ""))
        errors.extend(pool_preference_message(role, binding, m)
                      for m in pool_preference_items(host, state, request.get(role) or {}, binding, items))
    return errors


def session_audit(host, state, request, roles):
    """An automatic executor kept in the session on a `tight` or `out` session pool needs a stated reason
    and is disclosed with the session effort the binding really uses. Two cases reach it: small work (design §7.3
    rule 3), and work the request's channel list keeps in the session while, with every host delegate channel
    allowed, the same request would go to a delegate."""
    result = roles.get("executor") or {}
    binding = result.get("binding") or {}
    spec = request.get("executor") or {}
    if not (result.get("status") == "OK" and binding.get("session") and binding.get("pool_state") in {"tight", "out"}):
        return None
    entries = applicable_staffing(state, request.get("task"), "executor")
    if any(e.get("raw_model") is not None or e.get("model_key") is not None or e.get("channel") == "session" for e in entries):
        return None  # the user chose the session
    delegate = None
    if spec.get("work_larger_than_brief") is not False:
        channels = list(spec.get("channels") or [])
        wide = dict(spec, channels=channels + sorted({p["channel"] for p in iter_placements(host)} - set(channels)))
        if wide["channels"] == channels:
            return None
        wide_result, _explicit = select_role(host, state, wide, "executor", request.get("task"), None, request.get("reviewer") or {})
        delegate = (wide_result.get("binding") or {}) if wide_result.get("status") == "OK" else {}
        if not delegate or delegate.get("session"):
            return None  # the channel list changes nothing
    requested, session_effort = spec.get("effort"), binding.get("effort")
    ranks = dict(CANONICAL_EFFORT_RANKS)
    ranks.update((host.get("session") or {}).get("effort_ranks") or {})
    return {"binding": binding.get("binding"), "pool": binding.get("pool_state"), "reason": copy.deepcopy(spec.get("session_reason")),
            "bases": ["context"] if delegate else ["short-edit", "answer"],
            "delegate": delegate.get("binding") if delegate else None, "delegate_pool": delegate.get("pool_state") if delegate else None,
            "requested_effort": requested, "session_effort": session_effort,
            "effort_above": requested in ranks and session_effort in ranks and ranks[requested] > ranks[session_effort]}


def session_reason_message(audit):
    if audit.get("delegate"):
        return (f"executor keeps work in session `{audit['binding']}` on a {audit['pool']} session pool because the request's "
                f"channels exclude the delegate `{audit['delegate']}` (pool={audit['delegate_pool']}) it would otherwise get; add "
                "executor.session_reason with basis context and a note, or allow the delegate channels\n"
                "executor.session_reason skeleton:\n"
                + json.dumps({"session_reason": {"basis": "context", "note": "<why the work needs this session>"}}))
    return (f"executor keeps small work in session `{audit['binding']}` on a {audit['pool']} session pool because "
            "work_larger_than_brief is false; add executor.session_reason with basis short-edit or answer and a note, or set "
            "work_larger_than_brief true when the work needs more than a short edit or answer the PM finishes within this turn's brief\n"
            "executor.session_reason skeleton:\n"
            + json.dumps({"session_reason": {"basis": "<short-edit|answer>", "note": "<why the work fits this turn's brief>"}}))


def scope_disclosure(host, request):
    """A quota line is disclosed with the scopes it was recorded as, unless it reads literally as
    `<route id> <pool word>` pairs (exact spellings, no other catalog name) that equal the route-only upserts.
    When the request changes pools but appends no quota line, its other lines are read instead."""
    upserts = [u for u in request.get("upsert_pools") or [] if isinstance(u, dict)]
    clears = [c for c in request.get("clear_user_pool_scopes") or [] if isinstance(c, dict)]
    unmatched = [u.get("name") for u in request.get("upsert_unmatched") or [] if isinstance(u, dict)]
    appended = [item for item in request.get("append_user_lines") or [] if isinstance(item, dict)]
    lines = [item.get("raw") for item in appended if item.get("kind") == "quota"]
    if not lines and (upserts or clears or unmatched):
        lines = [item.get("raw") for item in appended]
    if not lines:
        return None
    routes = {r.get("id") for r in host.get("routes") or [] if r.get("id")}
    names = {str(x).lower() for p in iter_placements(host) for x in (p["model"], p.get("label"), p.get("model_key"), p.get("maker")) if x}
    names -= {r.lower() for r in routes}
    literal = not clears and not unmatched and all(u.get("maker") is None and u.get("model_key") is None for u in upserts)
    pairs = set()
    for raw in lines:
        pending = None
        for token in re.findall(r"[A-Za-z0-9._-]+", raw if is_str(raw) else ""):
            if token in routes:
                literal = literal and pending is None
                pending = token
            elif token in POOL_STATES:
                literal = literal and pending is not None
                pairs.add((pending, token))
                pending = None
            elif token.lower() in names:
                literal = False
        literal = literal and pending is None
    if literal and pairs == {(u.get("route"), u.get("state")) for u in upserts}:
        return None

    def scope(item):
        return {"route": item.get("route"), "maker": item.get("maker"), "model_key": item.get("model_key")}
    return {"lines": lines, "recorded": [dict(scope(u), state=u.get("state")) for u in upserts],
            "cleared": [scope(c) for c in clears], "unmatched": unmatched}


def no_candidate_result(host, state, spec, role, task, unknown_material, executor_context=None, exact_effort=None,
                        include_reviewer_availability=False, reviewer_spec=None):
    status = "ASK_USER" if unknown_material else "HOLD"
    reason = "zero adequate candidates and unknown-tier/incomplete catalog entries could matter" if unknown_material else "zero adequate eligible candidates in complete known catalog"
    result = result_base(status, reason)
    if exact_effort is not None:
        result["proposals"] = make_proposals(
            host, state, spec, role, task, exact_effort, executor_context, lower=True,
            include_reviewer_availability=include_reviewer_availability, reviewer_spec=reviewer_spec
        )
    return result


def select_automatic_delegate(host, state, spec, role, task, executor_context=None, include_reviewer_availability=False, reviewer_spec=None, explicit=None):
    candidates, unknown = prepare_candidates(host, state, spec, role, explicit=explicit)
    chosen, ordered = choose_identity(host, state, candidates, role, spec, executor_context, include_reviewer_availability, reviewer_spec)
    if chosen is None:
        proposal_effort = explicit.get("effort") if explicit and explicit.get("effort") is not None else spec.get("effort")
        return no_candidate_result(
            host, state, spec, role, task, unknown, executor_context, proposal_effort,
            include_reviewer_availability, reviewer_spec
        ), ordered
    result = result_base("OK", "automatic selection")
    route_origin = "user" if explicit and explicit.get("route_explicit") else "pm"
    effort_origin = "user" if explicit and explicit.get("effort") is not None else "pm"
    result["binding"] = binding_from_placement(chosen, state, task, role, route_origin, effort_origin)
    result["payload"] = payload_for_binding(chosen, result["binding"])
    chosen_identity = canonical_json(identity_key(chosen))
    for alternative in ordered:
        if canonical_json(identity_key(alternative)) == chosen_identity:
            continue
        result["proposals"].append(proposal_binding(alternative, state, task, role))
        if len(result["proposals"]) >= 3:
            break
    if all(p.get("price") is None for p in ordered):
        result["warnings"].append("price_unknown")
    target_effort = explicit.get("effort") if explicit and explicit.get("effort") is not None else spec.get("effort")
    if chosen["effort"] not in effort_values(chosen) and chosen["effort"] != "n/a":
        result["warnings"].append("nearest_effort")
    elif target_effort != chosen["effort"]:
        result["warnings"].append("nearest_effort")
    if chosen["effort"] == "n/a":
        result["warnings"].append("no_effort_control")
    return result, ordered


def session_is_adequate(host, spec):
    s = host.get("session") or {}
    return adequate(s.get("model_key"), s.get("tier"), spec)


def session_hard_allowed(host, state):
    s = host.get("session") or {}
    return hard_allows(s.get("route"), s.get("maker"), state, delegated=False)


def executor_handoff_result(result):
    if result.get("status") == "HOLD":
        result["handoff_instruction"] = "construct a protocol-complete manual relay/handoff; the resolver has no relay target to invent"
    return result


def select_automatic_executor(host, state, spec, task, include_reviewer_availability=False, reviewer_spec=None, explicit=None):
    delegate_result, _ordered = select_automatic_delegate(
        host, state, spec, "executor", task, None, include_reviewer_availability, reviewer_spec, explicit=explicit
    )
    delegate_result = executor_handoff_result(delegate_result)
    s = host.get("session") or {}
    session_allowed = (
        "session" in (spec.get("channels") or [])
        and spec.get("session_fit") is True
        and session_hard_allowed(host, state)
        and session_is_adequate(host, spec)
    )
    if explicit:
        if explicit.get("channel") and explicit.get("channel") != "session":
            session_allowed = False
        if explicit.get("route_explicit") and explicit.get("route") != s.get("route"):
            session_allowed = False
        if explicit.get("effort") is not None and explicit.get("effort") != s.get("effort"):
            session_allowed = False
    session_route_origin = "user" if explicit and explicit.get("route_explicit") else "pm"
    session_effort_origin = "user" if explicit and explicit.get("effort") is not None else "session"
    delegate_ok = delegate_result["status"] == "OK"
    if not session_allowed:
        return delegate_result
    session_pool = pool_state(state, s.get("route"), s.get("maker"), s.get("model_key"))
    if spec.get("work_larger_than_brief") is False:
        result = result_base("OK", "small work remains in the already-running session")
        result["binding"] = session_binding(host, state, task, "executor", session_route_origin, session_effort_origin)
        result["payload"] = payload_for_binding(None, result["binding"])
        if session_pool == "out":
            result["warnings"].append("session_pool_out_disclosed")
        return result
    if session_pool == "out":
        return delegate_result
    if delegate_ok:
        db = delegate_result["binding"]
        delegate_pool = db.get("pool_state", "unstated")
        strictly_looser = POOL_RANK.get(delegate_pool, 2) < POOL_RANK.get(session_pool, 2)
        same_model = db.get("model_key") is not None and db.get("model_key") == s.get("model_key")
        numeric_not_costlier = db.get("price") is not None and s.get("price") is not None and db.get("price") <= s.get("price")
        if strictly_looser and (same_model or numeric_not_costlier):
            return delegate_result
    result = result_base("OK", "session selected")
    result["binding"] = session_binding(host, state, task, "executor", session_route_origin, session_effort_origin)
    result["payload"] = payload_for_binding(None, result["binding"])
    return result


def exact_matches(host, raw, route=None, field="id"):
    out = []
    internal_field = "model" if field == "id" else field
    for p in iter_placements(host):
        if route is not None and p["route"] != route:
            continue
        if p[internal_field] == raw:
            out.append(p)
    return out


def facts_from_matches(matches):
    nonnull_keys = {p.get("model_key") for p in matches if p.get("model_key") is not None}
    attrs = {(p.get("maker"), p.get("tier"), p.get("price")) for p in matches}
    first = matches[0] if matches else {}
    return {
        "model_key": next(iter(nonnull_keys)) if len(nonnull_keys) == 1 else None,
        "maker": first.get("maker"),
        "tier": first.get("tier"),
        "price": first.get("price"),
        "attribute_consistent": len(attrs) <= 1,
        "identity_count": len({canonical_json(identity_key(p)) for p in matches}),
    }


def resolve_explicit_model(host, entry):
    if entry.get("model_key"):
        matches = [p for p in iter_placements(host) if p.get("model_key") == entry.get("model_key")]
        if not matches:
            return {"status": "unmatched", "matches": [], "facts": {}, "origin": "model_key"}
        return {"status": "resolved", "matches": matches, "facts": facts_from_matches(matches), "origin": "model_key"}
    raw = entry.get("raw_model")
    if raw is None:
        return {"status": "automatic", "matches": [], "facts": {}, "origin": None}
    route = entry.get("route") if entry.get("route_explicit") else None
    matches = exact_matches(host, raw, route, "id")
    field = "id"
    if not matches:
        matches = exact_matches(host, raw, route, "host_id")
        field = "host_id"
    if not matches:
        matches = exact_matches(host, raw, route, "label")
        field = "label"
    if not matches:
        return {"status": "unmatched", "matches": [], "facts": {}, "origin": field}
    keys = {p.get("model_key") for p in matches if p.get("model_key") is not None}
    nulls = [p for p in matches if p.get("model_key") is None]
    if len(keys) > 1 or (keys and nulls):
        return {"status": "ambiguous", "matches": matches, "facts": facts_from_matches(matches), "origin": field}
    if len(keys) == 1:
        return {"status": "resolved", "matches": matches, "facts": facts_from_matches(matches), "origin": field}
    if field == "label" and len({p.get("model") for p in matches}) > 1:
        return {"status": "ambiguous", "matches": matches, "facts": facts_from_matches(matches), "origin": field}
    if entry.get("route_explicit"):
        facts = facts_from_matches(matches)
        if facts["attribute_consistent"]:
            return {"status": "resolved", "matches": matches, "facts": facts, "origin": field}
        return {"status": "ambiguous", "matches": matches, "facts": facts, "origin": field}
    if len(matches) == 1:
        return {"status": "resolved", "matches": matches, "facts": facts_from_matches(matches), "origin": field}
    return {"status": "ambiguous", "matches": matches, "facts": facts_from_matches(matches), "origin": field}


def inferred_explicit_effort(host, state, spec, entry, resolution):
    if entry.get("effort") is not None:
        return entry.get("effort")
    if resolution.get("status") != "resolved" or not resolution.get("matches"):
        return spec.get("effort")
    channels = list(spec.get("channels") or [])
    if entry.get("channel"):
        channels = [entry.get("channel")]
    session_route = (host.get("session") or {}).get("route")
    mapped = []
    for placement in resolution.get("matches") or []:
        if placement.get("channel") not in channels:
            continue
        effort = select_effort(placement, spec.get("effort"), explicit=False)
        if effort is None:
            continue
        q = dict(placement)
        q["effort"] = effort
        q["pool"] = pool_state(state, q["route"], q.get("maker"), q.get("model_key"))
        q["channel_preference"] = channel_index(channels, q["channel"])
        mapped.append(q)
    if not mapped:
        return spec.get("effort")
    return min(mapped, key=lambda p: placement_order_key(p, session_route)).get("effort")


def unscoped_identity_facts(host, entry):
    if entry.get("model_key") is not None:
        matches = [p for p in iter_placements(host) if p.get("model_key") == entry.get("model_key")]
    elif entry.get("raw_model") is not None:
        matches = exact_matches(host, entry.get("raw_model"), None, "id")
        if not matches:
            matches = exact_matches(host, entry.get("raw_model"), None, "host_id")
        if not matches:
            matches = exact_matches(host, entry.get("raw_model"), None, "label")
    else:
        return {}
    if not matches:
        return {}
    keys = {p.get("model_key") for p in matches if p.get("model_key") is not None}
    makers = {p.get("maker") for p in matches if p.get("maker") is not None}
    if len(keys) == 1:
        return facts_from_matches(matches)
    if len(makers) == 1:
        return {"model_key": None, "maker": next(iter(makers)), "tier": None, "price": None}
    return {}


def route_hard_allows(route, state):
    for c in constraints(state):
        typ = c.get("type")
        if typ == "exclude_route" and c.get("route") == route:
            return False
        if typ == "allow_only_routes" and route not in (c.get("routes") or []):
            return False
        if typ == "allow_delegation" and c.get("value") is False:
            return False
    return True


def route_level_block(host, state, entry):
    route = entry.get("route") if entry.get("route_explicit") else None
    if route is None:
        return None
    routes = [r for r in host.get("routes") or [] if r.get("id") == route]
    if not routes:
        return None
    r = routes[0]
    if r.get("status") != "available":
        return "explicit route is disabled or unavailable"
    if not route_hard_allows(route, state):
        return "explicit route is hard-constrained"
    if pool_state(state, route, None, None) == "out":
        return "explicit route pool is out"
    return None


def _select_explicit_impl(host, state, spec, role, task, entry, executor_context=None, reviewer_spec=None, include_reviewer_availability=False):
    result = result_base("HOLD", "explicit choice unavailable")
    warnings = []
    if entry.get("channel") == "session" and role != "executor":
        result["status"] = "HOLD"
        result["reason"] = "session channel is invalid for reviewer"
        return result
    if routeless_host(host) and entry.get("route_explicit") and entry.get("route") is not None:
        result["reason"] = "routeless host cannot satisfy explicit route"
        return result

    if entry.get("channel") == "session":
        return select_explicit_session(host, state, spec, task, entry)

    if role == "executor" and entry.get("raw_model") is None and entry.get("model_key") is None:
        return select_automatic_executor(
            host, state, spec, task, include_reviewer_availability, reviewer_spec, explicit=entry
        )

    host_limited = routeless_host(host) or not iter_placements(host) or not delegation_allowed(state)
    fallback_context = role == "executor" and host_limited and entry.get("channel") is None and "session" in (spec.get("channels") or [])

    resolution = resolve_explicit_model(host, entry)
    blocked = route_level_block(host, state, entry)
    identity_facts = unscoped_identity_facts(host, entry)
    exact_effort = inferred_explicit_effort(host, state, spec, entry, resolution)
    constrained_spec = copy.deepcopy(spec)
    if entry.get("channel"):
        constrained_spec["channels"] = [entry.get("channel")]
    if entry.get("effort") is not None:
        constrained_spec["effort"] = entry.get("effort")
    candidates, unknown = prepare_candidates(host, state, constrained_spec, role, explicit=entry, exact_effort=entry.get("effort") is not None)
    session = host.get("session") or {}
    raw = entry.get("raw_model")
    key = entry.get("model_key")
    session_spellings = {session.get("model"), session.get("model_key")}
    if session.get("host_id") is not None:
        session_spellings.add(session.get("host_id"))
    matches_session = raw in session_spellings or (key is not None and key == session.get("model_key"))

    def session_fallback_result():
        synthetic = dict(entry)
        synthetic["channel"] = "session"
        return select_explicit_session(host, state, spec, task, synthetic)

    def no_delegate_result():
        out = result_base("HOLD", "explicit non-session model cannot be served because no delegation applies")
        out["handoff_instruction"] = "construct a protocol-complete manual relay/handoff; the resolver has no relay target to invent"
        out["proposals"] = make_proposals(
            host, state, spec, role, task, exact_effort, executor_context, lower=True,
            focus_model_key=(resolution.get("facts") or identity_facts or {}).get("model_key"),
            focus_maker=(resolution.get("facts") or identity_facts or {}).get("maker"),
            user_resolved_tier=(resolution.get("facts") or identity_facts or {}).get("tier"),
            include_reviewer_availability=include_reviewer_availability, reviewer_spec=reviewer_spec
        )
        return out

    if resolution["status"] in {"unmatched", "ambiguous"}:
        focus_facts = identity_facts
        narrower_out = False
        if entry.get("route_explicit") and identity_facts:
            narrower_out = pool_state(
                state, entry.get("route"), identity_facts.get("maker"), identity_facts.get("model_key")
            ) == "out"
        if blocked or narrower_out:
            result["reason"] = blocked or "the resolved explicit identity is out on the explicit route"
            result["proposals"] = make_proposals(
                host, state, spec, role, task, exact_effort, executor_context, lower=True,
                focus_model_key=focus_facts.get("model_key"),
                focus_maker=focus_facts.get("maker"),
                user_resolved_tier=focus_facts.get("tier"),
                include_reviewer_availability=include_reviewer_availability, reviewer_spec=reviewer_spec
            )
            return result
        if fallback_context and matches_session:
            return session_fallback_result()
        if fallback_context and not unknown:
            return no_delegate_result()
        result["status"] = "ASK_USER"
        result["reason"] = "explicit model is ambiguous" if resolution["status"] == "ambiguous" else "explicit model has no exact manifest match"
        result["proposals"] = make_proposals(
                host, state, spec, role, task, exact_effort, executor_context, lower=True,
                focus_model_key=focus_facts.get("model_key"),
                focus_maker=focus_facts.get("maker"),
                user_resolved_tier=focus_facts.get("tier"),
                include_reviewer_availability=include_reviewer_availability, reviewer_spec=reviewer_spec
            )
        return result

    if resolution["status"] == "resolved":
        allowed_identities = {canonical_json(identity_key(p)) for p in resolution["matches"]}
        key = resolution["facts"].get("model_key")
        if key is not None:
            candidates = [p for p in candidates if p.get("model_key") == key]
        else:
            candidates = [p for p in candidates if canonical_json(identity_key(p)) in allowed_identities]
    if entry.get("route_explicit"):
        candidates = [p for p in candidates if p["route"] == entry.get("route")]

    chosen, ordered = choose_identity(host, state, candidates, role, constrained_spec, executor_context, include_reviewer_availability, reviewer_spec)
    if chosen is None:
        if blocked:
            result["reason"] = blocked
        elif fallback_context and matches_session:
            return session_fallback_result()
        elif fallback_context and not unknown:
            return no_delegate_result()
        elif resolution["status"] == "resolved" and resolution["matches"]:
            result["reason"] = "explicit choice is unavailable, excluded, out, or cannot support effective exact effort"
        elif unknown:
            result["status"] = "ASK_USER"
            result["reason"] = "explicit choice cannot be confirmed because relevant catalog is incomplete or ambiguous"
        result["proposals"] = make_proposals(
                host, state, spec, role, task, exact_effort, executor_context, lower=True,
                focus_model_key=(resolution.get("facts") or {}).get("model_key"),
                focus_maker=(resolution.get("facts") or {}).get("maker"),
                user_resolved_tier=(resolution.get("facts") or {}).get("tier"),
                include_reviewer_availability=include_reviewer_availability, reviewer_spec=reviewer_spec
            )
        return result

    result = result_base("OK", "explicit staffing selection")
    route_origin = "user" if entry.get("route_explicit") else "pm"
    effort_origin = "user" if entry.get("effort") is not None else "pm"
    result["binding"] = binding_from_placement(chosen, state, task, role, route_origin, effort_origin)
    result["payload"] = payload_for_binding(chosen, result["binding"])
    facts = resolution.get("facts") or {}
    if facts.get("tier") is None and resolution["status"] == "resolved":
        warnings.append("tier_unknown")
    result["warnings"] = warnings
    return result


def select_explicit(host, state, spec, role, task, entry, executor_context=None, reviewer_spec=None, include_reviewer_availability=False):
    result = _select_explicit_impl(host, state, spec, role, task, entry, executor_context, reviewer_spec, include_reviewer_availability)
    if entry.get("channel") == "session":
        session = host.get("session") or {}
        result["user_resolved"] = {
            "model_key": session.get("model_key"),
            "maker": session.get("maker"),
            "tier": session.get("tier"),
            "price": session.get("price"),
            "model_origin": "explicit_session",
            "resolution_status": "resolved",
        }
    elif entry.get("raw_model") is not None or entry.get("model_key") is not None:
        resolution = resolve_explicit_model(host, entry)
        facts = resolution.get("facts") or {}
        if resolution.get("status") != "resolved" or not facts:
            facts = unscoped_identity_facts(host, entry) or facts
        result["user_resolved"] = {
            "model_key": facts.get("model_key"),
            "maker": facts.get("maker"),
            "tier": facts.get("tier"),
            "price": facts.get("price"),
            "model_origin": resolution.get("origin"),
            "resolution_status": resolution.get("status"),
        }
    else:
        result["user_resolved"] = None
    return result


def select_explicit_session(host, state, spec, task, entry):
    s = host.get("session") or {}
    result = result_base("HOLD", "explicit session choice unavailable")
    if entry.get("route_explicit") and entry.get("route") != s.get("route"):
        result["reason"] = "explicit route differs from session route"
        return result
    raw = entry.get("raw_model")
    if raw is not None and raw not in {s.get("model"), s.get("model_key"), s.get("host_id")}:
        result["reason"] = "session cannot change to the explicitly requested model"
        return result
    if entry.get("model_key") is not None and entry.get("model_key") != s.get("model_key"):
        result["reason"] = "session cannot change to the explicitly requested model_key"
        return result
    if entry.get("effort") is not None and entry.get("effort") != s.get("effort"):
        result["reason"] = "explicit effort does not equal current session effort"
        return result
    if not session_hard_allowed(host, state):
        result["reason"] = "hard constraints disallow the session"
        return result
    spool = pool_state(state, s.get("route"), s.get("maker"), s.get("model_key"))
    if spool == "out" and spec.get("work_larger_than_brief") is True:
        result["reason"] = "session pool is out for work larger than its brief"
        return result
    result = result_base("OK", "explicit session selection")
    result["binding"] = session_binding(host, state, task, "executor", "user" if entry.get("route_explicit") else "pm", "user" if entry.get("effort") is not None else "session")
    result["payload"] = payload_for_binding(None, result["binding"])
    result["warnings"].append("explicit_session_override")
    if spool == "out":
        result["warnings"].append("session_pool_out_disclosed")
    return result



def select_role(host, state, spec, role, task, executor_context=None, reviewer_spec=None):
    entries = applicable_staffing(state, task, role)
    if len(entries) > 1:
        result = result_base("ASK_USER", "multiple applicable explicit staffing entries")
        return result, entries[0] if entries else None
    explicit = entries[0] if entries else None
    include = bool(role == "executor" and reviewer_spec and reviewer_spec.get("required") and not applicable_staffing(state, task, "reviewer"))
    if explicit:
        return select_explicit(host, state, spec, role, task, explicit, executor_context, reviewer_spec, include), explicit
    if role == "executor":
        return select_automatic_executor(host, state, spec, task, include, reviewer_spec), None
    return select_automatic_delegate(host, state, spec, role, task, executor_context)[0], None


def role_context_for(spec, explicit, binding=None, executor_context=None):
    effort_origin = "user" if explicit and explicit.get("effort") is not None else "pm"
    if binding and binding.get("effort_origin") == "session" and not (explicit and explicit.get("effort") is not None):
        effort_origin = "session"
    return {
        "minimum_tier": spec.get("minimum_tier"),
        "effort": spec.get("effort"),
        "effort_origin": effort_origin,
        "channels": ([explicit.get("channel")] if explicit and explicit.get("channel") else list((spec.get("channels") or []))),
        "adequacy_overrides": copy.deepcopy(spec.get("adequacy_overrides") or {"include_model_keys": [], "exclude_model_keys": []}),
        "explicit_staffing_applies": explicit is not None,
        "explicit_staffing": copy.deepcopy(explicit),
        "user_resolved": None,
        "executor_context": copy.deepcopy(executor_context),
        "session_fit": spec.get("session_fit"),
        "work_larger_than_brief": spec.get("work_larger_than_brief"),
        "objections": copy.deepcopy(spec.get("objections") or []),
        "binding": copy.deepcopy(binding),
    }


def top_status(results):
    statuses = [r["status"] for r in results.values() if r]
    if statuses and all(s == "OK" for s in statuses):
        return "OK"
    if any(s == "OK" for s in statuses):
        return "PARTIAL"
    if any(s == "ASK_USER" for s in statuses):
        return "ASK_USER"
    if any(s == "AWAITING_RELAY" for s in statuses):
        return "AWAITING_RELAY"
    return "HOLD"


def resolve_staff(host, state, request):
    executor_spec = request.get("executor") or {}
    reviewer_spec = request.get("reviewer") or {}
    results = {}
    contexts = {"executor": None, "reviewer": None}
    explicit_flags = {}
    executor_binding_context = reviewer_spec.get("executor_context")

    if executor_spec.get("required"):
        result, explicit = select_role(host, state, executor_spec, "executor", request["task"], None, reviewer_spec)
        results["executor"] = result
        explicit_flags["executor"] = explicit
        if result.get("binding"):
            b = result["binding"]
            executor_binding_context = {
                "model_key": b.get("model_key"),
                "singleton": copy.deepcopy(b.get("singleton")),
                "maker": b.get("maker"),
                "route": b.get("route"),
                "channel": b.get("channel"),
            }
        contexts["executor"] = role_context_for(executor_spec, explicit, result.get("binding"), None)
        contexts["executor"]["user_resolved"] = result.get("user_resolved")
    else:
        results["executor"] = None

    if reviewer_spec.get("required"):
        if executor_spec.get("required") and results["executor"]["status"] != "OK":
            result = result_base("PENDING_EXECUTOR", "executor has no OK result")
            explicit = applicable_staffing(state, request["task"], "reviewer")[0] if applicable_staffing(state, request["task"], "reviewer") else None
        else:
            result, explicit = select_role(host, state, reviewer_spec, "reviewer", request["task"], executor_binding_context, None)
        results["reviewer"] = result
        explicit_flags["reviewer"] = explicit
        contexts["reviewer"] = role_context_for(reviewer_spec, explicit, result.get("binding"), executor_binding_context)
        contexts["reviewer"]["user_resolved"] = result.get("user_resolved")
    else:
        results["reviewer"] = None

    active = {k: v for k, v in results.items() if v is not None}
    return active, contexts


def json_lines(lines):
    return "\n".join(lines) + "\n"


def block(kind, lines):
    return [f"<!-- milestone-flow-staffing:begin {kind} -->", *lines, END_LINE]


def render_decision_parts(decision):
    roles = decision.get("roles") or {}
    summary_lines = [
        f"operation: {decision.get('operation')}",
        f"sequence: {decision.get('sequence')}",
        f"task: {decision.get('task')}",
        f"status: {decision.get('status')}",
    ]
    for role in ("executor", "reviewer"):
        result = roles.get(role)
        if result:
            summary_lines.append(f"{role}_status: {result.get('status')}")
            summary_lines.append(f"{role}_reason: {result.get('reason')}")
            if result.get("status") == "OK" and not (result.get("binding") or {}).get("session"):
                summary_lines.append(f"{role}_instruction: not dispatchable until validate exits 0; stage only the dispatch block it writes")
            elif result.get("status") == "ASK_USER":
                summary_lines.append(f"{role}_instruction: ask the user, offering proposals in generated order; never dispatch one as selected")
            elif result.get("status") == "HOLD":
                summary_lines.append(f"{role}_instruction: hold dispatch; offer proposals in generated order; "
                                     "use one only after an explicit user/PM staffing decision")
            elif result.get("status") == "AWAITING_RELAY":
                summary_lines.append(f"{role}_instruction: assemble the protocol-complete fallback packet before manual relay")
            elif result.get("status") == "PENDING_EXECUTOR":
                summary_lines.append(f"{role}_instruction: wait for an OK executor decision before staffing this reviewer")
            if result.get("handoff_instruction"):
                summary_lines.append(f"{role}_handoff: {result.get('handoff_instruction')}")
            objections = ((decision.get("request") or {}).get(role) or {}).get("objections") or []
            if objections:
                summary_lines.append(f"{role}_objections: " + ", ".join(objection_label(o) for o in objections))
            if any(d.get("role") == role for d in decision.get("disclosures") or []):
                summary_lines.append(f"{role}_disclosure: an objection removed a cheaper candidate; "
                                     "copy the staffing-disclosure block into the user reply unchanged")
            independence = decision.get("independence_disclosure")
            if role == "reviewer" and isinstance(independence, dict):
                summary_lines.append(f"reviewer_independence: rank 2 ({independence.get('case')}, models {independence.get('models')}); "
                                     "copy the staffing-disclosure block into the user reply unchanged")
    session = decision.get("session_disclosure")
    if session:
        summary_lines.append("executor_session: work kept in the session on a tight or out pool; "
                             "copy the staffing-session block into the user reply unchanged")
    scope = decision.get("scope_disclosure")
    if scope:
        summary_lines.append("scope_disclosure: a quota line was recorded only as the scopes listed; "
                             "copy the staffing-scope block into the user reply unchanged")
    warnings = sorted({w for result in roles.values() if result for w in result.get("warnings", [])})
    if warnings:
        summary_lines.append("warnings: " + ",".join(warnings))

    binding_lines = []
    proposal_lines = []
    for role in ("executor", "reviewer"):
        result = roles.get(role)
        if not result:
            continue
        binding = result.get("binding")
        if binding:
            binding_lines.append(f"{role}: `{binding['binding']}`")
        for proposal in result.get("proposals") or []:
            label = " lower-tier" if proposal.get("lower_tier") else " tier_unknown" if proposal.get("tier_unknown") else ""
            proposal_lines.append(f"{role}:{label} `{proposal['binding']}`")

    disclosure_lines = []
    for d in decision.get("disclosures") or []:
        line = f"{d.get('role')}: objection {objection_label(d.get('objection') or {})} removed cheaper {d.get('candidate')}, pool={d.get('pool')}"
        if d.get("pool") in {"tight", "out"}:
            line += f"; FLAG: the cheaper candidate's pool is {d.get('pool')}"
        disclosure_lines.append(line)
    independence = decision.get("independence_disclosure")
    if isinstance(independence, dict):
        text = INDEPENDENCE_TEXT.get((independence.get("case"), independence.get("models")), "unrecognized independence case")
        disclosure_lines.append(f"reviewer: independence rank 2, `{independence.get('reviewer')}` reviews executor "
                                f"`{independence.get('executor')}`: {text}")

    blocks = {}
    blocks["decision-summary"] = json_lines(block("decision-summary", summary_lines))
    if binding_lines:
        blocks["staffing-bindings"] = json_lines(block("staffing-bindings", binding_lines))
    if proposal_lines:
        blocks["staffing-proposals"] = json_lines(block("staffing-proposals", proposal_lines))
    if disclosure_lines:
        blocks["staffing-disclosure"] = json_lines(block("staffing-disclosure", disclosure_lines))
    if session:
        reason = session.get("reason") or {}
        kept = (f"kept because the request's channels exclude delegate `{session['delegate']}` (pool={session.get('delegate_pool')})"
                if session.get("delegate") else "kept for small work")
        line = (f"executor: session `{session.get('binding')}` {kept}, pool={session.get('pool')}; "
                f"reason {reason.get('basis')} ({reason.get('note')})")
        if session.get("effort_above"):
            line += f"; requested effort {session.get('requested_effort')} is above the session effort {session.get('session_effort')}"
        blocks["staffing-session"] = json_lines(block("staffing-session", [line + f"; FLAG: the session's pool is {session.get('pool')}"]))
    if scope:
        def text(item):
            return " ".join(f"{k}={item.get(k) or 'any'}" for k in ("route", "maker", "model_key"))
        scope_lines = [f"user line: {json.dumps(raw, ensure_ascii=False)}" for raw in scope.get("lines") or []]
        scope_lines += [f"recorded: {text(item)} state={item.get('state')}" for item in scope.get("recorded") or []]
        scope_lines += [f"cleared: {text(item)}" for item in scope.get("cleared") or []]
        scope_lines += [f"unmatched: {json.dumps(name, ensure_ascii=False)} (no pool recorded)" for name in scope.get("unmatched") or []]
        if not scope.get("recorded") and not scope.get("cleared"):
            scope_lines.append("recorded: no pool change")
        scope_lines.append("scope: only the scopes above changed; other routes, makers and models keep their own pool state")
        blocks["staffing-scope"] = json_lines(block("staffing-scope", scope_lines))
    return blocks


def dispatch_block(decision, role):
    """Copy-ready staged call for one OK delegated binding. Only `validate --out-dispatch` writes it,
    and only on exit 0; resolve output carries no copy-ready payload."""
    result = decision["roles"][role]
    binding = result["binding"]
    payload = result.get("payload") or {}
    if payload.get("host") is not None:
        how, body = f"call: {binding.get('tool')}", payload.get("host")
    else:
        how, body = (f"host_mapping_required: no payload_fields; map this logical payload to the documented parameters of "
                     f"tool {binding.get('tool')} before calling"), payload.get("logical")
    return json_lines(block(DISPATCH_KIND, [
        f"milestone-flow-dispatch: sequence={decision.get('sequence')} sha256={decision.get('decision_sha256')} "
        f"task={decision.get('task')} role={role}",
        f"{role}: `{binding.get('binding')}`",
        how,
        json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
    ]))


def dispatch_blocks(decisions):
    """(decision hash, role) -> dispatch block for every OK delegated binding, active or superseded."""
    out = {}
    for decision in decisions:
        if not isinstance(decision, dict):
            continue
        for role, result in (decision.get("roles") or {}).items():
            if not isinstance(result, dict):
                continue
            binding = result.get("binding")
            if result.get("status") == "OK" and isinstance(binding, dict) and not binding.get("session"):
                out[(decision.get("decision_sha256"), role)] = dispatch_block(decision, role)
    return out


def finalize_decision(decision):
    decision["copy_blocks"] = render_decision_parts(decision)
    without = {k: v for k, v in decision.items() if k != "decision_sha256"}
    decision["decision_sha256"] = canonical_sha256(without)
    reference = f"milestone-flow-decision: sequence={decision['sequence']} sha256={decision['decision_sha256']}"
    parts = [reference, ""]
    for kind in BLOCK_ORDER:
        text = decision["copy_blocks"].get(kind)
        if text:
            parts.append(text.rstrip("\n"))
            parts.append("")
    markdown = "\n".join(parts).rstrip() + "\n"
    return decision, markdown


def base_decision(host, input_state, output_state, request, operation, task, roles, contexts, reviewer_required=False, prior_hash=None):
    return {
        "schema": DECISION_SCHEMA,
        "operation": operation,
        "sequence": request.get("sequence"),
        "task": task,
        "roles": roles,
        "status": top_status(roles) if roles else "OK",
        "reviewer_required": reviewer_required,
        "inputs": {
            "host_sha256": canonical_sha256(host),
            "state_sha256": canonical_sha256(input_state),
            "request_sha256": canonical_sha256(request),
            "prior_decision_sha256": prior_hash,
        },
        "outputs": {"state_sha256": canonical_sha256(output_state)},
        "request": copy.deepcopy(request),
        "input_state": copy.deepcopy(input_state),
        "output_state": copy.deepcopy(output_state),
        "role_context": contexts,
        "supersedes": None,
        "sibling_effect": None,
        "decision_sha256": None,
    }


def resolve_staff_decision(host, state, request):
    note_errors = objection_note_errors(host, request)
    if note_errors:
        raise InputError("; ".join(note_errors))
    roles, contexts = resolve_staff(host, state, request)
    errors = staff_objection_errors(host, state, request, roles, contexts, skeleton=True)
    if errors:
        raise InputError("; ".join(errors))
    output_state = copy.deepcopy(state)
    decision = base_decision(
        host, state, output_state, request, "staff", request.get("task"), roles, contexts,
        reviewer_required=bool((request.get("reviewer") or {}).get("required")),
    )
    disclosures = staff_disclosures(host, state, request, roles, contexts)
    if disclosures:
        decision["disclosures"] = disclosures
    independence = independence_disclosure(roles, contexts)
    if independence:
        decision["independence_disclosure"] = independence
    audit = session_audit(host, state, request, roles)
    if audit:
        if audit["reason"] is None:
            raise InputError(session_reason_message(audit))
        reason_errors = session_reason_errors(audit["reason"], "request.executor.session_reason", audit["bases"])
        if reason_errors:
            raise InputError("; ".join(reason_errors))
        decision["session_disclosure"] = audit
    return finalize_decision(decision)


def scope_covered_by_user_scope(rejection_scope, user_scope, host):
    rr, rm, rk = rejection_scope
    ur, um, uk = user_scope
    if rr != ur:
        return False
    if um is None and uk is None:
        return True
    if rk is not None and uk is not None:
        return rk == uk
    if rm is not None and um is not None:
        return rm == um
    if rk is not None and um is not None:
        maker = None
        session = host.get("session") or {}
        if session.get("model_key") == rk:
            maker = session.get("maker")
        if maker is None:
            for p in iter_placements(host):
                if p.get("model_key") == rk:
                    maker = p.get("maker")
                    break
        return maker == um
    return False


def apply_state_update(host, input_state, request):
    state = copy.deepcopy(input_state)
    for key in ("user_lines", "unmatched", "constraints", "pools", "staffing", "redispatches"):
        state.setdefault(key, [])
    for item in request.get("append_user_lines") or []:
        state["user_lines"].append(copy.deepcopy(item))
    if request.get("set_constraints") is not None:
        state["constraints"] = copy.deepcopy(request.get("set_constraints"))
    if request.get("set_staffing") is not None:
        state["staffing"] = copy.deepcopy(request.get("set_staffing"))

    for scope in request.get("clear_user_pool_scopes") or []:
        target = (scope.get("route"), scope.get("maker"), scope.get("model_key"))
        state["pools"] = [
            p for p in state["pools"]
            if not ((p.get("route"), p.get("maker"), p.get("model_key")) == target and p.get("session_only") is False)
        ]

    for item in request.get("upsert_pools") or []:
        scope = (item.get("route"), item.get("maker"), item.get("model_key"))
        new = {
            "route": item.get("route"),
            "maker": item.get("maker"),
            "model_key": item.get("model_key"),
            "state": item.get("state"),
            "source": "user",
            "session_only": False,
            "note": item.get("note"),
        }
        state["pools"] = [
            p for p in state["pools"]
            if not ((p.get("route"), p.get("maker"), p.get("model_key")) == scope and p.get("session_only") is False)
        ]
        state["pools"] = [
            p for p in state["pools"]
            if not (p.get("session_only") is True and scope_covered_by_user_scope(
                (p.get("route"), p.get("maker"), p.get("model_key")), scope, host
            ))
        ]
        state["pools"].append(new)

    for item in request.get("upsert_unmatched") or []:
        found = False
        for existing in state["unmatched"]:
            if existing.get("name") == item.get("name"):
                existing["note"] = item.get("note")
                found = True
                break
        if not found:
            state["unmatched"].append({"name": item.get("name"), "reported": False, "note": item.get("note")})
    for name in request.get("mark_unmatched_reported") or []:
        for existing in state["unmatched"]:
            if existing.get("name") == name:
                existing["reported"] = True

    for key in ("user_lines", "unmatched", "constraints", "pools", "staffing", "redispatches"):
        state[key] = dedupe_dicts(state[key])
    return state


def resolve_state_update_decision(host, state, request):
    output_state = apply_state_update(host, state, request)
    errors = validate_state(output_state, host)
    if errors:
        raise InputError("state_update produced invalid state: " + "; ".join(errors))
    roles = {}
    contexts = {"executor": None, "reviewer": None}
    decision = base_decision(host, state, output_state, request, "state_update", None, roles, contexts)
    scope = scope_disclosure(host, request)
    if scope:
        decision["scope_disclosure"] = scope
    return output_state, finalize_decision(decision)


def resolve_resume_decision(host, state, request):
    output_state = copy.deepcopy(state)
    output_state["pools"] = [p for p in output_state.get("pools", []) if not p.get("session_only")]
    output_state["redispatches"] = [item for item in output_state.get("redispatches", []) if not item.get("session_only")]
    roles = {}
    contexts = {"executor": None, "reviewer": None}
    decision = base_decision(host, state, output_state, request, "resume", None, roles, contexts)
    return output_state, finalize_decision(decision)


def decision_hash(decision):
    return canonical_sha256({k: v for k, v in decision.items() if k != "decision_sha256"})


def load_prior_decision(path):
    prior = read_json(path)
    if not isinstance(prior, dict) or prior.get("schema") != DECISION_SCHEMA:
        raise InputError(f"{path}: prior decision is not a staffing decision")
    if prior.get("decision_sha256") != decision_hash(prior):
        raise InputError(f"{path}: prior decision hash mismatch")
    return prior


def pool_match_for_rejection(binding, rejection):
    if binding.get("route") != rejection.get("route"):
        return False
    if rejection.get("maker") is not None and binding.get("maker") != rejection.get("maker"):
        return False
    if rejection.get("model_key") is not None and binding.get("model_key") != rejection.get("model_key"):
        return False
    return True


def add_rejection_pool(state, rejection):
    out = copy.deepcopy(state)
    item = {
        "route": rejection.get("route"),
        "maker": rejection.get("maker"),
        "model_key": rejection.get("model_key"),
        "state": "out",
        "source": "quota_rejection",
        "session_only": True,
        "note": rejection.get("raw_message"),
    }
    scope = ("route", "maker", "model_key")
    same_scope = [p for p in out.setdefault("pools", [])
                  if p.get("session_only") and all(p.get(k) == item[k] for k in scope)]
    if not any(p.get("state") == "out" for p in same_scope):  # keep the first rejection's note
        out["pools"].append(item)
    return out


def find_reroute(host, state_after, prior_binding, role_spec, task, role):
    if prior_binding.get("model_key") is None or prior_binding.get("session"):
        return None
    candidates = []
    for p in iter_placements(host):
        if p.get("model_key") != prior_binding.get("model_key"):
            continue
        if p.get("route") == prior_binding.get("route"):
            continue
        if p["channel"] not in (role_spec.get("channels") or []):
            continue
        if not placement_hard_available(p, state_after):
            continue
        if pool_state(state_after, p["route"], p["maker"], p["model_key"]) not in {"loose", "normal"}:
            continue
        effort = select_effort(p, prior_binding.get("effort"), explicit=True)
        if effort != prior_binding.get("effort"):
            continue
        q = dict(p)
        q["effort"] = effort
        q["pool"] = pool_state(state_after, p["route"], p["maker"], p["model_key"])
        q["channel_preference"] = channel_index(role_spec.get("channels") or [], p["channel"])
        candidates.append(q)
    if not candidates:
        return None
    session_route = (host.get("session") or {}).get("route")
    return min(candidates, key=lambda p: placement_order_key(p, session_route))


def resolve_quota_rejection_decision(host, state, request):
    prior = load_prior_decision(request.get("prior_decision"))
    if prior.get("inputs", {}).get("host_sha256") != canonical_sha256(host):
        raise InputError("prior decision belongs to a different host manifest")
    if prior.get("task") != request.get("task"):
        raise InputError("prior decision belongs to a different task")
    role = request.get("role")
    prior_result = (prior.get("roles") or {}).get(role)
    if not prior_result or prior_result.get("status") != "OK" or not prior_result.get("binding"):
        raise InputError("prior decision has no active OK binding for the rejected role")
    prior_binding = prior_result["binding"]
    rejection = request.get("rejection") or {}
    if not pool_match_for_rejection(prior_binding, rejection):
        raise InputError("rejection scope does not match the prior binding")
    expected_count = redispatch_count(state, request["task"], role, prior_binding.get("model_key"), prior_binding.get("effort"))
    if prior_binding.get("redispatch_count", 0) != expected_count:
        raise InputError("prior decision redispatch_count disagrees with current state")

    output_state = add_rejection_pool(state, rejection)
    role_context = (prior.get("role_context") or {}).get(role) or {}
    spec = {
        "minimum_tier": role_context.get("minimum_tier"),
        "effort": role_context.get("effort"),
        "channels": role_context.get("channels") or [],
        "adequacy_overrides": role_context.get("adequacy_overrides") or {"include_model_keys": [], "exclude_model_keys": []},
        "objections": role_context.get("objections") or [],
    }
    reroute = None
    if prior_binding.get("route_origin") == "pm" and expected_count == 0:
        reroute = find_reroute(host, output_state, prior_binding, spec, request["task"], role)

    roles = {"executor": None, "reviewer": None}
    result = result_base("HOLD", "quota rejection cannot be automatically rerouted")
    if reroute is not None:
        result = result_base("OK", "quota rejection automatically rerouted once")
        rb = binding_from_placement(reroute, output_state, request["task"], role, "pm", prior_binding.get("effort_origin", "pm"))
        rb["redispatch_count"] = 1
        result["binding"] = rb
        result["payload"] = payload_for_binding(reroute, rb)
        record_redispatch(output_state, request["task"], role, prior_binding.get("model_key"), prior_binding.get("effort"), request["sequence"])
    else:
        if role == "reviewer" and request.get("ready_for_review") is True:
            result["status"] = "AWAITING_RELAY"
            result["reason"] = "ready independent review cannot be dispatched after quota rejection"
        executor_ctx = (prior.get("role_context") or {}).get(role, {}).get("executor_context")
        reviewer_ctx = (prior.get("role_context") or {}).get("reviewer") or {}
        include_reviewer_availability = (
            role == "executor"
            and bool(prior.get("reviewer_required"))
            and bool(reviewer_ctx)
            and not reviewer_ctx.get("explicit_staffing_applies")
        )
        fallback_reviewer_spec = None
        if include_reviewer_availability:
            fallback_reviewer_spec = {
                "required": True,
                "minimum_tier": reviewer_ctx.get("minimum_tier"),
                "effort": reviewer_ctx.get("effort"),
                "channels": list(reviewer_ctx.get("channels") or []),
                "adequacy_overrides": copy.deepcopy(reviewer_ctx.get("adequacy_overrides") or {"include_model_keys": [], "exclude_model_keys": []}),
            }
        result["proposals"] = make_proposals(
                host, output_state, spec, role, request["task"], prior_binding.get("effort"), executor_ctx, lower=True,
                focus_model_key=prior_binding.get("model_key"), focus_maker=prior_binding.get("maker"),
                user_resolved_tier=prior_binding.get("tier"),
                include_reviewer_availability=include_reviewer_availability, reviewer_spec=fallback_reviewer_spec,
            )
    result["rejection"] = copy.deepcopy(rejection)
    roles[role] = result

    contexts = copy.deepcopy(prior.get("role_context") or {"executor": None, "reviewer": None})
    prior_hash = prior.get("decision_sha256")
    decision = base_decision(
        host, state, output_state, request, "quota_rejection", request["task"], roles, contexts,
        reviewer_required=bool(prior.get("reviewer_required")), prior_hash=prior_hash
    )
    decision["supersedes"] = {"decision_sha256": prior_hash, "sequence": prior.get("sequence"), "role": role}
    sibling = "reviewer" if role == "executor" else "executor"
    sibling_result = (prior.get("roles") or {}).get(sibling)
    if sibling_result and sibling_result.get("binding"):
        sb = sibling_result["binding"]
        uses = pool_match_for_rejection(sb, rejection)
        decision["sibling_effect"] = {
            "role": sibling,
            "decision_sha256": prior_hash,
            "sequence": prior.get("sequence"),
            "disposition": "invalidated" if uses else "unaffected",
        }
    state_errors = validate_state(output_state, host)
    if state_errors:
        raise InputError("quota_rejection produced invalid state: " + "; ".join(state_errors))
    return output_state, finalize_decision(decision)


def generate_capability(host):
    lines = [
        "# milestone-flow staffing capability",
        "",
        f"manifest_sha256: {canonical_sha256(host)}",
        f"source: {host.get('source')}",
        "",
        "## session",
        "",
    ]
    s = host.get("session") or {}
    lines.append(f"- binding: `{binding_text(s.get('route'), s.get('route_in_binding'), s.get('model'), s.get('effort'), 'session')}`")
    lines.append(f"- maker: {s.get('maker')}; model_key: {s.get('model_key')}; price: {s.get('price')}; tier: {s.get('tier')}")
    if s.get("host_id") is not None:
        lines.append(f"- host_id: {s.get('host_id')}")
    for route in host.get("routes") or []:
        lines.extend(["", f"## route `{route.get('id')}`", ""])
        lines.append(f"- label: {route.get('label')}")
        lines.append(f"- status: {route.get('status')}; reason: {route.get('status_reason')}")
        lines.append(f"- complete: {str(route.get('complete')).lower()}; omitted_count: {route.get('omitted_count')}")
        lines.append(f"- route_in_binding: {str(route.get('route_in_binding')).lower()}")
        for tool in route.get("tools") or []:
            lines.extend(["", f"### tool `{tool.get('call')}` @{tool.get('channel')}", ""])
            lines.append(f"- takes_model: {str(tool.get('takes_model')).lower()}")
            lines.append(f"- effort_option: {tool.get('effort_option')}")
            lines.append("- effort_ranks: " + json.dumps(tool.get("effort_ranks"), sort_keys=True, separators=(",", ":"), ensure_ascii=False))
            lines.append("- payload_fields: " + json.dumps(tool.get("payload_fields"), sort_keys=True, separators=(",", ":"), ensure_ascii=False))
            for model in tool.get("models") or []:
                effort = ",".join(model.get("effort_values") or []) or "n/a"
                host_id_part = f"host_id={model.get('host_id')} " if model.get("host_id") is not None else ""
                lines.append(
                    f"- model `{model.get('id')}` {host_id_part}label={model.get('label')} maker={model.get('maker')} "
                    f"key={model.get('model_key')} price={model.get('price')} tier={model.get('tier')} "
                    f"status={model.get('status')} status_reason={model.get('status_reason')} efforts={effort} "
                    f"effort_option={model.get('effort_option')} effort_ranks={json.dumps(model.get('effort_ranks'), sort_keys=True, separators=(',', ':'), ensure_ascii=False)} "
                    f"default={model.get('default_effort')}"
                )
    return json_lines(lines)


def sorted_pool_items(state):
    def key(item):
        return (
            "" if item.get("route") is None else item.get("route"),
            "" if item.get("maker") is None else item.get("maker"),
            "" if item.get("model_key") is None else item.get("model_key"),
            str(item.get("session_only")),
            item.get("state") or "",
        )
    return sorted(state.get("pools") or [], key=key)


def generate_summary(host, state, state_path, host_path, capability_path, summary_path, capability_hash):
    # byte-identity must depend on the file, not the spelling: agents mix separators and
    # dot segments when they combine documented commands with pathlib-built paths
    host_path = os.path.normpath(str(host_path))
    capability_path = os.path.normpath(str(capability_path))
    summary_path = os.path.normpath(str(summary_path))
    if state_path is not None:
        state_path = os.path.normpath(str(state_path))
    s = host.get("session") or {}
    lines = [
        f"host_path: {host_path}",
        f"host_sha256: {canonical_sha256(host)}",
        f"capability_path: {capability_path}",
        f"capability_sha256: {capability_hash}",
        f"summary_path: {summary_path}",
        f"session_binding: {binding_text(s.get('route'), s.get('route_in_binding'), s.get('model'), s.get('effort'), 'session')}",
    ]
    excluded = []
    excluded_models = []
    for route in host.get("routes") or []:
        if route.get("status") != "available":
            excluded.append({"route": route.get("id"), "reason": route.get("status_reason") or route.get("status")})
        for tool in route.get("tools") or []:
            for model in tool.get("models") or []:
                if model.get("status") != "available":
                    excluded_models.append({"route": route.get("id"), "tool": tool.get("call"), "model": model.get("id"), "reason": model.get("status_reason") or model.get("status")})
    lines.append("excluded_routes: " + json.dumps(excluded, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    lines.append("excluded_models: " + json.dumps(excluded_models, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    if state is None:
        lines.append("state_path: null")
        lines.append("state_sha256: null")
        lines.append("unmatched: []")
        lines.append("pools: []")
    else:
        lines.append("state_path: " + str(state_path))
        lines.append("state_sha256: " + canonical_sha256(state))
        unmatched = sorted(state.get("unmatched") or [], key=lambda x: x.get("name") or "")
        lines.append("unmatched: " + json.dumps(unmatched, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
        pools = sorted_pool_items(state)
        lines.append("pools: " + json.dumps(pools, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    coverage = []
    for route in host.get("routes") or []:
        if route.get("complete") is False:
            coverage.append({"route": route.get("id"), "omitted_count": route.get("omitted_count")})
    lines.append("coverage_limits: " + json.dumps(coverage, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    lines.append("manifest_warnings: " + json.dumps(host_warnings(host), separators=(",", ":"), ensure_ascii=False))
    return json_lines(block(SUMMARY_KIND, lines))


def run_manifest_check(args):
    host = read_json(args.host)
    errors = validate_host(host)
    state = None
    if args.state:
        state = read_json(args.state)
        errors.extend("state: " + e for e in validate_state(state, host))
    warnings = [] if errors else host_warnings(host)
    report = {
        "schema": "milestone-flow-staffing-manifest-report/1",
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "manifest_sha256": canonical_sha256(host) if isinstance(host, dict) else None,
    }
    if errors:
        write_json(args.out_report, report)
        print("manifest-check failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 2
    capability = generate_capability(host)
    capability_hash = hashlib.sha256(capability.encode("utf-8")).hexdigest()
    summary = generate_summary(host, state, args.state, args.host, args.out_capability, args.out_summary, capability_hash)
    write_text(args.out_capability, capability)
    write_text(args.out_summary, summary)
    write_json(args.out_report, report)
    for warning in warnings:
        print(f"manifest-check warning: {warning}", file=sys.stderr)
    return 0


def run_resolve(args):
    host = read_json(args.host)
    state = read_json(args.state)
    request = read_json(args.request)
    errors = validate_host(host)
    errors.extend("state: " + e for e in validate_state(state, host))
    errors.extend("request: " + e for e in validate_request(request))
    if errors:
        print("resolve input validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 2
    try:
        op = request.get("operation")
        if op == "staff":
            decision, markdown = resolve_staff_decision(host, state, request)
            output_state = copy.deepcopy(state)
        elif op == "state_update":
            if not args.out_state:
                print("resolve state_update requires --out-state", file=sys.stderr)
                return 2
            output_state, (decision, markdown) = resolve_state_update_decision(host, state, request)
        elif op == "resume":
            if not args.out_state:
                print("resolve resume requires --out-state", file=sys.stderr)
                return 2
            output_state, (decision, markdown) = resolve_resume_decision(host, state, request)
        elif op == "quota_rejection":
            if not args.out_state:
                print("resolve quota_rejection requires --out-state", file=sys.stderr)
                return 2
            output_state, (decision, markdown) = resolve_quota_rejection_decision(host, state, request)
        else:
            print("unsupported operation", file=sys.stderr)
            return 2
    except InputError as exc:
        print(f"resolve failed: {exc}", file=sys.stderr)
        return 2
    write_json(args.out_decision, decision)
    write_text(args.out_markdown, markdown)
    if args.out_state:
        write_json(args.out_state, output_state)
    return 0


def normalized_model(text):
    return re.sub(r"[-._/]", "", text)


def strip_token(token):
    return token.strip(PUNCT_STRIP)


def manifest_model_sets(host):
    by_route = {}
    all_models = set()
    for p in iter_placements(host):
        spellings = {p["model"], p.get("host_id")} - {None}
        for spelling in spellings:
            by_route.setdefault(p["route"], {})[spelling] = normalized_model(spelling)
            all_models.add(spelling)
    session = host.get("session") or {}
    for spelling in {session.get("model"), session.get("host_id")} - {None}:
        all_models.add(spelling)
    return by_route, all_models


def remove_known_blocks(text, blocks):
    for block_text in blocks:
        if not block_text:
            continue
        idx = text.find(block_text)
        if idx >= 0:
            text = text[:idx] + text[idx + len(block_text):]
    return text


def dispatchable_efforts(host):
    out = set()
    for p in iter_placements(host):
        out.update(p.get("effort_values") or [])
        if not p.get("effort_values"):
            out.add("n/a")
    return out


def binding_structural_error(host, target, effort, channel):
    s = host.get("session") or {}
    if channel == "session":
        expected_target = f"{s.get('route')}/{s.get('model')}" if s.get("route_in_binding") and s.get("route") is not None else s.get("model")
        if target != expected_target or effort != s.get("effort"):
            return "session binding does not exactly match host.session"
        return None
    channels = {p["channel"] for p in iter_placements(host)}
    if channel not in channels:
        return f"undeclared channel {channel}"
    if "/" in target:
        parts = target.split("/")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            return "target has empty or additional slash parts"
        route_part, model_part = parts
        routes = [r for r in host.get("routes") or [] if r.get("id") == route_part and r.get("route_in_binding") is True]
        if not routes:
            return "route prefix is not a non-null route_in_binding manifest route"
        route_id = route_part
    else:
        model_part = target
        no_binding = [r for r in host.get("routes") or [] if r.get("route_in_binding") is False]
        if not no_binding:
            return "missing route prefix on a route-named host"
        route_id = no_binding[0].get("id")
    for p in iter_placements(host):
        if p["route"] == route_id and p["channel"] == channel and p["model"] == model_part:
            values = p.get("effort_values") or []
            if effort in values or (effort == "n/a" and not values):
                return None
            return "effort is not declared for the exact target model"
    return "target model/channel is not in the manifest"


def scan_binding_like(host, text):
    errors = []
    efforts = dispatchable_efforts(host)
    for lineno, line in enumerate(text.splitlines(), 1):
        for m in BINDING_RE.finditer(line):
            wrap, close, trail = m.group("wrap"), m.group("close"), m.group("trail")
            extra = m.group("extra")
            if extra is not None and extra not in efforts:
                continue
            if not ((not wrap and not close and not trail) or (wrap and wrap == trail and not close)):
                errors.append(f"line {lineno}: split wrapper binding form")
                continue
            if extra is not None:
                errors.append(f"line {lineno}: two-token effort/form")
                continue
            error = binding_structural_error(host, m.group("target"), m.group("effort"), m.group("channel"))
            if error:
                errors.append(f"line {lineno}: malformed binding-like form `{m.group(0)}`: {error}")
    return errors


def scan_channelless(host, text):
    """A catalog id or label and an effort declared for that model, joined as [route/]model:effort with no @channel:
    a binding with its channel dropped. Outside generated blocks it fails. A manifest route qualifies any catalog
    model:effort, even one placed on another route; a non-route prefix is a plain path."""
    known = {}
    for p in iter_placements(host):
        for name in {p["model"], p.get("label")} - {None}:
            for route in (p["route"], None):
                known.setdefault((route, name), set()).update(p.get("effort_values") or ["n/a"])
    s = host.get("session") or {}
    if s.get("model") and s.get("effort"):
        for route in {s.get("route"), None}:
            known.setdefault((route, s["model"]), set()).add(s["effort"])
    efforts = dispatchable_efforts(host)
    routes = {route for route, _name in known if route is not None}
    errors = []
    for lineno, line in enumerate(text.splitlines(), 1):
        full = [m.span() for m in BINDING_RE.finditer(line) if m.group("extra") is None or m.group("extra") in efforts]
        full += [m.span() for m in LANES_RE.finditer(line)]
        forms = [(m, m.group("route"), m.group("model")) for m in CHANNELLESS_RE.finditer(line)]
        forms += [(m, None, m.group("target")) for m in ROUTELESS_RE.finditer(line)]
        for m, route, model in sorted(forms, key=lambda f: f[0].start()):
            if any(start <= m.start() < end for start, end in full):
                continue  # a lane, or a form with its channel: scan_binding_like checks that one
            effort = m.group("effort").rstrip(".")
            if effort in known.get((None if route in routes else route, model), ()):
                errors.append(f"line {lineno}: channel-less binding form `{m.group('target')}:{effort}`; "
                              "quote its generated block or use plain words")
    return errors


def scan_embedded_options(host, text):
    errors = []
    by_route, _all_models = manifest_model_sets(host)
    session = host.get("session") or {}
    host_ids = {p.get("host_id") for p in iter_placements(host)} - {None}
    if session.get("host_id"):
        host_ids.add(session.get("host_id"))
    for lineno, line in enumerate(text.splitlines(), 1):
        for raw in line.split():
            token = strip_token(raw)
            if ":" not in token:
                continue
            exact_spelling = token in host_ids
            if not exact_spelling and "/" in token:
                first, rest = token.split("/", 1)
                exact_spelling = first in by_route and rest in host_ids
            if exact_spelling:
                continue  # the exact host spelling, not a model:effort form
            head, tail = token.split(":", 1)
            if not tail:
                continue
            route = None
            model_head = head
            if "/" in head:
                route_part, model_head = head.split("/", 1)
                if route_part in by_route:
                    route = route_part
            session_spellings = {session.get("model"), session.get("host_id")} - {None}
            session_matches = (
                session_spellings
                and normalized_model(model_head) in {normalized_model(x) for x in session_spellings}
                and tail == session.get("effort")
                and (route is None or (session.get("route_in_binding") and route == session.get("route")))
            )
            if session_matches:
                continue
            matches = []
            if route is not None:
                matches = [mid for mid in by_route.get(route, {}) if normalized_model(mid) == normalized_model(model_head)]
            else:
                for ids in by_route.values():
                    matches.extend(mid for mid in ids if normalized_model(mid) == normalized_model(model_head))
            if not matches:
                continue
            valid = False
            for p in iter_placements(host):
                if route is not None and p["route"] != route:
                    continue
                p_spellings = {p["model"], p.get("host_id")} - {None}
                if normalized_model(model_head) not in {normalized_model(x) for x in p_spellings}:
                    continue
                values = p.get("effort_values") or []
                if tail in values or (tail == "n/a" and not values):
                    valid = True
                    break
            if not valid:
                errors.append(f"line {lineno}: embedded option/invalid effort in `{token}`")
    return errors


def scan_drift(host, text):
    errors = []
    by_route, all_models = manifest_model_sets(host)
    session_model = (host.get("session") or {}).get("model")
    efforts = dispatchable_efforts(host)
    normalized_all = {normalized_model(m): m for m in all_models}
    route_ids = {r.get("id") for r in host.get("routes") or [] if r.get("id") is not None}
    for lineno, line in enumerate(text.splitlines(), 1):
        mentioned_routes = set()
        for raw in line.split():
            tok = strip_token(raw)
            if tok in route_ids:
                mentioned_routes.add(tok)
        for raw in line.split():
            token = strip_token(raw)
            if ":" in token:
                head, suffix = token.rsplit(":", 1)
                if suffix in efforts:
                    token = head
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", token):
                continue
            qualified_route = None
            candidate = token
            if "/" in token:
                first, rest = token.split("/", 1)
                if first in route_ids:
                    qualified_route = first
                    candidate = rest
            ncand = normalized_model(candidate)
            if qualified_route:
                exact_ids = by_route.get(qualified_route, {})
                if ncand in {normalized_model(x) for x in exact_ids} and candidate not in exact_ids:
                    errors.append(f"line {lineno}: route-local dot/hyphen drift `{token}`")
                continue
            if mentioned_routes:
                mentioned_exact = set()
                mentioned_norm = set()
                for route in mentioned_routes:
                    mentioned_exact.update(by_route.get(route, {}).keys())
                    mentioned_norm.update(normalized_model(x) for x in by_route.get(route, {}))
                if ncand in mentioned_norm and candidate not in mentioned_exact:
                    errors.append(f"line {lineno}: route-scoped dot/hyphen drift `{token}`")
                continue
            exact_global = set(all_models)
            if session_model:
                exact_global.add(session_model)
            if ncand in normalized_all and candidate not in exact_global:
                errors.append(f"line {lineno}: dot/hyphen drift `{token}`")
    return errors


def banned_capability_errors(host, text):
    errors = []
    if re.search(r"\bpool\s+(tight|normal|loose|out|unstated)\b", text):
        errors.append("banned prose pool capability form")
    for p in iter_placements(host):
        pattern = re.escape(p["tool"]) + r"\s+@" + re.escape(p["channel"]) + r"\b"
        if re.search(pattern, text):
            errors.append(f"banned tool capability form for {p['tool']}")
            break
    option_keys = {p.get("effort_option") for p in iter_placements(host) if p.get("effort_option")}
    for option in sorted(option_keys):
        values = sorted({v for p in iter_placements(host) if p.get("effort_option") == option for v in (p.get("effort_values") or ["n/a"])})
        if len(values) >= 2:
            alt = "(?:" + "|".join(re.escape(v) for v in values) + ")"
            pattern = re.escape(option) + r"\s*:\s*" + alt + r"(?:\s*,\s*" + alt + r")+"
            if re.search(pattern, text):
                errors.append(f"banned capability option declaration for {option}")
                break
    by_route, _ = manifest_model_sets(host)
    normalized = {route: {normalized_model(m) for m in ids} for route, ids in by_route.items()}
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if not cells:
            continue
        route = cells[0]
        if route not in normalized:
            continue
        for cell in cells[1:]:
            for raw in cell.split():
                token = strip_token(raw)
                if ":" in token:
                    head, suffix = token.rsplit(":", 1)
                    if suffix in dispatchable_efforts(host):
                        token = head
                if normalized_model(token) in normalized[route]:
                    errors.append("banned capability table row")
                    return errors
    return errors


def validate_decision_object(decision):
    errors = []
    if not isinstance(decision, dict):
        return ["decision must be an object"]
    if decision.get("schema") != DECISION_SCHEMA:
        errors.append(f"decision schema must be {DECISION_SCHEMA!r}")
    if decision.get("decision_sha256") != decision_hash(decision):
        errors.append("decision_sha256 mismatch")
    if not is_int(decision.get("sequence")) or decision.get("sequence") <= 0:
        errors.append("decision.sequence must be a positive integer")
    for key in ("inputs", "outputs", "request", "input_state", "output_state", "copy_blocks"):
        if key not in decision:
            errors.append(f"decision missing {key}")
    supersedes = decision.get("supersedes")
    if supersedes is not None:
        if not isinstance(supersedes, dict) or set(supersedes) != {"decision_sha256", "sequence", "role"}:
            errors.append("supersedes must be null or exactly decision_sha256/sequence/role")
        elif not is_str(supersedes.get("decision_sha256")) or not is_int(supersedes.get("sequence")) or supersedes.get("sequence") <= 0 or supersedes.get("role") not in ROLES:
            errors.append("supersedes has invalid hash, sequence, or role")
    sibling = decision.get("sibling_effect")
    if sibling is not None:
        if not isinstance(sibling, dict) or set(sibling) != {"role", "decision_sha256", "sequence", "disposition"}:
            errors.append("sibling_effect must be null or exactly role/decision_sha256/sequence/disposition")
        elif sibling.get("role") not in ROLES or not is_str(sibling.get("decision_sha256")) or not is_int(sibling.get("sequence")) or sibling.get("sequence") <= 0 or sibling.get("disposition") not in {"unaffected", "invalidated"}:
            errors.append("sibling_effect has invalid role, hash, sequence, or disposition")
    blocks = decision.get("copy_blocks")
    if not isinstance(blocks, dict):
        errors.append("copy_blocks must be an object")
    else:
        for kind, text in blocks.items():
            if not isinstance(kind, str) or not re.fullmatch(r"[a-z-]+", kind):
                errors.append(f"copy block kind {kind!r} is not lowercase ASCII letters plus hyphen")
            if not isinstance(text, str):
                errors.append(f"copy block {kind!r} is not a string")
    return errors



def validate_binding_object(host, binding):
    errors = []
    if not isinstance(binding, dict):
        return ["binding is not an object"]
    required = {"route", "model", "effort", "channel", "tool", "maker", "model_key", "singleton", "price", "tier", "pool_state", "route_origin", "effort_origin", "redispatch_count", "binding", "session"}
    missing = sorted(k for k in required if k not in binding)
    if missing:
        errors.append("binding missing fields " + ",".join(missing))
        return errors
    if binding.get("session"):
        session = host.get("session") or {}
        for field in ("route", "model", "effort", "maker", "model_key", "price", "tier"):
            if binding.get(field) != session.get(field):
                errors.append(f"session binding {field} does not match host.session")
        expected = binding_text(session.get("route"), session.get("route_in_binding"), session.get("model"), session.get("effort"), "session")
        if binding.get("binding") != expected or binding.get("channel") != "session" or binding.get("tool") is not None:
            errors.append("session binding text/channel/tool is not exact")
        placement = None
    else:
        matches = [p for p in iter_placements(host) if p["route"] == binding.get("route") and p["tool"] == binding.get("tool") and p["model"] == binding.get("model") and p["channel"] == binding.get("channel")]
        if not matches:
            errors.append("delegated binding route/tool/model/channel is not in the manifest")
            placement = None
        else:
            placement = matches[0]
            for field, pfield in (("maker", "maker"), ("model_key", "model_key"), ("price", "price"), ("tier", "tier")):
                if binding.get(field) != placement.get(pfield):
                    errors.append(f"binding {field} does not match manifest")
            values = placement.get("effort_values") or []
            if binding.get("effort") not in values and not (binding.get("effort") == "n/a" and not values):
                errors.append("binding effort is not declared for the exact model")
            expected = binding_text(placement["route"], placement.get("route_in_binding"), placement["model"], binding.get("effort"), placement["channel"])
            if binding.get("binding") != expected:
                errors.append("binding text does not match exact route_in_binding form")
    if binding.get("model_key") is None:
        singleton = binding.get("singleton")
        if not isinstance(singleton, dict) or singleton.get("route") != binding.get("route") or singleton.get("tool") != binding.get("tool") or singleton.get("model") != binding.get("model"):
            errors.append("null-key binding lacks its exact singleton identity")
    elif binding.get("singleton") is not None:
        errors.append("non-null-key binding must have singleton null")
    if not is_int(binding.get("redispatch_count")) or binding.get("redispatch_count") < 0:
        errors.append("binding redispatch_count must be a non-negative integer")
    if binding.get("pool_state") not in POOL_STATES | {"unstated"}:
        errors.append("binding pool_state is invalid")
    if binding.get("route_origin") not in {"pm", "user"}:
        errors.append("binding route_origin must be pm or user")
    if binding.get("effort_origin") not in {"pm", "user", "session"}:
        errors.append("binding effort_origin must be pm, user, or session")
    return errors


def validate_payload_object(host, binding, payload):
    if binding.get("session"):
        expected = payload_for_binding(None, binding)
    else:
        matches = [p for p in iter_placements(host) if p["route"] == binding.get("route") and p["tool"] == binding.get("tool") and p["model"] == binding.get("model") and p["channel"] == binding.get("channel")]
        expected = payload_for_binding(matches[0] if matches else None, binding)
    if payload != expected:
        return "payload does not recompute exactly from binding and manifest"
    return None


def validate_decisions(host, decisions):
    errors = []
    sequences = set()
    for i, decision in enumerate(decisions):
        for e in validate_decision_object(decision):
            errors.append(f"decision[{i}]: {e}")
        seq = decision.get("sequence") if isinstance(decision, dict) else None
        if seq in sequences:
            errors.append(f"decision[{i}]: duplicate sequence {seq}")
        sequences.add(seq)
        if not isinstance(decision, dict):
            continue
        if decision.get("inputs", {}).get("host_sha256") != canonical_sha256(host):
            errors.append(f"decision[{i}]: host hash mismatch")
        for request_error in validate_request(decision.get("request") or {}):
            errors.append(f"decision[{i}].request: {request_error}")
        for note_error in objection_note_errors(host, decision.get("request") or {}):
            errors.append(f"decision[{i}]: {note_error}")
        for state_error in validate_state(decision.get("input_state") or {}, host):
            errors.append(f"decision[{i}].input_state: {state_error}")
        for state_error in validate_state(decision.get("output_state") or {}, host):
            errors.append(f"decision[{i}].output_state: {state_error}")
        embedded_request = decision.get("request")
        if canonical_sha256(embedded_request) != decision.get("inputs", {}).get("request_sha256"):
            errors.append(f"decision[{i}]: embedded request hash mismatch")
        if canonical_sha256(decision.get("input_state")) != decision.get("inputs", {}).get("state_sha256"):
            errors.append(f"decision[{i}]: input state hash mismatch")
        if canonical_sha256(decision.get("output_state")) != decision.get("outputs", {}).get("state_sha256"):
            errors.append(f"decision[{i}]: output state hash mismatch")
        embedded_request = decision.get("request") or {}
        if decision.get("operation") != embedded_request.get("operation"):
            errors.append(f"decision[{i}]: operation does not match embedded request operation")
        roles_obj = decision.get("roles")
        if not isinstance(roles_obj, dict):
            errors.append(f"decision[{i}]: roles must be an object")
        else:
            expected_status = top_status(roles_obj) if any(roles_obj.values()) else "OK"
            if decision.get("status") != expected_status:
                errors.append(f"decision[{i}]: top-level status does not recompute from role statuses")
        if decision.get("copy_blocks") != render_decision_parts(decision):
            errors.append(f"decision[{i}]: copy_blocks do not recompute exactly")
        if decision.get("operation") not in {"state_update", "resume", "quota_rejection"}:
            if decision.get("inputs", {}).get("state_sha256") != decision.get("outputs", {}).get("state_sha256"):
                errors.append(f"decision[{i}]: non-mutating operation changes state hash")
        if decision.get("operation") == "staff" and isinstance(roles_obj, dict) and isinstance(decision.get("input_state"), dict):
            for objection_error in staff_objection_errors(host, decision["input_state"], decision.get("request") or {},
                                                          roles_obj, decision.get("role_context") or {}):
                errors.append(f"decision[{i}]: {objection_error}")
            expected_disclosures = staff_disclosures(host, decision["input_state"], decision.get("request") or {},
                                                     roles_obj, decision.get("role_context") or {})
            if (decision.get("disclosures") or []) != expected_disclosures:
                errors.append(f"decision[{i}]: staffing-disclosure does not recompute from the request objections")
            expected_independence = independence_disclosure(roles_obj, decision.get("role_context") or {})
            if (("independence_disclosure" in decision) != (expected_independence is not None)
                    or decision.get("independence_disclosure") != expected_independence):
                errors.append(f"decision[{i}]: staffing-disclosure: reviewer independence disclosure does not recompute from the "
                              "reviewer binding and executor context")
            audit = session_audit(host, decision["input_state"], decision.get("request") or {}, roles_obj)
            if audit and audit["reason"] is None:
                errors.append(f"decision[{i}]: staffing-session: " + session_reason_message(audit).split("\n")[0])
            elif audit:
                errors.extend(f"decision[{i}]: staffing-session: {e}"
                              for e in session_reason_errors(audit["reason"], "request.executor.session_reason", audit["bases"]))
            if decision.get("session_disclosure") != audit:
                errors.append(f"decision[{i}]: staffing-session does not recompute from the request and state")
        elif decision.get("disclosures") or decision.get("session_disclosure") or "independence_disclosure" in decision:
            errors.append(f"decision[{i}]: staffing-disclosure and staffing-session are valid only for a staff decision")
        expected_scope = scope_disclosure(host, decision.get("request") or {}) if decision.get("operation") == "state_update" else None
        if decision.get("scope_disclosure") != expected_scope:
            errors.append(f"decision[{i}]: staffing-scope does not recompute from the state_update request")
        for role, result in (decision.get("roles") or {}).items():
            if not result:
                continue
            binding = result.get("binding")
            if binding:
                for binding_error in validate_binding_object(host, binding):
                    errors.append(f"decision[{i}].{role}: invalid binding: {binding_error}")
                payload_error = validate_payload_object(host, binding, result.get("payload"))
                if payload_error:
                    errors.append(f"decision[{i}].{role}: {payload_error}")
            for proposal in result.get("proposals") or []:
                for binding_error in validate_binding_object(host, proposal):
                    errors.append(f"decision[{i}].{role}: invalid proposal: {binding_error}")
    ordered = sorted([d for d in decisions if isinstance(d, dict)], key=lambda d: d.get("sequence") or 0)
    first_state = ordered[0].get("input_state") if ordered else None
    if (ordered and ordered[0].get("operation") in {"staff", "quota_rejection"} and isinstance(first_state, dict)
            and (first_state.get("user_lines") or first_state.get("unmatched"))):
        # Only a state_update records user lines and unmatched names, and lineage is checked between supplied
        # decisions, so a staff or rejection head must not consume them. A state_update head
        # (a checkpoint seed) or a resume head (a handoff) may start a chain.
        errors.append(f"decision sequence {ordered[0].get('sequence')} consumes user lines or unmatched names, and the "
                      "state_update decision that recorded them is not supplied; pass every decision from the first state_update")
    for prior, nxt in zip(ordered, ordered[1:]):
        if prior.get("outputs", {}).get("state_sha256") != nxt.get("inputs", {}).get("state_sha256"):
            errors.append(f"state lineage break between sequence {prior.get('sequence')} and {nxt.get('sequence')}")
    for i, decision in enumerate(ordered):
        op = decision.get("operation")
        if op in {"state_update", "resume", "quota_rejection"}:
            try:
                if op == "state_update":
                    expected = apply_state_update(host, decision.get("input_state"), decision.get("request"))
                elif op == "resume":
                    expected = copy.deepcopy(decision.get("input_state"))
                    expected["pools"] = [p for p in expected.get("pools", []) if not p.get("session_only")]
                    expected["redispatches"] = [item for item in expected.get("redispatches", []) if not item.get("session_only")]
                else:
                    prior_hash = decision.get("inputs", {}).get("prior_decision_sha256")
                    priors = [d for d in ordered if d.get("decision_sha256") == prior_hash]
                    if not priors:
                        errors.append(f"decision sequence {decision.get('sequence')}: referenced prior decision not supplied")
                        continue
                    expected = apply_quota_rejection_state_only(host, decision.get("input_state"), decision.get("request"), priors[0])
                if canonical_sha256(expected) != decision.get("outputs", {}).get("state_sha256"):
                    errors.append(f"decision sequence {decision.get('sequence')}: mutation output state does not recompute")
            except Exception as exc:
                errors.append(f"decision sequence {decision.get('sequence')}: cannot recompute mutation: {exc}")
    by_hash = {d.get("decision_sha256"): d for d in ordered}
    for i, decision in enumerate(ordered):
        op = decision.get("operation")
        request = decision.get("request") or {}
        if op in {"staff", "quota_rejection"} and decision.get("task") != request.get("task"):
            errors.append(f"decision[{i}]: task does not match embedded request task")
        if op in {"state_update", "resume"} and decision.get("task") is not None:
            errors.append(f"decision[{i}]: mutation decision task must be null")
        if op == "staff" and decision.get("reviewer_required") != bool((request.get("reviewer") or {}).get("required")):
            errors.append(f"decision[{i}]: reviewer_required does not match embedded staff request")
        if op in {"state_update", "resume"} and decision.get("reviewer_required") is not False:
            errors.append(f"decision[{i}]: state mutation reviewer_required must be false")

        supersedes = decision.get("supersedes")
        prior = None
        if op == "quota_rejection":
            if supersedes is None:
                errors.append(f"decision[{i}]: quota rejection requires supersedes lineage")
            elif isinstance(supersedes, dict):
                if supersedes.get("decision_sha256") != decision.get("inputs", {}).get("prior_decision_sha256"):
                    errors.append(f"decision[{i}]: supersedes hash does not match inputs.prior_decision_sha256")
                if supersedes.get("role") != request.get("role"):
                    errors.append(f"decision[{i}]: supersedes role does not match rejected role")
                prior = by_hash.get(supersedes.get("decision_sha256"))
                if prior is not None:
                    if prior.get("sequence") != supersedes.get("sequence"):
                        errors.append(f"decision[{i}]: supersedes sequence does not match referenced decision")
                    prior_result = (prior.get("roles") or {}).get(supersedes.get("role"))
                    if not prior_result or prior_result.get("status") != "OK" or not prior_result.get("binding"):
                        errors.append(f"decision[{i}]: supersedes does not identify an OK prior binding")
                    if decision.get("reviewer_required") != bool(prior.get("reviewer_required")):
                        errors.append(f"decision[{i}]: reviewer_required does not carry forward from prior decision")
        elif supersedes is not None:
            errors.append(f"decision[{i}]: supersedes is valid only for quota rejection")

        sibling = decision.get("sibling_effect")
        if sibling is not None:
            if op != "quota_rejection" or not isinstance(supersedes, dict):
                errors.append(f"decision[{i}]: sibling_effect is valid only for quota rejection")
            else:
                expected_role = "reviewer" if request.get("role") == "executor" else "executor"
                if sibling.get("role") != expected_role:
                    errors.append(f"decision[{i}]: sibling_effect role is not the sibling role")
                if sibling.get("decision_sha256") != supersedes.get("decision_sha256") or sibling.get("sequence") != supersedes.get("sequence"):
                    errors.append(f"decision[{i}]: sibling_effect does not reference the same prior decision")
                if prior is not None:
                    sibling_result = (prior.get("roles") or {}).get(sibling.get("role"))
                    if not sibling_result or not sibling_result.get("binding"):
                        errors.append(f"decision[{i}]: sibling_effect does not identify a sibling binding")
                    else:
                        uses = pool_match_for_rejection(sibling_result["binding"], request.get("rejection") or {})
                        expected = "invalidated" if uses else "unaffected"
                        if sibling.get("disposition") != expected:
                            errors.append(f"decision[{i}]: sibling_effect disposition does not recompute from rejection scope")
    return errors


def apply_quota_rejection_state_only(host, input_state, request, prior):
    role = request.get("role")
    rejection = request.get("rejection") or {}
    prior_result = (prior.get("roles") or {}).get(role) or {}
    prior_binding = prior_result.get("binding") or {}
    output_state = add_rejection_pool(input_state, rejection)
    expected_count = redispatch_count(input_state, request.get("task"), role, prior_binding.get("model_key"), prior_binding.get("effort"))
    role_context = (prior.get("role_context") or {}).get(role) or {}
    spec = {
        "minimum_tier": role_context.get("minimum_tier"),
        "effort": role_context.get("effort"),
        "channels": role_context.get("channels") or [],
        "adequacy_overrides": role_context.get("adequacy_overrides") or {"include_model_keys": [], "exclude_model_keys": []},
    }
    reroute = None
    if prior_binding.get("route_origin") == "pm" and expected_count == 0:
        reroute = find_reroute(host, output_state, prior_binding, spec, request.get("task"), role)
    if reroute is not None:
        record_redispatch(output_state, request.get("task"), role, prior_binding.get("model_key"), prior_binding.get("effort"), request.get("sequence"))
    return output_state


def reported_line(decision):
    return f"milestone-flow-reported: sequence={decision.get('sequence')} sha256={decision.get('decision_sha256')}"


def decision_reference_errors(text, supplied):
    errors = []
    pairs = {(d.get("sequence"), d.get("decision_sha256")) for d in supplied if isinstance(d, dict)}
    for line in text.splitlines():
        for prefix in ("milestone-flow-decision", "milestone-flow-reported"):
            if f"{prefix}:" not in line:
                continue
            m = re.search(prefix + r": sequence=([0-9]+) sha256=([0-9a-f]{64})", line)
            if not m:
                errors.append(f"tracker/reply contains a malformed {prefix} line")
            elif (int(m.group(1)), m.group(2)) not in pairs:
                errors.append(f"tracker/reply {prefix} line names a decision not supplied")
    return errors


def run_validate(args):
    if args.out_dispatch:
        write_text(args.out_dispatch, NOT_DISPATCHABLE)  # before any read: every failure leaves it non-dispatchable
    host = read_json(args.host)
    errors = validate_host(host)
    state = None
    if args.state:
        state = read_json(args.state)
        errors.extend("state: " + e for e in validate_state(state, host))
    decisions = []
    for path in args.decision or []:
        try:
            decisions.append(read_json(path))
        except InputError as exc:
            errors.append(str(exc))
    tracker_exact = read_text_exact(args.tracker) if args.tracker else ""
    tracker = tracker_exact.replace("\r\n", "\n")
    reply = Path(args.reply).read_text(encoding="utf-8") if args.reply else ""
    if args.out_dispatch and not args.reply:
        errors.append("--out-dispatch requires --reply <file>: draft the user-facing text to a file and validate it with the tracker")
    elif args.out_dispatch and not reply.strip():
        errors.append("--out-dispatch requires a non-empty --reply file: draft the user-facing text before staging")
    names_tracker = bool(args.out_tracker) and Path(args.out_tracker).resolve() == Path(args.tracker).resolve()
    if args.out_dispatch and not names_tracker:
        errors.append("--out-dispatch requires --out-tracker naming the --tracker file: staging appends the dispatch blocks there")
    if args.turn_start and args.out_dispatch:
        errors.append("--turn-start cannot be combined with --out-dispatch: run it once on its own at the start of a user turn")
    elif args.turn_start and not names_tracker:
        errors.append("--turn-start requires --out-tracker naming the --tracker file: it appends the turn marker there")

    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        print("EXIT:2")
        return 2

    hard = []
    dispatch = dispatch_blocks(decisions)
    pre_decision_blocks = list(dispatch.values())
    for decision in decisions:
        if isinstance(decision, dict):
            pre_decision_blocks.extend((decision.get("copy_blocks") or {}).values())
    pre_stripped = {
        "tracker": remove_known_blocks(tracker, pre_decision_blocks),
        "reply": remove_known_blocks(reply, pre_decision_blocks),
    }
    banned_detected = any(banned_capability_errors(host, text) for text in pre_stripped.values())
    capability_active = (
        not decisions
        or bool(args.capability or args.summary)
        or SUMMARY_KIND in tracker
        or SUMMARY_KIND in reply
        or banned_detected
    )
    capability_text = None
    summary_text = None
    expected_summary = None
    capability_blocks = []
    if capability_active:
        if not args.capability or not args.summary:
            hard.append("capability validation is active but --capability and --summary are not both supplied")
        else:
            capability_text = Path(args.capability).read_text(encoding="utf-8")
            summary_text = Path(args.summary).read_text(encoding="utf-8")
            expected_capability = generate_capability(host)
            if capability_text != expected_capability:
                hard.append("capability.md does not match bytes regenerated from manifest")
            expected_summary = generate_summary(host, state, args.state, args.host, args.capability, args.summary, hashlib.sha256(expected_capability.encode("utf-8")).hexdigest())
            if summary_text != expected_summary:
                hard.append("capability-summary.md does not match regenerated bytes")
            capability_blocks.append(expected_summary)
            if expected_summary not in tracker:
                hard.append("tracker does not contain the exact generated capability-summary block")
    stripped = {}
    decision_blocks = list(dispatch.values())  # exempt when exact; never required
    combined_copies = tracker + "\n" + reply
    for decision in decisions:
        if isinstance(decision, dict):
            reference = f"milestone-flow-decision: sequence={decision.get('sequence')} sha256={decision.get('decision_sha256')}"
            if reference not in combined_copies:
                hard.append(f"decision sequence {decision.get('sequence')} reference line is not copied verbatim in tracker or reply")
            for kind, block_text in (decision.get("copy_blocks") or {}).items():
                if block_text not in combined_copies:
                    hard.append(f"decision sequence {decision.get('sequence')} copy block {kind} is not copied verbatim in tracker or reply; "
                                "copy it back unchanged into the tracker from that decision's markdown (the resolve "
                                "--out-markdown file)")
            decision_blocks.extend((decision.get("copy_blocks") or {}).values())
    for name, text in (("tracker", tracker), ("reply", reply)):
        stripped[name] = remove_known_blocks(text, capability_blocks + decision_blocks)
    for name, text in stripped.items():
        if name == "reply" and not reply:
            continue
        for kind in sorted({m.group(1) for m in map(BEGIN_RE.match, text.splitlines()) if m} - {SUMMARY_KIND}):
            hard.append(f"{name}: unsupplied or altered staffing block {kind}")

    if capability_active:
        for name in ("tracker", "reply"):
            if name == "reply" and not reply:
                continue
            text = stripped[name]
            if re.search(r"<!-- milestone-flow-staffing:begin capability-summary -->", text):
                hard.append(f"{name} contains a non-exempt capability-summary delimiter")
            hard.extend(f"{name}: {e}" for e in banned_capability_errors(host, text))
        if not decisions and reply and expected_summary is not None and expected_summary not in reply:
            scan_text = stripped["reply"]
            _, all_models = manifest_model_sets(host)
            exact = set(all_models)
            session_model = (host.get("session") or {}).get("model")
            if session_model:
                exact.add(session_model)
            for raw in scan_text.split():
                token = strip_token(raw)
                if ":" in token:
                    head, suffix = token.rsplit(":", 1)
                    if suffix in dispatchable_efforts(host):
                        token = head
                if token in exact or normalized_model(token) in {normalized_model(m) for m in exact}:
                    hard.append("capability-only reply contains an unformatted capability model token")
                    break

    active_pairs = {}
    this_turn = []
    missing_records = []
    if decisions:
        hard.extend(validate_decisions(host, decisions))
        historical_bindings = set()
        by_hash = {d.get("decision_sha256"): d for d in decisions if isinstance(d, dict)}
        ordered_active = sorted((d for d in decisions if isinstance(d, dict)), key=lambda d: d.get("sequence") or 0)
        for decision in ordered_active:
            task = decision.get("task")
            supersedes = decision.get("supersedes")
            if isinstance(supersedes, dict) and supersedes.get("role") in ROLES:
                prior = by_hash.get(supersedes.get("decision_sha256"))
                prior_result = ((prior or {}).get("roles") or {}).get(supersedes.get("role")) or {}
                prior_binding_text = (prior_result.get("binding") or {}).get("binding")
                if prior_binding_text:
                    historical_bindings.add(prior_binding_text)
                key = (task, supersedes.get("role"))
                if key in active_pairs and active_pairs[key][0] == supersedes.get("decision_sha256"):
                    active_pairs.pop(key)
            sibling_effect = decision.get("sibling_effect")
            if isinstance(sibling_effect, dict) and sibling_effect.get("disposition") == "invalidated" and sibling_effect.get("role") in ROLES:
                prior = by_hash.get(sibling_effect.get("decision_sha256"))
                prior_result = ((prior or {}).get("roles") or {}).get(sibling_effect.get("role")) or {}
                prior_binding_text = (prior_result.get("binding") or {}).get("binding")
                if prior_binding_text:
                    historical_bindings.add(prior_binding_text)
                key = (task, sibling_effect.get("role"))
                if key in active_pairs and active_pairs[key][0] == sibling_effect.get("decision_sha256"):
                    active_pairs.pop(key)
            for role, result in (decision.get("roles") or {}).items():
                if result and result.get("status") == "OK" and result.get("binding"):
                    pair = (task, role)
                    binding = result["binding"].get("binding")
                    if pair in active_pairs:
                        prior_binding = active_pairs[pair][1]
                        kind = "duplicate" if prior_binding == binding else "contradictory"
                        hard.append(f"{kind} active bindings for {pair[0]} {role}")
                    active_pairs[pair] = (decision.get("decision_sha256"), binding)
        for name, text in stripped.items():
            if name == "reply" and not reply:
                continue
            for binding_text in sorted(historical_bindings):
                if binding_text in text:
                    hard.append(f"{name}: superseded binding is used as active: {binding_text}")
        for name, text in (("tracker", tracker), ("reply", reply)):
            hard.extend(f"{name}: {e}" for e in decision_reference_errors(text, decisions))
        # This turn's decisions: those the tracker has no report line for yet, plus those reported after the
        # last turn marker; with no marker, every reported decision. A --turn-start
        # run judges the reply as if its marker were already written.
        lines = (tracker + ("\n" + TURN_MARK if args.turn_start else "")).splitlines()
        mark = max((i for i, line in enumerate(lines) if line == TURN_MARK), default=-1)
        recent = set(lines[mark + 1:])
        this_turn = [d for d in ordered_active if reported_line(d) not in tracker or reported_line(d) in recent]
        # A decision's tracker record is its report line plus every staged dispatch block. A supplied rejection proves
        # its prior was staged, so the prior's blocks are part of the record too.
        # A staging run re-appends missing blocks; any other run fails on them.
        priors = {d["supersedes"].get("decision_sha256") for d in ordered_active
                  if d.get("operation") == "quota_rejection" and isinstance(d.get("supersedes"), dict)}
        recorded = {d.get("decision_sha256") for d in ordered_active if reported_line(d) in tracker} | priors
        missing_records = [(key, block_text) for key, block_text in dispatch.items()
                           if key[0] in recorded and block_text.rstrip("\n") not in tracker]
        if not args.out_dispatch:
            sequence_of = {d.get("decision_sha256"): d.get("sequence") for d in ordered_active}
            for (decision_sha, role), _block in missing_records:
                hard.append(f"tracker lacks decision sequence {sequence_of.get(decision_sha)} {role} staged dispatch block "
                            "(the decision is reported, or a supplied rejection names it); run the documented staging "
                            "command, which re-appends it")
        if args.reply:
            # The turn-start hint only when the run also supplies an unreported decision (a new turn's first staging or
            # a resume); a same-turn failure gets no escape that would hide its own block.
            offer_turn_start = any(reported_line(d) not in tracker for d in ordered_active)
            for decision in this_turn:
                for kind in REPLY_KINDS:
                    block_text = (decision.get("copy_blocks") or {}).get(kind)
                    if block_text and block_text not in reply:
                        message = (f"reply: decision sequence {decision.get('sequence')} {kind} block is not copied unchanged "
                                   "into the user reply (the decision is reported this turn)")
                        if offer_turn_start and reported_line(decision) in tracker:
                            message += ("; if it belongs to an earlier user turn, run validate once with --turn-start "
                                        "--out-tracker <tracker> (no --out-dispatch) at the start of this turn")
                        hard.append(message)

    for name in ("tracker", "reply"):
        if name == "reply" and not reply:
            continue
        text = stripped[name]
        hard.extend(f"{name}: {e}" for e in scan_binding_like(host, text))
        hard.extend(f"{name}: {e}" for e in scan_channelless(host, text))
        hard.extend(f"{name}: {e}" for e in scan_embedded_options(host, text))
        hard.extend(f"{name}: {e}" for e in scan_drift(host, text))

    if state is not None and decisions:
        latest = max((d for d in decisions if isinstance(d, dict)), key=lambda d: d.get("sequence") or 0)
        if latest.get("outputs", {}).get("state_sha256") != canonical_sha256(state):
            hard.append("supplied state hash does not equal latest supplied decision output state")

    for error in hard:
        print(f"FAIL: {error}")
    if args.out_dispatch:
        text = NOT_DISPATCHABLE
        if not hard:
            sequence = {d.get("decision_sha256"): d.get("sequence") or 0 for d in decisions if isinstance(d, dict)}
            active = {(decision_sha, role) for (_task, role), (decision_sha, _binding) in active_pairs.items()}
            keys = sorted((k for k in dispatch if k in active), key=lambda k: (sequence.get(k[0], 0), k[1]))
            staged = [dispatch[k] for k in keys]
            text = "\n".join(staged) or "no active delegated binding to dispatch\n"
            # The tracker (an explicit path) receives every staged block and this turn's report lines
            # before dispatch.md does, so no staged call exists without its tracker record.
            blocks = [b.rstrip("\n") for b in staged if b.rstrip("\n") not in tracker]
            history = sorted(missing_records, key=lambda item: (sequence.get(item[0][0], 0), item[0][1]))
            blocks += [b.rstrip("\n") for _key, b in history if b.rstrip("\n") not in blocks]
            # This turn's reply blocks also go to the tracker, once each, for a tracker-only reader.
            # They are not part of the record above (no run fails on their absence), and the reply still needs them.
            replies = []
            for decision in this_turn:
                for kind in REPLY_KINDS:
                    block_text = ((decision.get("copy_blocks") or {}).get(kind) or "").rstrip("\n")
                    if block_text and block_text not in tracker and block_text not in replies:
                        replies.append(block_text)
            reports = [reported_line(d) for d in this_turn if reported_line(d) not in tracker]
            if blocks or replies or reports:
                eol = file_line_ending(tracker_exact)
                head = tracker_exact if not tracker_exact or tracker_exact.endswith("\n") else tracker_exact + eol
                write_text(args.out_tracker, head + eol + eol.join(blocks + replies + reports) + eol)
                print(f"tracker: appended {len(blocks)} dispatch block(s), {len(replies)} reply block(s) and "
                      f"{len(reports)} report line(s)")
        write_text(args.out_dispatch, text)
    if args.turn_start and not hard and tracker.rstrip("\n").splitlines()[-1:] != [TURN_MARK]:
        eol = file_line_ending(tracker_exact)
        head = tracker_exact if not tracker_exact or tracker_exact.endswith("\n") else tracker_exact + eol
        write_text(args.out_tracker, head + eol + TURN_MARK + eol)
        print("tracker: appended the turn marker")
    print("EXIT:1" if hard else "EXIT:0")
    return 1 if hard else 0


def build_parser():
    parser = argparse.ArgumentParser(prog="staffing.py")
    sub = parser.add_subparsers(dest="command", required=True)

    mc = sub.add_parser("manifest-check")
    mc.add_argument("--host", required=True)
    mc.add_argument("--state")
    mc.add_argument("--out-capability", required=True)
    mc.add_argument("--out-summary", required=True)
    mc.add_argument("--out-report", required=True)
    mc.set_defaults(func=run_manifest_check)

    rs = sub.add_parser("resolve")
    rs.add_argument("--host", required=True)
    rs.add_argument("--state", required=True)
    rs.add_argument("--request", required=True)
    rs.add_argument("--out-decision", required=True)
    rs.add_argument("--out-markdown", required=True)
    rs.add_argument("--out-state")
    rs.set_defaults(func=run_resolve)

    va = sub.add_parser("validate")
    va.add_argument("--host", required=True)
    va.add_argument("--state")
    va.add_argument("--capability")
    va.add_argument("--summary")
    va.add_argument("--decision", action="append", default=[])
    va.add_argument("--tracker", required=True)
    va.add_argument("--out-tracker")
    va.add_argument("--turn-start", action="store_true")
    va.add_argument("--reply")
    va.add_argument("--out-dispatch")
    va.set_defaults(func=run_validate)
    return parser


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
