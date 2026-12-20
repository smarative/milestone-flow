#!/usr/bin/env python3
import copy
import hashlib
import importlib.util
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills" / "milestone-staffing"
SPEC = importlib.util.spec_from_file_location("staffing", ROOT / "scripts" / "staffing.py")
st = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(st)


def model(mid, maker, key, price, tier, efforts=("low", "medium", "high"), label=None, status="available"):
    return {
        "id": mid,
        "label": label or mid,
        "maker": maker,
        "model_key": key,
        "price": price,
        "tier": tier,
        "status": status,
        "status_reason": None,
        "effort_option": None,
        "effort_ranks": None,
        "effort_values": list(efforts),
        "default_effort": "medium" if "medium" in efforts else (efforts[0] if efforts else None),
    }


def tool(call, channel, effort_option, models, takes_model=True):
    return {
        "call": call,
        "channel": channel,
        "takes_model": takes_model,
        "effort_option": effort_option,
        "effort_ranks": None,
        "payload_fields": {
            "route": "provider",
            "model": "model",
            "effort": "options.{effort_option}",
            "prompt": "task",
        },
        "models": models,
    }


def route(rid, tools, status="available", complete=True, omitted=0, route_in_binding=True):
    return {
        "id": rid,
        "label": rid,
        "status": status,
        "status_reason": None if status == "available" else status,
        "complete": complete,
        "omitted_count": omitted,
        "route_in_binding": route_in_binding,
        "tools": tools,
    }


def host_e():
    # Tiers are user-stated fixture metadata (they equal price, which only warns for user-supplied).
    efforts5 = ("low", "medium", "high", "xhigh", "max")
    efforts3 = ("low", "medium", "high")
    return {
        "schema": st.HOST_SCHEMA,
        "source": "user-supplied",
        "session": {
            "route": "claude",
            "model": "claude-sonnet-5-5",
            "effort": "medium",
            "model_key": "sonnet",
            "maker": "Anthropic",
            "price": 2,
            "tier": 2,
            "route_in_binding": True,
        },
        "routes": [
            route("claude", [
                tool("delegate_task", "thread", "effort", [
                    model("claude-opus-5-5", "Anthropic", "opus", 4, 4, efforts5),
                    model("claude-sonnet-5-5", "Anthropic", "sonnet", 2, 2, efforts5),
                    model("claude-haiku-5-5", "Anthropic", "haiku", 1, 1, efforts5),
                ]),
                tool("subagent", "subagent", "effort", [
                    model("opus", "Anthropic", "opus", 4, 4, efforts5),
                    model("sonnet", "Anthropic", "sonnet", 2, 2, efforts5),
                    model("haiku", "Anthropic", "haiku", 1, 1, efforts5),
                ]),
            ]),
            route("antigravity", [
                tool("delegate_task", "thread", "thought_level", [
                    model("gemini-4-hydrogen", "Google", "hydrogen", 3, 3, efforts3),
                    model("gemini-4-flash", "Google", "flash", 1, 1, efforts3),
                    model("claude-opus-5.5", "Anthropic", "opus", 4, 4, efforts3),
                    model("claude-sonnet-5.5", "Anthropic", "sonnet", 2, 2, efforts3),
                ])
            ]),
            route("devin", [
                tool("delegate_task", "thread", "thought_level", [
                    model("swe-2-1", "Cognition", "swe", 2, 2, efforts5),
                    model("gpt-6-2-sol-medium", "OpenAI", "gptsol", 3, 3, efforts5),
                    model("gpt-6-luna-medium", "OpenAI", "gptluna", 1, 1, efforts5),
                    model("claude-opus-5-5-medium", "Anthropic", "opus", 4, 4, efforts5),
                ])
            ]),
            route("cursor", [
                tool("delegate_task", "thread", "reasoning", [
                    model("auto", None, None, None, None, ()),
                    model("gpt-6.2-sol", "OpenAI", "gptsol", 3, 3, efforts3),
                    model("sonnet-5.5", "Anthropic", "sonnet", 2, 2, efforts3),
                ])
            ]),
            route("factory", [
                tool("delegate_task", "thread", "reasoning_effort", [
                    model("gpt-6.2-sol", "OpenAI", "gptsol", 3, 3, ("none",) + efforts5),
                    model("claude-opus-5-5", "Anthropic", "opus", 4, 4, ("none",) + efforts5),
                ])
            ]),
            route("codex", [], status="disabled"),
        ],
    }


def empty_state():
    return st.empty_state()


def pool(route_name, state, maker=None, key=None, source="user", session_only=False, note=None):
    return {
        "route": route_name,
        "maker": maker,
        "model_key": key,
        "state": state,
        "source": source,
        "session_only": session_only,
        "note": note,
    }


def staffing(task, role, raw_model=None, key=None, route_name=None, route_explicit=False, effort=None, channel=None):
    return {
        "task": task,
        "role": role,
        "raw_model": raw_model,
        "model_key": key,
        "route": route_name,
        "route_explicit": route_explicit,
        "effort": effort,
        "channel": channel,
    }


def role_spec(required=True, minimum_tier=2, effort="high", channels=("thread",), **extra):
    out = {
        "required": required,
        "minimum_tier": minimum_tier,
        "effort": effort,
        "channels": list(channels),
        "adequacy_overrides": {"include_model_keys": [], "exclude_model_keys": []},
        "reason": "test",
    }
    out.update(extra)
    return out


def staff_request(task="T1", executor=None, reviewer=None, sequence=1):
    if executor is None:
        executor = role_spec(required=False)
    if reviewer is None:
        reviewer = role_spec(
            required=True,
            executor_context={
                "model_key": "sonnet",
                "singleton": None,
                "maker": "Anthropic",
                "route": "claude",
                "channel": "session",
            },
        )
    if reviewer.get("required") and not executor.get("required") and reviewer.get("executor_context") is None:
        reviewer = copy.deepcopy(reviewer)
        reviewer["executor_context"] = {
            "model_key": "sonnet",
            "singleton": None,
            "maker": "Anthropic",
            "route": "claude",
            "channel": "session",
        }
    return {
        "schema": st.REQUEST_SCHEMA,
        "operation": "staff",
        "sequence": sequence,
        "task": task,
        "task_kind": "test",
        "executor": executor,
        "reviewer": reviewer,
    }


def resolve_staff(host, state, request):
    return st.resolve_staff_decision(host, state, request)[0]


def with_tiers(host, **tiers):
    """A host copy that states these model keys' tiers on every route."""
    host = copy.deepcopy(host)
    for r in host["routes"]:
        for t in r["tools"]:
            for m in t["models"]:
                if m["model_key"] in tiers:
                    m["tier"] = tiers[m["model_key"]]
    return host


def mutation_request(operation, sequence=1, **fields):
    out = {"schema": st.REQUEST_SCHEMA, "operation": operation, "sequence": sequence}
    out.update(fields)
    return out


class StaffingResolverTests(unittest.TestCase):
    def setUp(self):
        self.host = host_e()

    def reviewer_decision(self, host=None, state=None, **spec_kwargs):
        host = copy.deepcopy(host or self.host)
        state = copy.deepcopy(state or empty_state())
        spec_kwargs.setdefault("executor_context", {
            "model_key": "sonnet",
            "singleton": None,
            "maker": "Anthropic",
            "route": "claude",
            "channel": "session",
        })
        req = staff_request(reviewer=role_spec(**spec_kwargs))
        return resolve_staff(host, state, req), req

    def test_01_q4_price_before_pool_for_adequate_reviewer(self):
        state = empty_state()
        state["pools"] = [
            pool("devin", "tight"), pool("cursor", "loose"), pool("factory", "loose"), pool("antigravity", "tight"),
        ]
        decision, _req = self.reviewer_decision(state=state, minimum_tier=2)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["binding"]["route"], "devin")
        self.assertEqual(result["binding"]["model"], "swe-2-1")
        self.assertEqual(result["binding"]["pool_state"], "tight")
        self.assertTrue(result["proposals"])
        self.assertGreaterEqual(result["proposals"][0]["price"], result["binding"]["price"])

    def test_02_tier3_declared_necessity_chooses_tier3_and_exposes_input(self):
        decision, _req = self.reviewer_decision(minimum_tier=3)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        self.assertGreaterEqual(result["binding"]["tier"], 3)
        self.assertEqual(decision["role_context"]["reviewer"]["minimum_tier"], 3)

    def test_03_tool_groups_keep_exact_catalog_spellings(self):
        state = empty_state()
        spec = role_spec(channels=("subagent", "thread"), minimum_tier=2)
        req = staff_request(reviewer=spec)
        decision = resolve_staff(self.host, state, req)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        if result["binding"]["channel"] == "subagent":
            self.assertIn(result["binding"]["model"], {"opus", "sonnet", "haiku"})
        else:
            self.assertNotIn(result["binding"]["model"], {"opus", "sonnet", "haiku"})
        self.assertIn(f"`{result['binding']['binding']}`", decision["copy_blocks"]["staffing-bindings"])

    def test_04_route_less_explicit_resolves_cross_route_identity_and_exact_spelling(self):
        state = empty_state()
        state["pools"] = [pool("factory", "loose"), pool("claude", "tight")]
        state["staffing"] = [staffing("T1", "reviewer", raw_model="claude-opus-5-5")]
        decision, _req = self.reviewer_decision(state=state)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["binding"]["model_key"], "opus")
        self.assertEqual(result["binding"]["route"], "factory")
        self.assertEqual(result["binding"]["model"], "claude-opus-5-5")
        self.assertEqual(result["binding"]["route_origin"], "pm")

    def test_05_maker_scoped_quota_split_excludes_only_that_maker_on_route(self):
        state = empty_state()
        state["pools"] = [pool("devin", "out", maker="OpenAI"), pool("devin", "loose")]
        decision, _req = self.reviewer_decision(state=state, minimum_tier=2)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        self.assertNotEqual((result["binding"]["route"], result["binding"]["maker"]), ("devin", "OpenAI"))
        # Other makers on the same route and the same maker on other routes stay eligible.
        self.assertEqual((result["binding"]["route"], result["binding"]["model"]), ("devin", "swe-2-1"))
        decision3, _ = self.reviewer_decision(state=state, minimum_tier=3)
        r3 = decision3["roles"]["reviewer"]
        placements = [(r3["binding"]["route"], r3["binding"]["model"])] + [(p["route"], p["model"]) for p in r3["proposals"]]
        self.assertIn(("cursor", "gpt-6.2-sol"), placements)
        self.assertIn(("devin", "claude-opus-5-5-medium"), placements)
        self.assertNotIn(("devin", "gpt-6-2-sol-medium"), placements)

    def host_with_unknown_maker(self):
        # Null maker, known tier 2, and the cheapest price: only independence rank can keep it out.
        host = copy.deepcopy(self.host)
        host["routes"][2]["tools"][0]["models"].append(model("mystery", None, "myst", 1, 2))
        return host

    def test_06_unknown_maker_never_counts_as_other_maker(self):
        host = self.host_with_unknown_maker()
        decision, _req = self.reviewer_decision(host=host, minimum_tier=2)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["binding"]["model"], "swe-2-1")
        # With every rank-0/1 candidate excluded, unknown maker ranks with the same model in
        # fresh context (rank 2); inside rank 2 its different non-null key sorts first (R3-4 brief).
        others = {"include_model_keys": [], "exclude_model_keys": ["hydrogen", "gptsol", "swe", "opus"]}
        decision2, _ = self.reviewer_decision(host=host, minimum_tier=2, adequacy_overrides=others)
        r2 = decision2["roles"]["reviewer"]
        self.assertEqual(r2["binding"]["model"], "mystery")
        self.assertEqual([p["model_key"] for p in r2["proposals"]], ["sonnet"])

    def test_07_unknown_price_sorts_last_but_terminates_with_warning(self):
        # Mixed: gptsol (tier 3) has an unknown price. Within independence rank 0 it sorts after every
        # priced candidate, even the costlier tier-3 hydrogen, and selection still completes.
        mixed = copy.deepcopy(self.host)
        for r in mixed["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    if m["model_key"] == "gptsol":
                        m["price"] = None
        decision, _req = self.reviewer_decision(host=mixed, minimum_tier=2)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        self.assertEqual((result["binding"]["route"], result["binding"]["model"]), ("devin", "swe-2-1"))
        self.assertEqual([p["model_key"] for p in result["proposals"]], ["hydrogen", "gptsol", "opus"])

        # All unknown: the comparator still terminates through tier, pool and route order, with a warning.
        host = copy.deepcopy(self.host)
        host["session"]["price"] = None
        for r in host["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    m["price"] = None
        decision, _req = self.reviewer_decision(host=host, minimum_tier=2)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        self.assertEqual((result["binding"]["route"], result["binding"]["model"]), ("antigravity", "gemini-4-hydrogen"))
        self.assertEqual([p["model_key"] for p in result["proposals"]], ["gptsol", "swe", "opus"])
        self.assertIn("price_unknown", result["warnings"])  # the pinned order above is the determinism proof

    def test_08_unknown_tier_excluded_automatic_but_valid_explicit_with_warning(self):
        host = copy.deepcopy(self.host)
        for r in host["routes"]:
            for t in r["tools"]:
                t["models"] = [m for m in t["models"] if m["id"] == "auto"]
        host["routes"] = [r for r in host["routes"] if r["id"] == "cursor"]
        decision, _req = self.reviewer_decision(host=host, minimum_tier=2)
        self.assertEqual(decision["roles"]["reviewer"]["status"], "ASK_USER")
        state = empty_state()
        state["staffing"] = [staffing("T1", "reviewer", raw_model="auto")]
        decision2, _ = self.reviewer_decision(host=host, state=state, minimum_tier=2)
        result = decision2["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        self.assertIn("tier_unknown", result["warnings"])

    def test_09_exact_nearest_tie_down_and_no_control_effort(self):
        decision, _ = self.reviewer_decision(effort="high")
        self.assertEqual(decision["roles"]["reviewer"]["binding"]["effort"], "high")
        host = copy.deepcopy(self.host)
        for r in host["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    if m["id"] == "swe-2-1":
                        m["effort_values"] = ["low", "high"]
        state = empty_state()
        state["staffing"] = [staffing("T1", "reviewer", raw_model="swe-2-1")]
        decision2, _ = self.reviewer_decision(host=host, state=state, effort="medium")
        self.assertEqual(decision2["roles"]["reviewer"]["binding"]["effort"], "low")
        state2 = empty_state()
        state2["staffing"] = [staffing("T1", "reviewer", raw_model="auto")]
        decision3, _ = self.reviewer_decision(state=state2, effort="high")
        self.assertEqual(decision3["roles"]["reviewer"]["binding"]["effort"], "n/a")
        # Explicit user max on a model whose top value is high is held, never downgraded.
        state4 = empty_state()
        state4["staffing"] = [staffing("T1", "reviewer", raw_model="swe-2-1", effort="max")]
        decision4, _ = self.reviewer_decision(host=host, state=state4)
        r4 = decision4["roles"]["reviewer"]
        self.assertEqual(r4["status"], "HOLD")
        self.assertIsNone(r4["binding"])
        self.assertTrue(r4["proposals"])
        self.assertEqual({p["effort"] for p in r4["proposals"]}, {"max"})

    def test_10_none_off_not_automatic_fallback(self):
        host = copy.deepcopy(self.host)
        for r in host["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    m["effort_values"] = ["none", "off"]
        decision, _ = self.reviewer_decision(host=host, effort="high")
        self.assertNotEqual(decision["roles"]["reviewer"]["status"], "OK")

    def test_11_unknown_maker_fallback_ordering(self):
        state = empty_state()
        state["pools"] = [pool("cursor", "loose"), pool("devin", "normal")]
        decision, _ = self.reviewer_decision(state=state, minimum_tier=1)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        self.assertIsNotNone(result["binding"]["maker"])
        self.assertNotEqual(result["binding"]["model"], "auto")
        # Fallback order: other maker, then other same-maker model, then rank 2: the unknown maker's
        # different model before the same model in fresh context (R3-4 brief).
        host = self.host_with_unknown_maker()
        limits = {"include_model_keys": [], "exclude_model_keys": ["hydrogen", "gptsol"]}
        decision2, _ = self.reviewer_decision(host=host, minimum_tier=2, adequacy_overrides=limits)
        r2 = decision2["roles"]["reviewer"]
        self.assertEqual(r2["binding"]["model_key"], "swe")
        self.assertEqual([p["model_key"] for p in r2["proposals"]], ["opus", "myst", "sonnet"])

    def make_delegate_executor_decision(self, state=None, task="TQ"):
        executor = role_spec(required=True, channels=("thread",), session_fit=False, work_larger_than_brief=True)
        reviewer = role_spec(required=False)
        req = staff_request(task=task, executor=executor, reviewer=reviewer)
        return resolve_staff(self.host, state or empty_state(), req), req

    def rejection_request(self, task, role, prior_path, sequence, route_name, ready=None, maker=None, key=None):
        return mutation_request(
            "quota_rejection", sequence=sequence, task=task, role=role, ready_for_review=ready,
            prior_decision=str(prior_path),
            rejection={"route": route_name, "maker": maker, "model_key": key, "raw_message": "quota exceeded"},
        )

    def test_12_q10_no_automatic_reroute_to_unstated(self):
        prior, _req = self.make_delegate_executor_decision()
        binding = prior["roles"]["executor"]["binding"]
        self.assertEqual(binding["route_origin"], "pm")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            req = self.rejection_request("TQ", "executor", pp, 2, binding["route"])
            out_state, (decision, _md) = st.resolve_quota_rejection_decision(self.host, empty_state(), req)
        self.assertEqual(decision["roles"]["executor"]["status"], "HOLD")
        self.assertIsNone(decision["roles"]["executor"]["binding"])
        self.assertTrue(decision["roles"]["executor"]["proposals"])

    def explicit_gpt_reviewer_decision(self, route_name=None, task="TR"):
        state = empty_state()
        state["pools"] = [pool("cursor", "loose"), pool("factory", "loose")]
        state["staffing"] = [staffing(task, "reviewer", raw_model="gpt-6.2-sol", route_name=route_name, route_explicit=route_name is not None)]
        req = staff_request(task=task, reviewer=role_spec())
        return resolve_staff(self.host, state, req), state, req

    def test_13_q6_one_same_model_reroute_then_awaiting_relay(self):
        prior, state, _ = self.explicit_gpt_reviewer_decision(task="TR")
        first = prior["roles"]["reviewer"]["binding"]
        self.assertEqual(first["route"], "cursor")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            req1 = self.rejection_request("TR", "reviewer", pp, 2, "cursor", ready=True)
            state1, (decision1, _) = st.resolve_quota_rejection_decision(self.host, state, req1)
            reroute = decision1["roles"]["reviewer"]
            self.assertEqual(reroute["status"], "OK")
            self.assertEqual(reroute["binding"]["route"], "factory")
            self.assertEqual(reroute["binding"]["redispatch_count"], 1)
            pp2 = Path(td) / "second.json"
            pp2.write_text(json.dumps(decision1), encoding="utf-8")
            req2 = self.rejection_request("TR", "reviewer", pp2, 3, "factory", ready=True)
            _state2, (decision2, _) = st.resolve_quota_rejection_decision(self.host, state1, req2)
            self.assertEqual(decision2["roles"]["reviewer"]["status"], "AWAITING_RELAY")

    def test_14_q7_user_chosen_route_never_switches_automatically(self):
        prior, state, _ = self.explicit_gpt_reviewer_decision(route_name="cursor", task="TU")
        binding = prior["roles"]["reviewer"]["binding"]
        self.assertEqual(binding["route_origin"], "user")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            req = self.rejection_request("TU", "reviewer", pp, 2, "cursor", ready=True)
            _out, (decision, _) = st.resolve_quota_rejection_decision(self.host, state, req)
        self.assertEqual(decision["roles"]["reviewer"]["status"], "AWAITING_RELAY")
        self.assertIsNone(decision["roles"]["reviewer"]["binding"])

    def test_15_q9_resume_clears_session_rejection_not_user_out(self):
        state = empty_state()
        state["pools"] = [
            pool("antigravity", "out", source="user", session_only=False),
            pool("cursor", "out", source="quota_rejection", session_only=True),
        ]
        state["redispatches"] = [{"task": "T", "role": "reviewer", "model_key": "gptsol", "effort": "high", "count": 1, "session_only": True, "last_sequence": 2}]
        req = mutation_request("resume", sequence=4)
        out, (_decision, _md) = st.resolve_resume_decision(self.host, state, req)
        self.assertIn(("antigravity", "out"), [(p["route"], p["state"]) for p in out["pools"]])
        self.assertNotIn("cursor", [p["route"] for p in out["pools"]])
        self.assertEqual(out["redispatches"], [])

    def test_16_q5_hard_allowlist_conflict_proposes_nearest_allowed_exact_effort(self):
        state = empty_state()
        state["constraints"] = [{"type": "allow_only_routes", "routes": ["claude", "devin"]}]
        state["staffing"] = [staffing("T5", "reviewer", raw_model="gemini-4-hydrogen", route_name="antigravity", route_explicit=True, effort="high")]
        req = staff_request(task="T5", reviewer=role_spec())
        decision = resolve_staff(self.host, state, req)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "HOLD")
        self.assertTrue(result["proposals"])
        self.assertEqual(result["proposals"][0]["route"], "devin")
        self.assertEqual(result["proposals"][0]["effort"], "high")

    def write_artifacts(self, td, host=None, state=None, decisions=(), tracker_extra="", reply_extra="", embed_summary=True):
        td = Path(td)
        host = host or self.host
        state = state if state is not None else empty_state()
        (td / "host.json").write_text(json.dumps(host), encoding="utf-8")
        (td / "state.json").write_text(json.dumps(state), encoding="utf-8")
        cmd = [
            sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "manifest-check",
            "--host", str(td / "host.json"), "--state", str(td / "state.json"),
            "--out-capability", str(td / "capability.md"), "--out-summary", str(td / "summary.md"),
            "--out-report", str(td / "report.json"),
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        parts = [(td / "summary.md").read_text(encoding="utf-8")] if embed_summary else []
        decision_paths = []
        for i, decision in enumerate(decisions):
            path = td / f"decision-{i}.json"
            path.write_text(json.dumps(decision), encoding="utf-8")
            decision_paths.append(path)
            reference = f"milestone-flow-decision: sequence={decision['sequence']} sha256={decision['decision_sha256']}\n"
            parts.append(reference + "\n" + "\n".join(decision.get("copy_blocks", {}).values()))
        if tracker_extra:
            parts.append(tracker_extra)
        (td / "tracker.md").write_text("\n".join(parts), encoding="utf-8")
        reply_parts = list(parts)
        if reply_extra:
            reply_parts.append(reply_extra)
        (td / "reply.md").write_text("\n".join(reply_parts), encoding="utf-8")
        return decision_paths

    def staged(self, *decisions):
        """Dispatch blocks a staging run appended to the tracker before these decisions were dispatched."""
        return "\n".join(b.rstrip("\n") for b in st.dispatch_blocks(list(decisions)).values()) + "\n"

    def validate_cli(self, td, decision_paths=(), expect=0, capability=True):
        td = Path(td)
        cmd = [
            sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "validate",
            "--host", str(td / "host.json"), "--state", str(td / "state.json"),
        ]
        if capability:
            cmd += ["--capability", str(td / "capability.md"), "--summary", str(td / "summary.md")]
        for path in decision_paths:
            cmd += ["--decision", str(path)]
        cmd += ["--tracker", str(td / "tracker.md"), "--reply", str(td / "reply.md")]
        run = subprocess.run(cmd, text=True, capture_output=True)
        self.assertEqual(run.returncode, expect, run.stdout + run.stderr)
        return run

    def test_17_capability_only_scan_applies_even_with_verbatim_summary(self):
        # Q1: the unmatched route is recorded once. A restated line updates the one record and keeps it
        # reported, and the generated summary names it once.
        def line(raw):
            return [{"raw": raw, "kind": "quota", "strength": "ranking"}]

        req1 = mutation_request("state_update", sequence=1, append_user_lines=line("windsurf is tight"),
                                upsert_unmatched=[{"name": "windsurf", "note": "no such route"}])
        state1, _ = st.resolve_state_update_decision(self.host, empty_state(), req1)
        req2 = mutation_request("state_update", sequence=2, append_user_lines=line("windsurf is still tight"),
                                upsert_unmatched=[{"name": "windsurf", "note": "still no such route"}],
                                mark_unmatched_reported=["windsurf"])
        state2, _ = st.resolve_state_update_decision(self.host, state1, req2)
        self.assertEqual(state2["unmatched"], [{"name": "windsurf", "reported": True, "note": "still no such route"}])
        with tempfile.TemporaryDirectory() as td:
            self.write_artifacts(td, state=state2)
            summary = (Path(td) / "summary.md").read_text(encoding="utf-8")
            self.assertIn('\nunmatched: [{"name":"windsurf","note":"still no such route","reported":true}]\n', summary)
            self.assertEqual(summary.count("windsurf"), 1)
            self.validate_cli(td, expect=0)
        # A second record of the same name is refused at generation rather than reported twice.
        doubled = copy.deepcopy(state2)
        doubled["unmatched"].append({"name": "windsurf", "reported": False, "note": "again"})
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "host.json").write_text(json.dumps(self.host), encoding="utf-8")
            (td / "state.json").write_text(json.dumps(doubled), encoding="utf-8")
            run = subprocess.run([
                sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "manifest-check",
                "--host", str(td / "host.json"), "--state", str(td / "state.json"),
                "--out-capability", str(td / "c.md"), "--out-summary", str(td / "s.md"), "--out-report", str(td / "r.json"),
            ], text=True, capture_output=True)
            self.assertEqual(run.returncode, 2, run.stderr)
            self.assertIn("duplicates name 'windsurf'", run.stderr)
            self.assertFalse((td / "s.md").exists())
        # Reply malformed forms and dot/hyphen drift fail even with the summary embedded verbatim.
        for bad, message in (("antigravity/gemini-4-hydrogen:xhigh @thread", "malformed binding-like form"),
                             ("antigravity/claude-opus-5-5:high @thread", "route-local dot/hyphen drift")):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as td:
                self.write_artifacts(td, state=state2, reply_extra=bad + "\n")
                run = self.validate_cli(td, expect=1)
                self.assertIn(message, run.stdout)

    def test_18_multi_task_validation_and_same_role_contradiction(self):
        d1, _ = self.reviewer_decision()
        ctx = {"model_key": "sonnet", "singleton": None, "maker": "Anthropic", "route": "claude", "channel": "session"}
        req2 = staff_request(task="T2", reviewer=role_spec(executor_context=ctx), sequence=2)
        d2 = resolve_staff(self.host, empty_state(), req2)
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, decisions=(d1, d2))
            self.validate_cli(td, paths, expect=0)
        req3 = staff_request(task="T1", reviewer=role_spec(executor_context=ctx), sequence=2)
        d3 = resolve_staff(self.host, empty_state(), req3)
        altered = copy.deepcopy(d3)
        alt = altered["roles"]["reviewer"]["proposals"][0]
        altered["roles"]["reviewer"]["binding"].update({k: alt[k] for k in ("route", "model", "effort", "channel", "tool", "maker", "model_key", "binding")})
        altered, _ = st.finalize_decision({k: v for k, v in altered.items() if k != "copy_blocks"})
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, decisions=(d1, altered))
            run = self.validate_cli(td, paths, expect=1)
            self.assertIn("contradictory active bindings", run.stdout)

    def test_19_malformed_alternative_queued_binding_forms_fail(self):
        bads = [
            "antigravity/gemini-4-hydrogen:xhigh @thread",
            "claude/opus:high @thread",
            "gemini-4-hydrogen:high @thread",
            "`antigravity/gemini-4-hydrogen:high` @thread",
            "antigravity/gemini-4-hydrogen:high medium @thread",
            "antigravity/gemini-4-hydrogen:thought_level",
        ]
        for bad in bads:
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as td:
                self.write_artifacts(td, reply_extra=bad + "\n")
                self.validate_cli(td, expect=1)

    def test_20_pool_precedence_and_tie_chain_exact(self):
        state = empty_state()
        state["pools"] = [
            pool("devin", "tight"),
            pool("devin", "normal", maker="OpenAI"),
            pool("devin", "loose", key="gptsol"),
        ]
        self.assertEqual(st.pool_state(state, "devin", "OpenAI", "gptsol"), "loose")
        self.assertEqual(st.pool_state(state, "devin", "OpenAI", "other"), "normal")
        self.assertEqual(st.pool_state(state, "devin", "Cognition", "swe"), "tight")
        self.assertEqual(st.pool_state(state, "devin", None, None), "tight")

        # Trailing order: price (null last), tier (null last), pool, session route, route order,
        # tool order, stable key. Each neighbour below ties on every earlier level and loses on one, with
        # keys and array positions chosen so that dropping or swapping any level reorders the list.
        def m(key, price, tier):
            return model(f"m-{key}", "Maker", key, price, tier)

        host = {
            "schema": st.HOST_SCHEMA,
            "source": "user-supplied",
            "session": {"route": "home", "model": "session-model", "effort": "high", "model_key": "sess",
                        "maker": "Maker", "price": 9, "tier": 9, "route_in_binding": True},
            "routes": [
                route("alpha", [tool("delegate_task", "thread", "effort", [
                    m("aa", 1, 1), m("bb", 2, 3), m("cc", 2, 2), m("dd", 2, 2), m("yy", 2, 2),
                    m("jj", 2, None), m("kk", None, 3), m("p1", 5, 2), m("p2", 5, 2),
                ]), tool("delegate_alt", "thread", "effort", [m("p3", 5, 2)])]),
                route("home", [tool("delegate_task", "thread", "effort", [m("zz", 2, 2), m("p1", 5, 2), m("p2", 5, 2)])]),
                route("gamma", [
                    tool("delegate_task", "thread", "effort", [m("xx", 2, 2), m("p2", 5, 2), m("p3", 5, 2)]),
                    tool("delegate_alt", "thread", "effort", [m("wb", 2, 2), m("wa", 2, 2), m("vv", 2, 2)]),
                ]),
            ],
        }
        self.assertEqual(st.validate_host(host), [])
        chain = empty_state()
        chain["pools"] = [
            pool("alpha", "tight", key="aa"), pool("alpha", "tight", key="bb"), pool("alpha", "normal", key="cc"),
            pool("alpha", "loose", key="dd"), pool("alpha", "loose", key="jj"), pool("alpha", "loose", key="kk"),
            pool("alpha", "loose", key="p1"),
        ]
        spec = role_spec(required=True, minimum_tier=1, adequacy_overrides={"include_model_keys": ["jj"], "exclude_model_keys": []})
        result, ordered = st.select_automatic_delegate(host, chain, spec, "executor", "T20")
        self.assertEqual(result["binding"]["model_key"], "aa")
        self.assertEqual([(p["model_key"], p["route"], p["tool"]) for p in ordered], [
            ("aa", "alpha", "delegate_task"),  # price 1 beats tier, pool
            ("bb", "alpha", "delegate_task"),  # tier 3 beats a looser pool
            ("dd", "alpha", "delegate_task"),  # loose before normal, against key order
            ("cc", "alpha", "delegate_task"),
            ("zz", "home", "delegate_task"),   # session route before a lower route index
            ("yy", "alpha", "delegate_task"),  # route order before key order
            ("xx", "gamma", "delegate_task"),  # tool order before key order
            ("vv", "gamma", "delegate_alt"),   # stable key, against array order
            ("wa", "gamma", "delegate_alt"),
            ("wb", "gamma", "delegate_alt"),
            ("jj", "alpha", "delegate_task"),  # null tier after numeric tiers despite a loose pool
            ("p1", "alpha", "delegate_task"),  # placement pool before the session-route tie
            ("p2", "home", "delegate_task"),   # session route before a lower route index
            ("p3", "alpha", "delegate_alt"),   # route order before tool order
            ("kk", "alpha", "delegate_task"),  # null price after numeric prices despite tier 3 and a loose pool
        ])

    def test_21_host_b_c_d_portability(self):
        fixed = copy.deepcopy(self.host)
        fixed["routes"] = [route("fixed", [tool("worker", "thread", None, [model("fixed-model", "Maker", "fixed", 1, 1, ())], takes_model=False)])]
        decision, _ = self.reviewer_decision(host=fixed, minimum_tier=1)
        self.assertEqual(decision["roles"]["reviewer"]["binding"]["effort"], "n/a")
        self.assertNotIn("model", decision["roles"]["reviewer"]["payload"]["host"] or {})
        no_routes = copy.deepcopy(fixed)
        no_routes["routes"] = []
        executor = role_spec(required=True, channels=("session",), session_fit=True, work_larger_than_brief=False)
        req = staff_request(executor=executor, reviewer=role_spec(required=False))
        decision2 = resolve_staff(no_routes, empty_state(), req)
        self.assertEqual(decision2["roles"]["executor"]["status"], "OK")
        self.assertTrue(decision2["roles"]["executor"]["binding"]["session"])
        state = empty_state()
        state["constraints"] = [{"type": "allow_delegation", "value": False}]
        executor3 = role_spec(required=True, channels=("thread",), session_fit=False, work_larger_than_brief=True)
        req3 = staff_request(executor=executor3, reviewer=role_spec(required=False))
        decision3 = resolve_staff(self.host, state, req3)
        self.assertEqual(decision3["roles"]["executor"]["status"], "HOLD")
        self.assertIn("manual relay/handoff", decision3["roles"]["executor"].get("handoff_instruction", ""))
        self.assertIn("manual relay/handoff", decision3["copy_blocks"]["decision-summary"])

    def test_22_record_and_learning_is_explicit_request_adjustment(self):
        spec = role_spec(minimum_tier=3)
        spec["adequacy_overrides"]["include_model_keys"] = ["sonnet"]
        req = staff_request(reviewer=spec)
        before = empty_state()
        decision = resolve_staff(self.host, before, req)
        self.assertEqual(decision["input_state"], decision["output_state"])
        self.assertEqual(decision["role_context"]["reviewer"]["minimum_tier"], 3)
        self.assertEqual(decision["role_context"]["reviewer"]["adequacy_overrides"]["include_model_keys"], ["sonnet"])

    def test_23_incomplete_real_catalog_conservative_coverage(self):
        # T3-like catalog: every delegate model lists only its id, so maker, key, price and tier are null,
        # and two routes omit entries. Nothing is selected automatically and the coverage gap is documented.
        host = copy.deepcopy(self.host)
        for r in host["routes"]:
            if r["id"] == "cursor":
                r["complete"] = False
                r["omitted_count"] = 2
            if r["id"] == "antigravity":
                r["complete"] = False
                r["omitted_count"] = 1
            for t in r["tools"]:
                for m in t["models"]:
                    m.update(maker=None, model_key=None, price=None, tier=None)
        self.assertEqual(st.validate_host(host), [])
        decision, _ = self.reviewer_decision(host=host, minimum_tier=2)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "ASK_USER")
        self.assertIsNone(result["binding"])
        self.assertIn("unknown-tier/incomplete", result["reason"])
        self.assertTrue(result["proposals"])
        self.assertTrue(all(p["tier"] is None and p.get("tier_unknown") is True for p in result["proposals"]))
        with tempfile.TemporaryDirectory() as td:
            self.write_artifacts(td, host=host)
            summary = (Path(td) / "summary.md").read_text(encoding="utf-8")
            limits = [line for line in summary.splitlines() if line.startswith("coverage_limits: ")]
            self.assertEqual(limits, ['coverage_limits: [{"omitted_count":1,"route":"antigravity"},{"omitted_count":2,"route":"cursor"}]'])
            self.validate_cli(td, expect=0)

    def test_24_schema_conflict_ambiguity_and_hash_failures(self):
        self.assertTrue(st.validate_host({"schema": "wrong"}))
        state = empty_state()
        state["pools"] = [pool("devin", "tight"), pool("devin", "loose")]
        self.assertTrue(st.validate_state(state, self.host))
        state2 = empty_state()
        state2["staffing"] = [staffing("T", "reviewer", raw_model="gpt-6.2-sol")]
        # gpt-6.2-sol shares one key, so use two distinct null-key exact spellings for ambiguity.
        host = copy.deepcopy(self.host)
        for r in host["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    if m["id"] == "gpt-6.2-sol":
                        m["model_key"] = None
        state2["staffing"] = [staffing("T", "reviewer", raw_model="gpt-6.2-sol")]
        req = staff_request(task="T", reviewer=role_spec())
        decision = resolve_staff(host, state2, req)
        self.assertEqual(decision["roles"]["reviewer"]["status"], "ASK_USER")
        decision["decision_sha256"] = "0" * 64
        self.assertTrue(st.validate_decision_object(decision))

    def test_25_ready_review_awaiting_relay_unready_and_production_hold(self):
        prior, state, _ = self.explicit_gpt_reviewer_decision(task="T25")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            ready = self.rejection_request("T25", "reviewer", pp, 2, "cursor", ready=True)
            _s1, (d_ready, _) = st.resolve_quota_rejection_decision(self.host, state, ready)
            self.assertEqual(d_ready["roles"]["reviewer"]["status"], "OK")  # first reroute succeeds
            pp2 = Path(td) / "prior2.json"
            pp2.write_text(json.dumps(d_ready), encoding="utf-8")
            unready = self.rejection_request("T25", "reviewer", pp2, 3, "factory", ready=False)
            _s2, (d_unready, _) = st.resolve_quota_rejection_decision(self.host, _s1, unready)
            self.assertEqual(d_unready["roles"]["reviewer"]["status"], "HOLD")
        prior_exec, _ = self.make_delegate_executor_decision(task="TP")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior_exec), encoding="utf-8")
            req = self.rejection_request("TP", "executor", pp, 2, prior_exec["roles"]["executor"]["binding"]["route"], ready=None)
            _s, (d_exec, _) = st.resolve_quota_rejection_decision(self.host, empty_state(), req)
            self.assertEqual(d_exec["roles"]["executor"]["status"], "HOLD")

    def test_26_session_overlay_same_specificity_and_resume_reveal(self):
        state = empty_state()
        state["pools"] = [
            pool("cursor", "loose", source="user", session_only=False),
            pool("cursor", "out", source="quota_rejection", session_only=True),
        ]
        self.assertFalse(st.validate_state(state, self.host))
        self.assertEqual(st.pool_state(state, "cursor", None, None), "out")
        out, _ = st.resolve_resume_decision(self.host, state, mutation_request("resume", sequence=9))
        self.assertEqual(st.pool_state(out, "cursor", None, None), "loose")

    def test_27_null_key_singleton_identity_limits(self):
        host = copy.deepcopy(self.host)
        for r in host["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    if m["id"] == "gpt-6.2-sol":
                        m["model_key"] = None
        state = empty_state()
        state["staffing"] = [staffing("T", "reviewer", raw_model="gpt-6.2-sol", route_name="cursor", route_explicit=True)]
        req = staff_request(task="T", reviewer=role_spec())
        decision = resolve_staff(host, state, req)
        self.assertEqual(decision["roles"]["reviewer"]["status"], "OK")
        self.assertIsNotNone(decision["roles"]["reviewer"]["binding"]["singleton"])
        state2 = empty_state()
        state2["staffing"] = [staffing("T", "reviewer", raw_model="gpt-6.2-sol")]
        decision2 = resolve_staff(host, state2, req)
        self.assertEqual(decision2["roles"]["reviewer"]["status"], "ASK_USER")

        # A unique global null-key match resolves without an explicit route.
        unique = copy.deepcopy(host)
        for r in unique["routes"]:
            if r["id"] != "cursor":
                for t in r["tools"]:
                    t["models"] = [m for m in t["models"] if m["id"] != "gpt-6.2-sol"]
        decision3 = resolve_staff(unique, state2, req)
        self.assertEqual(decision3["roles"]["reviewer"]["status"], "OK")
        self.assertEqual(decision3["roles"]["reviewer"]["binding"]["singleton"],
                         {"route": "cursor", "tool": "delegate_task", "model": "gpt-6.2-sol"})
        self.assertEqual(decision3["roles"]["reviewer"]["binding"]["route_origin"], "pm")

        # Automatic grouping: the same null-key spelling on cursor and factory stays two identities.
        pools = empty_state()
        pools["pools"] = [pool("cursor", "loose"), pool("factory", "normal")]
        others = {"include_model_keys": [], "exclude_model_keys": ["hydrogen", "gptsol"]}
        prior, _ = self.reviewer_decision(host=host, state=pools, minimum_tier=3, adequacy_overrides=others)
        result = prior["roles"]["reviewer"]
        self.assertEqual(result["binding"]["singleton"], {"route": "cursor", "tool": "delegate_task", "model": "gpt-6.2-sol"})
        self.assertEqual(result["binding"]["route_origin"], "pm")
        self.assertEqual((result["proposals"][0]["route"], result["proposals"][0]["model"]), ("factory", "gpt-6.2-sol"))
        self.assertIsNotNone(result["proposals"][0]["singleton"])

        # No automatic cross-route reroute: a keyed model in the same placement reroutes onto factory's
        # normal pool, but the null-key one awaits relay.
        keyed, _ = self.reviewer_decision(state=pools, minimum_tier=3,
                                          adequacy_overrides={"include_model_keys": [], "exclude_model_keys": ["hydrogen"]})
        for h, d, status in ((self.host, keyed, "OK"), (host, prior, "AWAITING_RELAY")):
            self.assertEqual((d["roles"]["reviewer"]["binding"]["route"], d["roles"]["reviewer"]["binding"]["model"]),
                             ("cursor", "gpt-6.2-sol"))
            with self.subTest(status=status), tempfile.TemporaryDirectory() as td:
                pp = Path(td) / "prior.json"
                pp.write_text(json.dumps(d), encoding="utf-8")
                rej = self.rejection_request("T1", "reviewer", pp, 2, "cursor", ready=True)
                _out, (after, _) = st.resolve_quota_rejection_decision(h, pools, rej)
                self.assertEqual(after["roles"]["reviewer"]["status"], status)
                if status == "OK":
                    self.assertEqual(after["roles"]["reviewer"]["binding"]["route"], "factory")
                else:
                    self.assertIsNone(after["roles"]["reviewer"]["binding"])

    def test_28_mixed_combined_partial_and_pending_executor(self):
        executor = role_spec(required=True, channels=("session",), session_fit=True, work_larger_than_brief=False)
        reviewer = role_spec(required=True, channels=("thread",), minimum_tier=99)
        req = staff_request(executor=executor, reviewer=reviewer)
        host = copy.deepcopy(self.host)
        for r in host["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    if m["id"] == "auto":
                        m["tier"] = 0
        decision = resolve_staff(host, empty_state(), req)
        self.assertEqual(decision["status"], "PARTIAL")
        self.assertEqual(decision["roles"]["reviewer"]["status"], "HOLD")
        executor2 = role_spec(required=True, channels=("thread",), minimum_tier=99, session_fit=False, work_larger_than_brief=True)
        req2 = staff_request(executor=executor2, reviewer=reviewer)
        decision2 = resolve_staff(host, empty_state(), req2)
        self.assertEqual(decision2["roles"]["reviewer"]["status"], "PENDING_EXECUTOR")

    def test_29_hard_constraints_session_pool_price_and_routeless_binding(self):
        state = empty_state()
        state["pools"] = [pool("claude", "tight"), pool("antigravity", "loose")]
        executor = role_spec(required=True, channels=("session", "thread"), session_fit=True, work_larger_than_brief=True)
        req = staff_request(executor=executor, reviewer=role_spec(required=False))
        cost_host = copy.deepcopy(self.host)
        cost_host["session"]["price"] = 1
        cost_host["session"]["model_key"] = "session-singleton"
        decision = resolve_staff(cost_host, state, req)
        self.assertTrue(decision["roles"]["executor"]["binding"]["session"])
        routeless = copy.deepcopy(cost_host)
        routeless["session"]["route"] = None
        routeless["session"]["route_in_binding"] = False
        routeless["routes"] = []
        decision2 = resolve_staff(routeless, empty_state(), req)
        self.assertNotIn("/", decision2["roles"]["executor"]["binding"]["binding"])
        state2 = empty_state()
        state2["constraints"] = [{"type": "exclude_maker", "maker": "Anthropic"}]
        decision3 = resolve_staff(self.host, state2, req)
        self.assertEqual(decision3["roles"]["executor"]["status"], "OK")
        self.assertFalse(decision3["roles"]["executor"]["binding"]["session"])
        self.assertNotEqual(decision3["roles"]["executor"]["binding"]["maker"], "Anthropic")

    def test_30_validation_schema_payload_and_price_inconsistency_failures(self):
        host = copy.deepcopy(self.host)
        for r in host["routes"]:
            for t in r["tools"]:
                t["payload_fields"]["effort"] = "options.static"
        self.assertTrue(st.validate_host(host))
        host2 = copy.deepcopy(self.host)
        for r in host2["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    if m.get("model_key") == "opus":
                        m["price"] = 1 if r["id"] == "factory" else 4
        self.assertTrue(st.validate_host(host2))

    def test_31_validate_route_local_dot_drift_and_exact_summary(self):
        with tempfile.TemporaryDirectory() as td:
            self.write_artifacts(td, reply_extra="factory/claude-opus-5.5:high @thread\n")
            run = self.validate_cli(td, expect=1)
            self.assertTrue("drift" in run.stdout or "malformed binding-like" in run.stdout)
        with tempfile.TemporaryDirectory() as td:
            self.write_artifacts(td)
            self.validate_cli(td, expect=0)

    def test_32_reviewer_fallback_independence_precedes_price(self):
        state = empty_state()
        state["constraints"] = [{"type": "allow_only_routes", "routes": ["claude", "devin", "factory"]}]
        state["staffing"] = [staffing("T32", "reviewer", raw_model="gemini-4-hydrogen", route_name="antigravity", route_explicit=True, effort="high")]
        req = staff_request(task="T32", reviewer=role_spec())
        decision = resolve_staff(self.host, state, req)
        proposals = decision["roles"]["reviewer"]["proposals"]
        self.assertTrue(proposals)
        makers = [p["maker"] for p in proposals]
        self.assertNotEqual(makers[0], "Anthropic")

    def test_33_null_key_multi_route_collision_and_unique_resolution(self):
        host = copy.deepcopy(self.host)
        # Keep only cursor auto duplicated as null-key singleton on a second route.
        auto2 = model("auto", None, None, None, None, ())
        host["routes"][1]["tools"][0]["models"].append(auto2)
        state = empty_state()
        state["staffing"] = [staffing("T", "reviewer", raw_model="auto")]
        req = staff_request(task="T", reviewer=role_spec(minimum_tier=1))
        decision = resolve_staff(host, state, req)
        self.assertEqual(decision["roles"]["reviewer"]["status"], "ASK_USER")
        state2 = empty_state()
        state2["staffing"] = [staffing("T", "reviewer", raw_model="auto", route_name="cursor", route_explicit=True)]
        decision2 = resolve_staff(host, state2, req)
        self.assertEqual(decision2["roles"]["reviewer"]["status"], "OK")

    def test_34_session_staffing_hostd_fallback_sibling_lineage_redispatch_init(self):
        state = empty_state()
        state["staffing"] = [staffing("T1", "executor", channel="session")]
        executor = role_spec(required=True, channels=("session",), session_fit=False, work_larger_than_brief=False)
        req = staff_request(executor=executor, reviewer=role_spec(required=False))
        decision = resolve_staff(self.host, state, req)
        self.assertTrue(decision["roles"]["executor"]["binding"]["session"])
        self.assertEqual(decision["roles"]["executor"]["binding"]["redispatch_count"], 0)
        combined = staff_request(executor=role_spec(required=True, channels=("thread",), session_fit=False, work_larger_than_brief=True), reviewer=role_spec(required=True))
        prior = resolve_staff(self.host, empty_state(), combined)
        role = "reviewer" if prior["roles"]["reviewer"]["status"] == "OK" else "executor"
        binding = prior["roles"][role]["binding"]
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            reqx = self.rejection_request("T1", role, pp, 2, binding["route"], ready=(role == "reviewer"))
            _out, (rej, _) = st.resolve_quota_rejection_decision(self.host, empty_state(), reqx)
            if rej.get("sibling_effect"):
                self.assertIn(rej["sibling_effect"]["disposition"], {"unaffected", "invalidated"})

    def test_35_lineage_validates_and_tamper_fails(self):
        prior, state, _ = self.explicit_gpt_reviewer_decision(task="TL")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior-outside.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            req = self.rejection_request("TL", "reviewer", pp, 2, "cursor", ready=True)
            state1, (rej, _) = st.resolve_quota_rejection_decision(self.host, state, req)
            reqr = mutation_request("resume", sequence=3)
            state2, (res, _) = st.resolve_resume_decision(self.host, state1, reqr)
            paths = self.write_artifacts(td, state=state2, decisions=(prior, rej, res), tracker_extra=self.staged(prior))
            self.validate_cli(td, paths, expect=0)
        def reseal(decision):
            sealed, _ = st.finalize_decision({k: v for k, v in decision.items() if k != "copy_blocks"})
            return sealed

        # Resealed tampers: each decision hash is valid, so only the lineage checks can catch them.
        tampered_request = copy.deepcopy(res)
        tampered_request["request"]["sequence"] = 99
        tampered_prior = copy.deepcopy(rej)
        tampered_prior["inputs"]["prior_decision_sha256"] = "0" * 64
        for chain in ((prior, rej, reseal(tampered_request)),
                      (prior, reseal(tampered_prior), res)):
            with tempfile.TemporaryDirectory() as td:
                paths = self.write_artifacts(td, state=state2, decisions=chain)
                self.validate_cli(td, paths, expect=1)

    def test_36_executor_fallback_unknown_incomplete_and_session_mismatch(self):
        host = copy.deepcopy(self.host)
        for r in host["routes"]:
            r["complete"] = False
            r["omitted_count"] = 1
            for t in r["tools"]:
                t["models"] = []
        executor = role_spec(required=True, channels=("thread",), session_fit=False, work_larger_than_brief=True)
        req = staff_request(executor=executor, reviewer=role_spec(required=False))
        decision = resolve_staff(host, empty_state(), req)
        self.assertEqual(decision["roles"]["executor"]["status"], "ASK_USER")
        state = empty_state()
        state["staffing"] = [staffing("T1", "executor", raw_model="not-session", channel="session")]
        decision2 = resolve_staff(self.host, state, req)
        self.assertEqual(decision2["roles"]["executor"]["status"], "HOLD")
        state3 = empty_state()
        state3["staffing"] = [staffing("T1", "executor", channel="session", effort="medium")]
        req3 = staff_request(executor=role_spec(required=True, channels=("session",), minimum_tier=99, effort="high"), reviewer=role_spec(required=False))
        decision3 = resolve_staff(self.host, state3, req3)
        self.assertEqual(decision3["roles"]["executor"]["status"], "OK")
        self.assertIn("explicit_session_override", decision3["roles"]["executor"]["warnings"])
        state4 = empty_state()
        state4["staffing"] = [staffing("T1", "executor", channel="session", effort="low")]
        decision4 = resolve_staff(self.host, state4, req3)
        self.assertEqual(decision4["roles"]["executor"]["status"], "HOLD")

        # Explicit session route mismatch, including a null route, is HOLD; the matching route is the control.
        for route_name, status in (("devin", "HOLD"), (None, "HOLD"), ("claude", "OK")):
            with self.subTest(route=route_name):
                state5 = empty_state()
                state5["staffing"] = [staffing("T1", "executor", channel="session", route_name=route_name, route_explicit=True)]
                result = resolve_staff(self.host, state5, req3)["roles"]["executor"]
                self.assertEqual(result["status"], status)
                if status == "HOLD":
                    self.assertEqual(result["reason"], "explicit route differs from session route")
                    self.assertIsNone(result["binding"])
                else:
                    self.assertEqual(result["binding"]["route_origin"], "user")

        # Route-less host fallback. Effort-only staffing is not an explicit model choice, so a tier-1 session
        # stays inadequate for tier 2; an unknown model has no delegate. Both HOLD with a complete
        # catalog and ASK_USER when the route omits entries.
        def routeless(complete):
            return {
                "schema": st.HOST_SCHEMA,
                "source": "user-supplied",
                "session": {"route": None, "model": "session-model", "effort": "medium", "model_key": "sess",
                            "maker": "Maker", "price": 1, "tier": 1, "route_in_binding": False},
                "routes": [route(None, [tool("delegate_task", "thread", "effort", [model("other-model", "Other", "other", 1, 1)])],
                                 complete=complete, omitted=0 if complete else 1, route_in_binding=False)],
            }

        fallback = role_spec(required=True, minimum_tier=2, channels=("session", "thread"), session_fit=True, work_larger_than_brief=False)
        req6 = staff_request(task="T36", executor=fallback, reviewer=role_spec(required=False))
        for complete, status in ((True, "HOLD"), (False, "ASK_USER")):
            for entry in (staffing("T36", "executor", effort="medium"), staffing("T36", "executor", raw_model="missing-model")):
                with self.subTest(complete=complete, entry=entry):
                    state6 = empty_state()
                    state6["staffing"] = [entry]
                    result = resolve_staff(routeless(complete), state6, req6)["roles"]["executor"]
                    self.assertEqual(result["status"], status)
                    self.assertIsNone(result["binding"])
                    if status == "HOLD":
                        self.assertIn("handoff_instruction", result)
        adequate_session = role_spec(required=True, minimum_tier=1, channels=("session", "thread"), session_fit=True, work_larger_than_brief=False)
        state7 = empty_state()
        state7["staffing"] = [staffing("T36", "executor", effort="medium")]
        decision7 = resolve_staff(routeless(False), state7, staff_request(task="T36", executor=adequate_session, reviewer=role_spec(required=False)))
        self.assertTrue(decision7["roles"]["executor"]["binding"]["session"])

    def test_37_validation_scan_accepts_comparative_prose_and_decision_exact_ids(self):
        good = "claude uses claude-opus-5-5; antigravity uses claude-opus-5.5\nreasoning: high\n"
        decision, _ = self.reviewer_decision()
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, decisions=(decision,), reply_extra=good)
            self.validate_cli(td, paths, expect=0)
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, decisions=(decision,), reply_extra="factory/claude-opus-5.5:high @thread\n")
            self.validate_cli(td, paths, expect=1)

    def test_38_user_reset_clears_covered_rejection_overlay_and_preserves_history(self):
        state = empty_state()
        state["pools"] = [
            pool("cursor", "out", source="quota_rejection", session_only=True),
            pool("factory", "out", source="quota_rejection", session_only=True),
        ]
        req = mutation_request(
            "state_update", sequence=5,
            append_user_lines=[{"raw": "cursor normal again", "kind": "quota", "strength": "ranking"}],
            upsert_pools=[{"route": "cursor", "maker": None, "model_key": None, "state": "normal", "note": "cursor normal again"}],
        )
        out, _decision = st.resolve_state_update_decision(self.host, state, req)
        self.assertEqual(st.pool_state(out, "cursor", None, None), "normal")
        self.assertEqual(st.pool_state(out, "factory", None, None), "out")
        self.assertEqual(out["user_lines"][-1]["raw"], "cursor normal again")

    def test_39_ultrathink_ranks_above_max_none_off_never_fallback(self):
        self.assertGreater(st.CANONICAL_EFFORT_RANKS["ultrathink"], st.CANONICAL_EFFORT_RANKS["max"])
        host = copy.deepcopy(self.host)
        for r in host["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    m["effort_values"] = ["none", "off"]
        decision, _ = self.reviewer_decision(host=host, effort="low")
        self.assertNotEqual(decision["roles"]["reviewer"]["status"], "OK")

    def test_40_state_update_bootstrap_replace_upsert_clear_and_reported_flag(self):
        state = empty_state()
        req = mutation_request(
            "state_update", sequence=1,
            append_user_lines=[{"raw": "devin loose", "kind": "quota", "strength": "ranking"}],
            upsert_pools=[{"route": "devin", "maker": None, "model_key": None, "state": "loose", "note": "devin loose"}],
            upsert_unmatched=[{"name": "windsurf", "note": "no such route"}],
        )
        out, _ = st.resolve_state_update_decision(self.host, state, req)
        self.assertEqual(st.pool_state(out, "devin", None, None), "loose")
        req2 = mutation_request("state_update", sequence=2, mark_unmatched_reported=["windsurf"])
        out2, _ = st.resolve_state_update_decision(self.host, out, req2)
        self.assertTrue(out2["unmatched"][0]["reported"])
        req3 = mutation_request(
            "state_update", sequence=3,
            upsert_unmatched=[{"name": "windsurf", "note": "renamed note"}],
            clear_user_pool_scopes=[{"route": "devin", "maker": None, "model_key": None}],
        )
        out3, _ = st.resolve_state_update_decision(self.host, out2, req3)
        self.assertTrue(out3["unmatched"][0]["reported"])
        self.assertEqual(st.pool_state(out3, "devin", None, None), "unstated")

        # Non-null set_constraints / set_staffing replace the whole current array;
        # an omitted field leaves its array unchanged, and [] is a full retraction.
        first_constraints = [{"type": "exclude_route", "route": "cursor"}, {"type": "exclude_maker", "maker": "OpenAI"}]
        first_staffing = [staffing("T1", "reviewer", raw_model="gpt-6.2-sol"), staffing("T2", "executor", effort="high")]
        req4 = mutation_request("state_update", sequence=4, set_constraints=first_constraints, set_staffing=first_staffing)
        out4, _ = st.resolve_state_update_decision(self.host, out3, req4)
        self.assertEqual((out4["constraints"], out4["staffing"]), (first_constraints, first_staffing))
        new_constraints = [{"type": "allow_only_routes", "routes": ["claude", "devin"]}]
        new_staffing = [staffing("T3", "reviewer", raw_model="swe-2-1", route_name="devin", route_explicit=True)]
        req5 = mutation_request("state_update", sequence=5, set_constraints=new_constraints, set_staffing=new_staffing)
        out5, _ = st.resolve_state_update_decision(self.host, out4, req5)
        self.assertEqual(out5["constraints"], new_constraints)
        self.assertEqual(out5["staffing"], new_staffing)
        self.assertEqual({k: out5[k] for k in ("user_lines", "unmatched", "pools", "redispatches")},
                         {k: out4[k] for k in ("user_lines", "unmatched", "pools", "redispatches")})
        req6 = mutation_request("state_update", sequence=6, set_staffing=[])
        out6, _ = st.resolve_state_update_decision(self.host, out5, req6)
        self.assertEqual(out6["staffing"], [])
        self.assertEqual(out6["constraints"], new_constraints)
        req7 = mutation_request("state_update", sequence=7, set_constraints=[])
        out7, _ = st.resolve_state_update_decision(self.host, out6, req7)
        self.assertEqual(out7["constraints"], [])
        self.assertEqual(out7["staffing"], [])

    def test_41_channel_preference_nested_payload_fixed_model_and_na_validation(self):
        state = empty_state()
        state["pools"] = [pool("claude", "loose"), pool("antigravity", "loose")]
        spec = role_spec(channels=("subagent", "thread"), minimum_tier=2)
        req = staff_request(reviewer=spec)
        decision = resolve_staff(self.host, state, req)
        result = decision["roles"]["reviewer"]
        if result["binding"]["channel"] == "subagent":
            self.assertEqual(result["binding"]["route"], "claude")
        payload = result["payload"]["host"]
        if payload:
            self.assertIn("options", payload)
        fixed = copy.deepcopy(self.host)
        fixed["routes"] = [route("fixed", [tool("worker", "thread", None, [model("fixed-model", "Maker", "fixed", 1, 1, ())], takes_model=False)])]
        decision2, _ = self.reviewer_decision(host=fixed, minimum_tier=1)
        self.assertEqual(decision2["roles"]["reviewer"]["binding"]["effort"], "n/a")
        self.assertNotIn("model", decision2["roles"]["reviewer"]["payload"]["host"] or {})
        self.assertIs(decision2["roles"]["reviewer"]["payload"]["logical"].get("model_implicit"), True)

    def test_42_effort_scoped_and_shared_pool_keys_are_rejected(self):
        state = empty_state()
        bad = pool("devin", "tight")
        bad["effort"] = "high"
        state["pools"] = [bad]
        self.assertTrue(st.validate_state(state, self.host))
        req = mutation_request(
            "state_update", sequence=1,
            upsert_pools=[{"route": "devin", "maker": None, "model_key": None, "state": "loose", "effort": "high"}],
        )
        self.assertTrue(st.validate_request(req))
        state2 = empty_state()
        state2["shared_pools"] = []
        self.assertTrue(st.validate_state(state2, self.host))

    def test_43_reviewer_aware_executor_tie_break_and_absence_with_explicit_reviewer(self):
        host = {
            "schema": st.HOST_SCHEMA,
            "source": "tie fixture",
            "session": {"route": "hub", "model": "hub-model", "effort": "n/a", "model_key": "hub", "maker": "Hub", "price": 1, "tier": 1, "route_in_binding": True},
            "routes": [route("hub", [tool("delegate_task", "thread", "effort", [
                model("exec-a", "Anthropic", "execa", 2, 2),
                model("exec-b", "Google", "execb", 2, 2),
                model("review-c", "Anthropic", "reviewc", 3, 3),
            ])])],
        }
        # exec-a and exec-b tie on price/tier/pool; exec-a wins the stable id tie. Only review-c
        # is an adequate reviewer, and it shares exec-a's maker, so the key must pick exec-b.
        executor = role_spec(required=True, channels=("thread",), minimum_tier=2, session_fit=False, work_larger_than_brief=True)
        reviewer = role_spec(required=True, channels=("thread",), minimum_tier=3)
        req = staff_request(executor=executor, reviewer=reviewer)
        decision = resolve_staff(host, empty_state(), req)
        self.assertEqual(decision["roles"]["executor"]["binding"]["model"], "exec-b")
        self.assertEqual(decision["roles"]["reviewer"]["binding"]["model"], "review-c")
        # The key is absent with an explicit reviewer entry (model or constraint-only) and for
        # executor-only requests, so the stable id tie decides.
        for entry in (staffing("T1", "reviewer", raw_model="review-c"),
                      staffing("T1", "reviewer", route_name="hub", route_explicit=True)):
            state = empty_state()
            state["staffing"] = [entry]
            decision2 = resolve_staff(host, state, req)
            self.assertEqual(decision2["roles"]["executor"]["binding"]["model"], "exec-a", entry)
        solo = staff_request(executor=executor, reviewer=role_spec(required=False))
        self.assertEqual(resolve_staff(host, empty_state(), solo)["roles"]["executor"]["binding"]["model"], "exec-a")

    def test_44_quota_rejection_last_sequence_recomputes_in_validation(self):
        prior, state, _ = self.explicit_gpt_reviewer_decision(task="T44")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior-outside.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            req = self.rejection_request("T44", "reviewer", pp, 7, "cursor", ready=True)
            state1, (rej, _) = st.resolve_quota_rejection_decision(self.host, state, req)
            self.assertEqual(state1["redispatches"][0]["last_sequence"], 7)
            paths = self.write_artifacts(td, state=state1, decisions=(prior, rej), tracker_extra=self.staged(prior))
            self.validate_cli(td, paths, expect=0)
            tampered = copy.deepcopy(rej)
            tampered["output_state"]["redispatches"][0]["last_sequence"] = 8
            tampered, _ = st.finalize_decision({k: v for k, v in tampered.items() if k != "copy_blocks"})
            paths = self.write_artifacts(td, state=state1, decisions=(prior, tampered))
            self.validate_cli(td, paths, expect=1)

    def test_45_constraint_only_explicit_executor_uses_full_session_automatic_logic(self):
        state = empty_state()
        state["staffing"] = [staffing("T45", "executor")]
        executor = role_spec(
            required=True,
            minimum_tier=2,
            channels=("session", "thread"),
            session_fit=True,
            work_larger_than_brief=False,
        )
        reviewer = role_spec(required=False)
        decision = resolve_staff(self.host, state, staff_request(task="T45", executor=executor, reviewer=reviewer))
        binding = decision["roles"]["executor"]["binding"]
        self.assertTrue(binding["session"])
        self.assertEqual(binding["model"], "claude-sonnet-5-5")
        self.assertEqual(binding["effort_origin"], "session")

        state["staffing"] = [staffing("T45", "executor", effort="high")]
        decision2 = resolve_staff(self.host, state, staff_request(task="T45", executor=executor, reviewer=reviewer))
        binding2 = decision2["roles"]["executor"]["binding"]
        self.assertFalse(binding2["session"])
        self.assertEqual(binding2["effort"], "high")
        self.assertEqual(binding2["effort_origin"], "user")
        self.assertNotIn("nearest_effort", decision2["roles"]["executor"]["warnings"])

    def test_46_unscoped_explicit_identity_out_on_explicit_route_is_hold_not_ask(self):
        state = empty_state()
        state["pools"] = [pool("claude", "out", key="hydrogen", source="user")]
        state["staffing"] = [staffing("T46", "reviewer", raw_model="gemini-4-hydrogen", route_name="claude", route_explicit=True)]
        req = staff_request(task="T46", reviewer=role_spec())
        decision = resolve_staff(self.host, state, req)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "HOLD")
        self.assertIn("out", result["reason"])
        self.assertTrue(result["proposals"])
        self.assertNotEqual(result["proposals"][0]["route"], "claude")

    def test_47_resume_validation_preserves_non_session_redispatch_entries(self):
        input_state = empty_state()
        input_state["redispatches"] = [
            {"task": "T47", "role": "reviewer", "model_key": "sonnet", "effort": "high", "count": 1, "session_only": True, "last_sequence": 1},
            {"task": "T47", "role": "reviewer", "model_key": "opus", "effort": "high", "count": 1, "session_only": False, "last_sequence": 1},
        ]
        req = mutation_request("resume", sequence=2)
        output_state, (decision, _md) = st.resolve_resume_decision(self.host, input_state, req)
        self.assertEqual(len(output_state["redispatches"]), 1)
        self.assertEqual(output_state["redispatches"][0]["model_key"], "opus")
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, state=output_state, decisions=(decision,))
            self.validate_cli(td, paths, expect=0)

    def test_48_explicit_fallback_proposals_use_filled_effective_exact_effort(self):
        state = empty_state()
        state["pools"] = [pool("antigravity", "out", key="sonnet", source="user")]
        state["staffing"] = [staffing("T48", "reviewer", raw_model="claude-sonnet-5.5", route_name="antigravity", route_explicit=True)]
        req = staff_request(task="T48", reviewer=role_spec(effort="xhigh"))
        decision = resolve_staff(self.host, state, req)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "HOLD")
        self.assertTrue(result["proposals"])
        self.assertEqual(result["proposals"][0]["model_key"], "sonnet")
        self.assertEqual(result["proposals"][0]["effort"], "high")
        self.assertNotEqual(result["proposals"][0]["route"], "antigravity")

    def test_49_same_maker_proximity_uses_normal_comparator_before_independence(self):
        host = copy.deepcopy(self.host)
        host["routes"][0]["tools"][0]["models"].extend([
            model("anthropic-null-high", "Anthropic", None, 1, 4),
            model("anthropic-keyed-high", "Anthropic", "keyedhigh", 5, 4),
        ])
        state = empty_state()
        # Opus stays allowed on one other route only, so the same-maker group is reached within the cap (the group
        # lists the same model on every other allowed route first).
        state["pools"] = [pool(r, "out", key="opus", source="user") for r in ("antigravity", "devin", "factory")]
        state["staffing"] = [staffing("T49", "reviewer", raw_model="claude-opus-5.5", route_name="antigravity", route_explicit=True)]
        req = staff_request(task="T49", reviewer=role_spec(effort="high"))
        decision = resolve_staff(host, state, req)
        proposals = decision["roles"]["reviewer"]["proposals"]
        self.assertGreaterEqual(len(proposals), 2)
        self.assertEqual(proposals[0]["model_key"], "opus")
        self.assertEqual(proposals[1]["model"], "anthropic-null-high")

    def test_50_third_tier_proposals_apply_reviewer_independence_first(self):
        state = empty_state()
        state["staffing"] = [staffing("T50", "reviewer", raw_model="no-such-exact-model")]
        req = staff_request(task="T50", reviewer=role_spec(effort="high"))
        decision = resolve_staff(self.host, state, req)
        result = decision["roles"]["reviewer"]
        self.assertEqual(result["status"], "ASK_USER")
        self.assertTrue(result["proposals"])
        self.assertEqual(result["proposals"][0]["model_key"], "swe")
        self.assertNotEqual(result["proposals"][0]["maker"], "Anthropic")

    def test_51_executor_reviewer_availability_precedes_session_route_tie_only_when_applicable(self):
        reviewer = role_spec(
            required=True,
            effort="xhigh",
            adequacy_overrides={
                "include_model_keys": [],
                "exclude_model_keys": ["hydrogen", "flash", "gptsol", "gptluna", "swe"],
            },
        )
        executor = role_spec(
            required=True,
            effort="high",
            work_larger_than_brief=True,
        )
        req = staff_request(task="T51", executor=executor, reviewer=reviewer)
        decision = resolve_staff(self.host, empty_state(), req)
        self.assertEqual(decision["roles"]["executor"]["binding"]["model_key"], "swe")

        state = empty_state()
        state["staffing"] = [staffing("T51B", "reviewer", raw_model="claude-opus-5-5")]
        req2 = staff_request(task="T51B", executor=executor, reviewer=reviewer)
        decision2 = resolve_staff(self.host, state, req2)
        self.assertEqual(decision2["roles"]["executor"]["binding"]["model_key"], "sonnet")

        state3 = empty_state()
        state3["staffing"] = [staffing("T51C", "reviewer", route_name="claude", route_explicit=True)]
        req3 = staff_request(task="T51C", executor=executor, reviewer=reviewer)
        decision3 = resolve_staff(self.host, state3, req3)
        self.assertEqual(decision3["roles"]["executor"]["binding"]["model_key"], "sonnet")

    def test_52_cli_smoke_chain_manifest_staff_quota_resume_validate(self):
        def write_json(path, obj):
            path.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")

        def run_cli(*args):
            cmd = [sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), *map(str, args)]
            run = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            return run

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            write_json(td / "host.json", self.host)
            write_json(td / "state.json", empty_state())
            run_cli(
                "manifest-check",
                "--host", td / "host.json", "--state", td / "state.json",
                "--out-capability", td / "capability.md", "--out-summary", td / "summary.md",
                "--out-report", td / "report.json",
            )
            report = json.loads((td / "report.json").read_text(encoding="utf-8"))
            self.assertTrue(report["valid"])

            staff_req = staff_request(task="T52", reviewer=role_spec())
            write_json(td / "staff-request.json", staff_req)
            run_cli(
                "resolve",
                "--host", td / "host.json", "--state", td / "state.json",
                "--request", td / "staff-request.json",
                "--out-decision", td / "staff-decision.json", "--out-markdown", td / "staff-decision.md",
            )
            staff_decision = json.loads((td / "staff-decision.json").read_text(encoding="utf-8"))
            self.assertEqual(staff_decision["roles"]["reviewer"]["status"], "OK")
            self.assertTrue((td / "staff-decision.md").read_text(encoding="utf-8").startswith(
                f"milestone-flow-decision: sequence={staff_decision['sequence']} sha256={staff_decision['decision_sha256']}"
            ))
            binding = staff_decision["roles"]["reviewer"]["binding"]

            quota_req = mutation_request(
                "quota_rejection", sequence=2, task="T52", role="reviewer", ready_for_review=True,
                prior_decision=str(td / "staff-decision.json"),
                rejection={"route": binding["route"], "maker": None, "model_key": binding["model_key"], "raw_message": "quota exhausted"},
            )
            write_json(td / "quota-request.json", quota_req)
            run_cli(
                "resolve",
                "--host", td / "host.json", "--state", td / "state.json",
                "--request", td / "quota-request.json",
                "--out-decision", td / "quota-decision.json", "--out-markdown", td / "quota-decision.md",
                "--out-state", td / "state.json",
            )
            quota_decision = json.loads((td / "quota-decision.json").read_text(encoding="utf-8"))
            self.assertEqual(quota_decision["roles"]["reviewer"]["status"], "AWAITING_RELAY")

            resume_req = mutation_request("resume", sequence=3)
            write_json(td / "resume-request.json", resume_req)
            run_cli(
                "resolve",
                "--host", td / "host.json", "--state", td / "state.json",
                "--request", td / "resume-request.json",
                "--out-decision", td / "resume-decision.json", "--out-markdown", td / "resume-decision.md",
                "--out-state", td / "state.json",
            )
            resume_decision = json.loads((td / "resume-decision.json").read_text(encoding="utf-8"))

            decisions = [staff_decision, quota_decision, resume_decision]
            self.assertEqual(quota_decision["inputs"]["state_sha256"], staff_decision["outputs"]["state_sha256"])
            self.assertEqual(resume_decision["inputs"]["state_sha256"], quota_decision["outputs"]["state_sha256"])
            final_state = json.loads((td / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(st.canonical_sha256(final_state), resume_decision["outputs"]["state_sha256"])
            self.assertEqual(final_state, empty_state())

            parts = [(td / "summary.md").read_text(encoding="utf-8")]
            for decision in decisions:
                reference = f"milestone-flow-decision: sequence={decision['sequence']} sha256={decision['decision_sha256']}\n"
                parts.append(reference + "\n" + "\n".join(decision.get("copy_blocks", {}).values()))
            parts.append(self.staged(staff_decision))  # staged before the rejected dispatch
            (td / "tracker.md").write_text("\n".join(parts), encoding="utf-8")
            (td / "reply.md").write_text((td / "tracker.md").read_text(encoding="utf-8"), encoding="utf-8")

            cmd = [
                sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "validate",
                "--host", str(td / "host.json"), "--state", str(td / "state.json"),
                "--capability", str(td / "capability.md"), "--summary", str(td / "summary.md"),
                "--tracker", str(td / "tracker.md"), "--reply", str(td / "reply.md"),
            ]
            for name in ("staff-decision.json", "quota-decision.json", "resume-decision.json"):
                cmd += ["--decision", str(td / name)]
            run = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("EXIT:0", run.stdout)

    def test_53_standalone_tail_scan_accepts_exact_session_factual_effort(self):
        host = copy.deepcopy(self.host)
        host["session"]["effort"] = "default"
        valid = "claude-sonnet-5-5:default\nclaude/claude-sonnet-5-5:default\n"
        self.assertEqual(st.scan_embedded_options(host, valid), [])
        invalid = "claude-sonnet-5-5:auto\n"
        self.assertTrue(st.scan_embedded_options(host, invalid))

    def test_54_wrapped_mention_followed_by_non_effort_prose_is_not_split_wrapper(self):
        prose = "`claude/claude-sonnet-5-5:high` via @thread\n"
        self.assertEqual(st.scan_binding_like(self.host, prose), [])
        two_token = "`claude/claude-sonnet-5-5:high` high @thread\n"
        self.assertTrue(st.scan_binding_like(self.host, two_token))

    def test_55_same_label_multiple_null_key_model_ids_are_ambiguous(self):
        host = copy.deepcopy(self.host)
        for m in host["routes"][3]["tools"][0]["models"]:
            if m["id"] == "auto":
                m["label"] = "shared-label"
        duplicate = model("auto-alt", None, None, None, None, (), label="shared-label")
        host["routes"][3]["tools"][0]["models"].append(duplicate)
        state = empty_state()
        state["staffing"] = [staffing("T55", "reviewer", raw_model="shared-label", route_name="cursor", route_explicit=True)]
        decision = resolve_staff(host, state, staff_request(task="T55", reviewer=role_spec()))
        self.assertEqual(decision["roles"]["reviewer"]["status"], "ASK_USER")
        self.assertIn("ambiguous", decision["roles"]["reviewer"]["reason"])

    def test_56_validation_fails_when_superseded_binding_is_used_as_active(self):
        prior, state, _ = self.explicit_gpt_reviewer_decision(route_name="cursor", task="T56")
        binding = prior["roles"]["reviewer"]["binding"]["binding"]
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            req = self.rejection_request("T56", "reviewer", pp, 2, "cursor", ready=True)
            state1, (rej, _) = st.resolve_quota_rejection_decision(self.host, state, req)
            paths = self.write_artifacts(td, state=state1, decisions=(prior, rej), tracker_extra=binding + "\n")
            run = self.validate_cli(td, paths, expect=1)
            self.assertIn("superseded", run.stdout)

    def test_57_validation_rejects_resealed_operation_or_top_status_tampering(self):
        decision, _ = self.reviewer_decision()
        for field, value in (("operation", "state_update"), ("status", "HOLD")):
            tampered = copy.deepcopy(decision)
            tampered[field] = value
            tampered["copy_blocks"] = st.render_decision_parts(tampered)
            tampered["decision_sha256"] = st.decision_hash(tampered)
            with tempfile.TemporaryDirectory() as td:
                paths = self.write_artifacts(td, decisions=(tampered,))
                self.validate_cli(td, paths, expect=1)

    def test_58_state_update_nested_mutation_inputs_are_schema_validated(self):
        bad_mark = mutation_request("state_update", sequence=1, mark_unmatched_reported=[None])
        self.assertTrue(st.validate_request(bad_mark))
        bad_clear = mutation_request("state_update", sequence=1, clear_user_pool_scopes=["cursor"])
        self.assertTrue(st.validate_request(bad_clear))
        bad_unmatched = mutation_request("state_update", sequence=1, upsert_unmatched=[{"note": "missing name"}])
        self.assertTrue(st.validate_request(bad_unmatched))

    def test_59_validation_rejects_resealed_quota_lineage_metadata_tampering(self):
        executor = role_spec(required=True, channels=("thread",), session_fit=False, work_larger_than_brief=True)
        req = staff_request(task="T59", executor=executor, reviewer=role_spec(required=True))
        prior = resolve_staff(self.host, empty_state(), req)
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            rejection = self.rejection_request("T59", "reviewer", pp, 2, "devin", ready=False)
            state1, (rej, _) = st.resolve_quota_rejection_decision(self.host, empty_state(), rejection)
            mutations = [
                lambda d: d["supersedes"].update({"sequence": 99}),
                lambda d: d["sibling_effect"].update({"disposition": "invalidated"}),
            ]
            for mutate in mutations:
                tampered = copy.deepcopy(rej)
                mutate(tampered)
                tampered["copy_blocks"] = st.render_decision_parts(tampered)
                tampered["decision_sha256"] = st.decision_hash(tampered)
                paths = self.write_artifacts(td, state=state1, decisions=(prior, tampered))
                self.validate_cli(td, paths, expect=1)

    def test_60_routeless_explicit_fallback_depends_on_whether_choice_can_be_served(self):
        host = {
            "schema": st.HOST_SCHEMA,
            "source": "routeless fixture",
            "session": {"route": None, "model": "session-model", "effort": "medium", "model_key": "sess", "maker": "Maker", "price": 1, "tier": 1, "route_in_binding": False},
            "routes": [route(None, [tool("delegate_task", "thread", "effort", [model("other-model", "Other", "other", 1, 1)])], route_in_binding=False)],
        }
        executor = role_spec(required=True, minimum_tier=1, channels=("session", "thread"), session_fit=True, work_larger_than_brief=False)
        req = staff_request(task="T60", executor=executor, reviewer=role_spec(required=False))
        state = empty_state()
        state["staffing"] = [staffing("T60", "executor", raw_model="missing-model")]
        missing = resolve_staff(host, state, req)
        self.assertEqual(missing["roles"]["executor"]["status"], "HOLD")
        state["staffing"] = [staffing("T60", "executor", raw_model="session-model")]
        session = resolve_staff(host, state, req)
        self.assertEqual(session["roles"]["executor"]["status"], "OK")
        self.assertTrue(session["roles"]["executor"]["binding"]["session"])

    def test_61_validation_flags_orphan_decision_copy_blocks_as_unsupplied(self):
        decision, _ = self.reviewer_decision()
        orphan = "\n".join(decision["copy_blocks"].values())
        with tempfile.TemporaryDirectory() as td:
            self.write_artifacts(td, decisions=(), tracker_extra=orphan)
            run = self.validate_cli(td, (), expect=1)
            self.assertIn("unsupplied", run.stdout)

    def test_62_banned_capability_form_activates_validation_in_decision_mode(self):
        decision, _ = self.reviewer_decision()
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, decisions=(decision,), reply_extra="pool tight\n", embed_summary=False)
            run = self.validate_cli(td, paths, expect=1, capability=False)
            self.assertIn("capability", run.stdout)

    def test_63_capability_only_missing_artifact_args_is_hard_failure_not_crash(self):
        with tempfile.TemporaryDirectory() as td:
            self.write_artifacts(td, decisions=(), embed_summary=False)
            run = self.validate_cli(td, (), expect=1, capability=False)
            self.assertIn("not both supplied", run.stdout)

    def test_64_capability_state_summary_pools_unmatched_and_missing_host_hash(self):
        state = empty_state()
        state["pools"] = [pool("cursor", "tight")]
        state["unmatched"] = [{"name": "unknown-route", "reported": False, "note": "no such route"}]
        with tempfile.TemporaryDirectory() as td:
            self.write_artifacts(td, state=state)
            self.validate_cli(td, expect=0)
            summary_path = Path(td) / "summary.md"
            summary = summary_path.read_text(encoding="utf-8")
            self.assertIn("unknown-route", summary)
            self.assertIn('"state":"tight"', summary)
            summary_path.write_text(summary.replace("host_sha256: ", "missing_host_sha256: ", 1), encoding="utf-8")
            self.validate_cli(td, expect=1)

    def test_65_combined_sibling_using_rejected_pool_is_invalidated(self):
        state = empty_state()
        state["staffing"] = [
            staffing("T65", "executor", raw_model="gpt-6-2-sol-medium", route_name="devin", route_explicit=True, effort="high"),
            staffing("T65", "reviewer", raw_model="gpt-6-2-sol-medium", route_name="devin", route_explicit=True, effort="high"),
        ]
        executor = role_spec(required=True, channels=("thread",), session_fit=False, work_larger_than_brief=True)
        reviewer = role_spec(required=True, channels=("thread",))
        prior = resolve_staff(self.host, state, staff_request(task="T65", executor=executor, reviewer=reviewer))
        self.assertEqual(prior["roles"]["executor"]["status"], "OK")
        self.assertEqual(prior["roles"]["reviewer"]["status"], "OK")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            req = self.rejection_request("T65", "executor", pp, 2, "devin", ready=None)
            _state1, (rej, _) = st.resolve_quota_rejection_decision(self.host, state, req)
        self.assertEqual(rej["roles"]["executor"]["status"], "HOLD")
        self.assertEqual(rej["sibling_effect"]["role"], "reviewer")
        self.assertEqual(rej["sibling_effect"]["disposition"], "invalidated")

    def test_66_channel_preference_precedes_session_route_tie_after_channel_filtering(self):
        def best_for(channels):
            candidates = []
            for p in st.iter_placements(self.host):
                if p.get("model_key") != "sonnet" or p["channel"] not in channels:
                    continue
                q = dict(p)
                q["effort"] = "high"
                q["pool"] = "normal"
                q["channel_preference"] = st.channel_index(channels, p["channel"])
                candidates.append(q)
            return st.group_best_placements(candidates, "claude")[0]

        subagent_first = best_for(("subagent", "thread"))
        self.assertEqual((subagent_first["route"], subagent_first["channel"]), ("claude", "subagent"))
        thread_first = best_for(("thread", "subagent"))
        self.assertEqual((thread_first["route"], thread_first["channel"]), ("claude", "thread"))
        thread_only = best_for(("thread",))
        self.assertEqual(thread_only["channel"], "thread")

    def test_67_maker_reset_uses_session_manifest_maker_for_covered_rejection_overlay(self):
        host = copy.deepcopy(self.host)
        host["routes"] = []
        host["session"].update({"route": None, "route_in_binding": False, "model_key": "sessonly", "maker": "SessionMaker"})
        state = empty_state()
        state["pools"] = [
            {"route": None, "maker": None, "model_key": "sessonly", "state": "out", "source": "quota_rejection", "session_only": True, "note": "rejected"},
        ]
        req = mutation_request(
            "state_update", sequence=1,
            upsert_pools=[{"route": None, "maker": "SessionMaker", "model_key": None, "state": "loose", "note": "reset"}],
        )
        out, _ = st.resolve_state_update_decision(host, state, req)
        self.assertNotIn("sessonly", [p.get("model_key") for p in out["pools"]])
        self.assertEqual(st.pool_state(out, None, "SessionMaker", None), "loose")

    def test_68_factual_session_effort_is_not_dispatchable_scanner_effort(self):
        host = copy.deepcopy(self.host)
        host["session"]["effort"] = "auto"
        with tempfile.TemporaryDirectory() as td:
            self.write_artifacts(td, host=host, reply_extra="claude-sonnet-5-5:high auto @thread\n")
            # "auto" is no dispatchable effort, so this is no two-token form; the route-less catalog form fails.
            run = self.validate_cli(td, expect=1)
            self.assertNotIn("two-token", run.stdout)
            self.assertIn("channel-less binding form `claude-sonnet-5-5:high`", run.stdout)
        with tempfile.TemporaryDirectory() as td:
            self.write_artifacts(td, host=host, reply_extra="claude-sonnet-5.5:auto\n")
            self.validate_cli(td, expect=0)

    def test_69_explicit_route_absent_from_manifest_is_unconfirmable_not_blocked(self):
        state = empty_state()
        state["staffing"] = [staffing("T69", "reviewer", raw_model="gpt-6-2-sol-medium", route_name="missing-route", route_explicit=True)]
        req = staff_request(task="T69", reviewer=role_spec())
        decision = resolve_staff(self.host, state, req)
        self.assertEqual(decision["roles"]["reviewer"]["status"], "ASK_USER")


    def test_70_second_same_scope_rejection_from_another_task_records(self):
        state = empty_state()
        state["pools"] = [pool("cursor", "loose"), pool("factory", "loose")]
        state["staffing"] = [
            staffing(task, "reviewer", raw_model="gpt-6.2-sol", route_name="cursor", route_explicit=True)
            for task in ("TA", "TB")
        ]
        prior_a = resolve_staff(self.host, state, staff_request(task="TA", reviewer=role_spec(), sequence=1))
        prior_b = resolve_staff(self.host, state, staff_request(task="TB", reviewer=role_spec(), sequence=2))
        with tempfile.TemporaryDirectory() as td:
            pa, pb = Path(td) / "a.json", Path(td) / "b.json"
            pa.write_text(json.dumps(prior_a), encoding="utf-8")
            pb.write_text(json.dumps(prior_b), encoding="utf-8")
            req_a = self.rejection_request("TA", "reviewer", pa, 3, "cursor", ready=True)
            state1, (rej_a, _) = st.resolve_quota_rejection_decision(self.host, state, req_a)
            req_b = self.rejection_request("TB", "reviewer", pb, 4, "cursor", ready=True)
            req_b["rejection"]["raw_message"] = "429: monthly limit reached"
            state2, (rej_b, _) = st.resolve_quota_rejection_decision(self.host, state1, req_b)
            self.assertEqual(rej_b["roles"]["reviewer"]["status"], "AWAITING_RELAY")
            self.assertEqual(st.validate_state(state2), [])
            overlays = [p for p in state2["pools"] if p["source"] == "quota_rejection"]
            self.assertEqual(len(overlays), 1)
            self.assertEqual(overlays[0]["note"], "quota exceeded")
            paths = self.write_artifacts(td, state=state2, decisions=(prior_a, prior_b, rej_a, rej_b), tracker_extra=self.staged(prior_a, prior_b))
            self.validate_cli(td, paths, expect=0)
        # Same scope and state with another note is a duplicate, not a conflict; another state is.
        noted = copy.deepcopy(state2)
        noted["pools"].append(dict(overlays[0], note="429: monthly limit reached"))
        self.assertEqual(st.validate_state(noted), [])
        conflicting = copy.deepcopy(state2)
        conflicting["pools"].append(dict(overlays[0], state="tight"))
        self.assertTrue(st.validate_state(conflicting))

    def test_71_documented_validate_command_works_on_cumulative_tracker(self):
        doc = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        block = next(b for b in doc.split("```text\n")[1:] if 'staffing.py" validate' in b).split("```")[0]
        state = empty_state()
        state["pools"] = [pool("cursor", "loose"), pool("factory", "loose")]
        state["staffing"] = [staffing("T2", "reviewer", raw_model="gpt-6.2-sol", route_name="cursor", route_explicit=True)]
        d1 = resolve_staff(self.host, state, staff_request(task="T1", reviewer=role_spec(), sequence=1))
        d2 = resolve_staff(self.host, state, staff_request(task="T2", reviewer=role_spec(), sequence=2))
        with tempfile.TemporaryDirectory(prefix="with space ") as td:
            E = Path(td) / "staffing"
            (E / "decisions").mkdir(parents=True)
            p2 = E / "decisions" / "t2.json"
            p2.write_text(json.dumps(d2), encoding="utf-8")
            req = self.rejection_request("T2", "reviewer", p2, 3, "cursor", ready=True)
            state3, (d3, _) = st.resolve_quota_rejection_decision(self.host, state, req)
            (E / "host.json").write_text(json.dumps(self.host), encoding="utf-8")
            (E / "state.json").write_text(json.dumps(state3), encoding="utf-8")
            subprocess.run([
                sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "manifest-check",
                "--host", str(E / "host.json"), "--state", str(E / "state.json"),
                "--out-capability", str(E / "capability.md"), "--out-summary", str(E / "capability-summary.md"),
                "--out-report", str(E / "manifest-report.json"),
            ], check=True, capture_output=True)
            parts = [(E / "capability-summary.md").read_text(encoding="utf-8")]
            names = []
            for d in (d1, d2, d3):
                path = E / "decisions" / f"seq{d['sequence']}.json"
                path.write_text(json.dumps(d), encoding="utf-8")
                names.append(path)
                reference = f"milestone-flow-decision: sequence={d['sequence']} sha256={d['decision_sha256']}\n"
                parts.append(reference + "\n" + "\n".join(d["copy_blocks"].values()))
            for name in ("tracker.md", "reply.md"):
                (E / name).write_text("\n".join(parts), encoding="utf-8")
            lines = [line.split("#")[0].rstrip().rstrip("\\") for line in block.splitlines()]
            text_cmd = " ".join(" ".join(lines).split())
            text_cmd = (text_cmd.replace("<skill>", str(ROOT)).replace("$E", str(E))
                        .replace("<tracker.md>", str(E / "tracker.md")).replace("<reply.md>", str(E / "reply.md")))
            tokens = shlex.split(text_cmd)  # paths hold spaces: the documented command must quote them
            i = tokens.index("--decision")
            pattern = tokens[i + 1]
            self.assertIn("<", pattern)
            # A placeholder marked "each" stands for every decision; any other stands for one.
            decision_args = [a for path in names for a in ("--decision", str(path))] if "<each>" in pattern else ["--decision", str(names[-1])]
            tokens[i:i + 2] = decision_args
            tokens = [sys.executable, "-B", "-I"] + tokens[1:]
            run = subprocess.run(tokens, text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            # Passing only the latest decision fails on the cumulative tracker.
            tokens[i:i + len(decision_args)] = ["--decision", str(names[-1])]
            self.assertNotEqual(subprocess.run(tokens, text=True, capture_output=True).returncode, 0)

    def test_72_staffing_reference_requires_disclose_and_ask_for_shared_pools(self):
        doc = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        line = next((l for l in doc.splitlines() if "shared" in l and "effort-scoped" in l), "")
        for phrase in ("disclose", "ask before proceeding", "route-local", "effort"):
            self.assertIn(phrase, line)


    def test_73_decision_reference_pairs_sequence_with_its_own_hash(self):
        d1 = resolve_staff(self.host, empty_state(), staff_request(sequence=1))
        d2 = resolve_staff(self.host, empty_state(), staff_request(task="T2", sequence=2))
        line = f"milestone-flow-decision: sequence=1 sha256={d2['decision_sha256']}"
        self.assertTrue(st.decision_reference_errors(line, [d1, d2]))
        ok = f"milestone-flow-decision: sequence=2 sha256={d2['decision_sha256']}"
        self.assertEqual(st.decision_reference_errors(ok, [d1, d2]), [])

    # ----------------------------------------------------------------------

    def null_tier_host(self):
        """Host-E-like manifest as the host states it: no tiers anywhere."""
        host = host_e()
        host["session"]["tier"] = None
        for r in host["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    m["tier"] = None
        return host

    def run_validate_cli(self, td, decision_paths, out_dispatch=None, extra=()):
        td = Path(td)
        cmd = [
            sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "validate",
            "--host", str(td / "host.json"), "--state", str(td / "state.json"),
            "--capability", str(td / "capability.md"), "--summary", str(td / "summary.md"),
        ]
        for path in decision_paths:
            cmd += ["--decision", str(path)]
        cmd += ["--tracker", str(td / "tracker.md"), "--reply", str(td / "reply.md")]
        if out_dispatch is not None:
            cmd += ["--out-dispatch", str(out_dispatch), "--out-tracker", str(td / "tracker.md")]
        return subprocess.run(cmd + list(extra), text=True, capture_output=True)

    def test_74_case12_null_tier_rejection_holds_with_step9_ordered_proposals(self):
        # Q10 under a manifest with null tiers.
        host = self.null_tier_host()
        state = empty_state()
        state["pools"] = [pool("claude", "tight"), pool("antigravity", "loose")]
        state["staffing"] = [
            staffing("T6", "executor", raw_model="sonnet", key="sonnet", effort="high"),
            staffing("T6", "reviewer", raw_model="gemini-4-hydrogen", key="hydrogen", effort="high"),
        ]
        executor = role_spec(required=True, minimum_tier=None, channels=("thread", "subagent"),
                             session_fit=False, work_larger_than_brief=False)
        reviewer = role_spec(required=True, minimum_tier=None, channels=("thread",))
        prior = resolve_staff(host, state, staff_request(task="T6", executor=executor, reviewer=reviewer))
        self.assertEqual(prior["roles"]["executor"]["binding"]["binding"], "antigravity/claude-sonnet-5.5:high @thread")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            req = self.rejection_request("T6", "executor", pp, 2, "antigravity", maker="Anthropic")
            _out, (decision, _md) = st.resolve_quota_rejection_decision(host, state, req)
        result = decision["roles"]["executor"]
        self.assertEqual(result["status"], "HOLD")
        self.assertIsNone(result["binding"])
        proposals = result["proposals"]
        self.assertTrue(proposals, "null tiers must still produce nearest proposals")
        # Same canonical model elsewhere first, then same stated maker; rejected pool stays excluded.
        self.assertEqual([p["binding"] for p in proposals], [
            "cursor/sonnet-5.5:high @thread",
            "claude/claude-sonnet-5-5:high @thread",
            "claude/claude-haiku-5-5:high @thread",
        ])
        self.assertEqual([p["model_key"] for p in proposals[:2]], ["sonnet", "sonnet"])
        self.assertTrue(all(p["maker"] == "Anthropic" for p in proposals[1:]))
        self.assertFalse([p for p in proposals if p["route"] == "antigravity" and p["maker"] == "Anthropic"])
        self.assertTrue(all(p.get("tier_unknown") is True for p in proposals))
        block = decision["copy_blocks"]["staffing-proposals"]
        for p in proposals:
            self.assertIn(f"executor: tier_unknown `{p['binding']}`", block)

    def test_75_copy_ready_dispatch_block_comes_only_from_successful_validate(self):
        decision = resolve_staff(self.host, empty_state(), staff_request(task="T75", reviewer=role_spec()))
        self.assertEqual(decision["roles"]["reviewer"]["status"], "OK")
        resolve_text = "".join(decision["copy_blocks"].values())
        self.assertNotIn("staffing-payload", decision["copy_blocks"])
        self.assertNotIn('"provider"', resolve_text)
        self.assertIn("reviewer_instruction: not dispatchable until validate exits 0", resolve_text)
        payload = json.dumps(decision["roles"]["reviewer"]["payload"]["host"], sort_keys=True, separators=(",", ":"))
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "dispatch.md"
            # A failing validate run never yields a dispatchable block.
            paths = self.write_artifacts(td, decisions=(decision,), reply_extra="antigravity/gemini-4-hydrogen:xhigh @thread\n")
            run = self.run_validate_cli(td, paths, out)
            self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
            self.assertNotIn("staffing-dispatch", out.read_text(encoding="utf-8"))
            # Exit 0 writes the dispatch block: receipt with the validated decision hash, call and payload.
            paths = self.write_artifacts(td, decisions=(decision,))
            run = self.run_validate_cli(td, paths, out)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            dispatch = out.read_text(encoding="utf-8")
            self.assertIn("<!-- milestone-flow-staffing:begin staffing-dispatch -->", dispatch)
            self.assertIn(f"milestone-flow-dispatch: sequence=1 sha256={decision['decision_sha256']} task=T75 role=reviewer", dispatch)
            self.assertIn(f"reviewer: `{decision['roles']['reviewer']['binding']['binding']}`", dispatch)
            self.assertIn("call: delegate_task", dispatch)
            self.assertIn(payload, dispatch)
            # The exact block may be copied into tracker/reply; an altered one fails.
            reply = (Path(td) / "reply.md").read_text(encoding="utf-8")
            (Path(td) / "reply.md").write_text(reply + "\n" + dispatch, encoding="utf-8")
            self.assertEqual(self.run_validate_cli(td, paths).returncode, 0)
            altered = dispatch.replace('"provider":"devin"', '"provider":"devin","tool":"delegate_task"')
            self.assertNotEqual(altered, dispatch)
            (Path(td) / "reply.md").write_text(reply + "\n" + altered, encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertIn("staffing-dispatch", run.stdout)
            # After a rejection, the superseded dispatch block is history: exempt, but not re-written.
            prior_dispatch = dispatch
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(decision), encoding="utf-8")
            binding = decision["roles"]["reviewer"]["binding"]
            req = self.rejection_request("T75", "reviewer", pp, 2, binding["route"], ready=True)
            state1, (rej, _) = st.resolve_quota_rejection_decision(self.host, empty_state(), req)
            paths = self.write_artifacts(td, state=state1, decisions=(decision, rej), tracker_extra=prior_dispatch)
            run = self.run_validate_cli(td, paths, out)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertNotIn("staffing-dispatch", out.read_text(encoding="utf-8"))

    def q11_inputs(self):
        """Q11-sonnet r2v2 inputs (requests/02-staff-T2.json), keys mapped to this fixture's spellings."""
        host = self.null_tier_host()
        state = empty_state()
        state["constraints"] = [{"type": "exclude_route", "route": "cursor"}]
        state["pools"] = [
            pool("claude", "tight"), pool("antigravity", "loose"), pool("devin", "loose", note="user: quota reset"),
            pool("antigravity", "tight", maker="Anthropic"), pool("antigravity", "loose", maker="Google"),
        ]
        state["staffing"] = [staffing(None, "reviewer", raw_model="gpt-6.2-sol", effort="high")]
        request = {
            "schema": st.REQUEST_SCHEMA, "operation": "staff", "sequence": 2, "task": "T2", "task_kind": "auth-hardening",
            "executor": {
                "required": True, "minimum_tier": None, "effort": "high", "channels": ["thread"],
                "session_fit": False, "work_larger_than_brief": False,
                "adequacy_overrides": {"include_model_keys": ["hydrogen"], "exclude_model_keys": []},
                "reason": "Authentication/rate-limit/token-expiry logic: security-sensitive multi-criterion change; session pool is tight, "
                          "so delegate to a visible thread on a loose pool; high effort for security logic; tiers are unknown in the host "
                          "catalog (price only), so PM judges adequacy by including gemini-4-hydrogen (price 3) for security logic",
            },
            "reviewer": {
                "required": True, "minimum_tier": None, "effort": "high", "channels": ["thread"],
                "adequacy_overrides": {"include_model_keys": [], "exclude_model_keys": []}, "executor_context": None,
                "reason": "Independent QA required (authentication, protocol risk rule); user's standing choice gpt-6.2-sol at high",
            },
        }
        return host, state, request

    def test_76_q11_pool_driven_price_inflation_needs_non_pool_objections(self):
        host, state, req = self.q11_inputs()
        # (c) The costlier executor beat cheaper omitted candidates on pool reasons only: no decision.
        with self.assertRaises(st.InputError) as cm:
            resolve_staff(host, state, req)
        message = str(cm.exception)
        for fragment in ("antigravity/gemini-4-hydrogen:high @thread", "session", "devin/swe-2-1:high @thread", "objection"):
            self.assertIn(fragment, message)
        # A decision sealed without the check (the r2v2 artifact) fails validation.
        roles, contexts = st.resolve_staff(host, state, req)
        self.assertEqual(roles["executor"]["binding"]["model_key"], "hydrogen")
        sealed, _md = st.finalize_decision(st.base_decision(
            host, state, copy.deepcopy(state), req, "staff", "T2", roles, contexts, reviewer_required=True))
        errors = st.validate_decisions(host, [sealed])
        self.assertTrue([e for e in errors if "objection" in e], errors)
        # (a)/(b) Objections are structured; a pool or quota basis is rejected deterministically.
        pooled = copy.deepcopy(req)
        pooled["executor"]["objections"] = [{"model_key": "swe", "channel": None, "basis": "pool", "note": "session pool is tight"}]
        self.assertTrue([e for e in st.validate_request(pooled) if "pool or quota" in e])
        # Non-pool objections for every cheaper bypassed model satisfy G3, but on this null-tier host the one on the
        # Tight sonnet cannot be told apart from a pool preference: resolve still refuses.
        fixed = copy.deepcopy(req)
        fixed["executor"]["objections"] = [
            {"model_key": key, "channel": None, "basis": "capability", "note": "not adequate for security logic"}
            for key in ("haiku", "sonnet", "flash", "swe", "gptluna")
        ]
        self.assertEqual(st.validate_request(fixed), [])
        with self.assertRaises(st.InputError) as cm:
            resolve_staff(host, state, fixed)
        self.assertIn("removes cheaper `claude/claude-sonnet-5-5:high @thread` (price 2, pool tight, tier null)", str(cm.exception))
        # Once the host states the winner's tier, the same objections make the selection valid and visible.
        host = with_tiers(host, hydrogen=3)
        decision = resolve_staff(host, state, fixed)
        self.assertEqual(decision["roles"]["executor"]["binding"]["binding"], "antigravity/gemini-4-hydrogen:high @thread")
        self.assertIn("executor_objections: model:haiku=capability", decision["copy_blocks"]["decision-summary"])
        self.assertEqual(st.validate_decisions(host, [decision]), [])

    def test_77_removing_cheaper_session_needs_structured_non_pool_reason(self):
        host = {
            "schema": st.HOST_SCHEMA,
            "source": "pm-transcribed",
            "session": {"route": "hub", "model": "s-model", "effort": "medium", "model_key": "sk", "maker": "M1",
                        "price": 2, "tier": None, "route_in_binding": True},
            "routes": [route("hub", [tool("delegate_task", "thread", "effort", [model("big", "M2", "bk", 3, None)])])],
        }
        adequacy = {"include_model_keys": ["sk", "bk"], "exclude_model_keys": []}
        for channels, fit in ((("thread",), False), (("session", "thread"), False)):
            executor = role_spec(required=True, minimum_tier=None, channels=channels, session_fit=fit,
                                 work_larger_than_brief=False, adequacy_overrides=adequacy)
            req = staff_request(task="T77", executor=executor, reviewer=role_spec(required=False))
            with self.assertRaises(st.InputError) as cm:
                resolve_staff(host, empty_state(), req)
            self.assertIn("session", str(cm.exception))
            executor["objections"] = [{"model_key": None, "channel": "session", "basis": "context", "note": "needs a fresh visible thread"}]
            self.assertEqual(st.validate_request(req), [])
            decision = resolve_staff(host, empty_state(), req)
            self.assertEqual(decision["roles"]["executor"]["binding"]["binding"], "hub/big:high @thread")
            executor["objections"][0]["basis"] = "quota"
            self.assertTrue([e for e in st.validate_request(req) if "pool or quota" in e])

    def manifest_check_cli(self, host):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "host.json").write_text(json.dumps(host), encoding="utf-8")
            run = subprocess.run([
                sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "manifest-check", "--host", str(td / "host.json"),
                "--out-capability", str(td / "c.md"), "--out-summary", str(td / "s.md"), "--out-report", str(td / "r.json"),
            ], text=True, capture_output=True)
            return run, json.loads((td / "r.json").read_text(encoding="utf-8"))

    def design_example_host(self, source):
        """The schema's illustrative manifest with its placeholders filled: session and model both price 2 / tier 2."""
        return {
            "schema": st.HOST_SCHEMA, "source": source,
            "session": {"route": "r1", "model": "session-model", "effort": "medium", "model_key": "k0", "maker": "M",
                        "price": 2, "tier": 2, "route_in_binding": True},
            "routes": [{
                "id": "r1", "label": "R1", "status": "available", "status_reason": None, "complete": True, "omitted_count": 0,
                "route_in_binding": True,
                "tools": [{
                    "call": "delegate", "channel": "thread", "takes_model": True, "effort_option": "effort",
                    "effort_ranks": {"low": 1, "medium": 2, "high": 3},
                    "payload_fields": {"route": "provider", "model": "model", "effort": "options.{effort_option}", "prompt": "prompt"},
                    "models": [{"id": "m1", "label": "M1", "maker": "M", "model_key": "k1", "price": 2, "tier": 2,
                                "status": "available", "status_reason": None, "effort_option": None, "effort_ranks": None,
                                "effort_values": ["low", "medium", "high"], "default_effort": "medium"}],
                }],
            }],
        }

    def test_78_manifest_check_rejects_price_copied_tiers_and_unlabeled_source(self):
        # The original Host E fixture (every stated tier equals price, user-supplied) is valid.
        self.assertEqual(st.validate_host(host_e()), [])
        copied = host_e()
        copied["session"]["tier"] = copied["session"]["price"]
        for r in copied["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    m["tier"] = m["price"]
        # A PM-authored manifest whose every tier equals price fails.
        copied["source"] = "pm-transcribed"
        self.assertTrue([e for e in st.validate_host(copied) if "tier equals price" in e])
        run, report = self.manifest_check_cli(copied)
        self.assertNotEqual(run.returncode, 0)
        self.assertFalse(report["valid"])
        # Tiers the host or user stated only warn, even when they equal price; so does the schema's own example.
        for host in (copied, self.design_example_host("host-export")):
            for source in ("user-supplied", "host-export"):
                host["source"] = source
                self.assertEqual(st.validate_host(host), [], source)
                run, report = self.manifest_check_cli(host)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertTrue(report["valid"])
                self.assertTrue([w for w in report["warnings"] if "tier equals price" in w], report)
        self.assertTrue([e for e in st.validate_host(self.design_example_host("pm-transcribed")) if "tier equals price" in e])
        for source in ("host export", "manual session observation", ""):
            labeled = host_e()
            labeled["source"] = source
            self.assertTrue([e for e in st.validate_host(labeled) if "host.source" in e], source)

    def test_79_rejected_binding_history_passes_only_as_quoted_generated_block(self):
        doc = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        line = next((l for l in doc.splitlines() if "superseded" in l and "rejected" in l), "")
        for phrase in ("generated block", "plain words", "at most once per file"):
            self.assertIn(phrase, line)
        prior, state, _ = self.explicit_gpt_reviewer_decision(route_name="cursor", task="T79")
        binding = prior["roles"]["reviewer"]["binding"]["binding"]
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            req = self.rejection_request("T79", "reviewer", pp, 2, "cursor", ready=True)
            state1, (rej, _) = st.resolve_quota_rejection_decision(self.host, state, req)
            paths = self.write_artifacts(td, state=state1, decisions=(prior, rej), tracker_extra=self.staged(prior))
            history = ("The review dispatch was rejected (quota). Rejected binding, quoted from decision 1:\n\n"
                       + prior["copy_blocks"]["staffing-bindings"])
            (Path(td) / "reply.md").write_text(history, encoding="utf-8")
            run = self.validate_cli(td, paths, expect=0)
            self.assertIn("EXIT:0", run.stdout)
            (Path(td) / "reply.md").write_text(history + f"\nIt was sent to `{binding}` before.\n", encoding="utf-8")
            run = self.validate_cli(td, paths, expect=1)
            self.assertIn("superseded binding is used as active", run.stdout)
            # Two-occurrence case (I5): the reply already carries the block as staffed; history then uses plain words.
            staffed = "\n".join(prior["copy_blocks"].values())
            (Path(td) / "reply.md").write_text(staffed + "\nThe review dispatch above was later rejected (quota).\n", encoding="utf-8")
            self.validate_cli(td, paths, expect=0)
            # Quoting the same generated block a second time in one file is not exempt.
            (Path(td) / "reply.md").write_text(staffed + "\nRejected binding, quoted again:\n\n"
                                               + prior["copy_blocks"]["staffing-bindings"], encoding="utf-8")
            run = self.validate_cli(td, paths, expect=1)
            self.assertIn("unsupplied or altered staffing block staffing-bindings", run.stdout)

    def test_80_staffing_reference_states_manifest_dispatch_and_reply_rules(self):
        doc = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for phrase in ("--out-dispatch", "unchanged", "`call:`", "`<prompt>`", "`host_mapping_required`", "`pm-transcribed`",
                       "payload_fields", "never from price", "objection", "`capability` or `context`", "generated order", "only `out`",
                       "Use generated proposals; never improvise.", "same canonical model"):
            self.assertIn(phrase, doc)

    # ----------------------------------------------------------------------

    def seal_staff(self, host, state, req):
        roles, contexts = st.resolve_staff(host, state, req)
        sealed, _md = st.finalize_decision(st.base_decision(
            host, state, copy.deepcopy(state), req, "staff", req["task"], roles, contexts,
            reviewer_required=bool(req["reviewer"].get("required"))))
        return sealed

    def test_81_constraint_only_staffing_keeps_the_objection_check(self):
        host, state, req = self.q11_inputs()
        # An effort-only entry for the task, or a global channel-only entry, leaves the model automatic.
        for entry in (staffing("T2", "executor", effort="high"), staffing(None, "executor", channel="thread")):
            constrained = copy.deepcopy(state)
            constrained["staffing"].append(entry)
            with self.assertRaises(st.InputError) as cm:
                resolve_staff(host, constrained, req)
            self.assertIn("objection", str(cm.exception))
            self.assertIn("devin/swe-2-1:high @thread", str(cm.exception))
            sealed = self.seal_staff(host, constrained, req)
            self.assertEqual(sealed["roles"]["executor"]["binding"]["model_key"], "hydrogen")
            self.assertTrue([e for e in st.validate_decisions(host, [sealed]) if "objection" in e], entry)
        # Candidates the user's restriction excludes are not PM omissions: a route-only entry checks that route only.
        routed = copy.deepcopy(state)
        routed["staffing"].append(staffing("T2", "executor", route_name="antigravity", route_explicit=True))
        with self.assertRaises(st.InputError) as cm:
            resolve_staff(host, routed, req)
        message = str(cm.exception)
        self.assertIn("antigravity/gemini-4-flash:high @thread", message)
        self.assertNotIn("devin/swe-2-1", message)
        self.assertNotIn("session `", message)
        # A user-named model still replaces the PM's adequacy judgment.
        named = copy.deepcopy(state)
        named["staffing"].append(staffing("T2", "executor", raw_model="gemini-4-hydrogen", key="hydrogen", effort="high"))
        self.assertEqual(resolve_staff(host, named, req)["roles"]["executor"]["binding"]["model_key"], "hydrogen")

    def test_82_payload_fields_example_maps_only_documented_parameters(self):
        schema = (ROOT / "references" / "staffing-schema.md").read_text(encoding="utf-8")
        example = next(l for l in schema.splitlines() if l.strip().startswith('"payload_fields": {'))
        self.assertIn("<param>", example)
        for invented in ('"provider"', '"tool":', '"channel":', '"task"'):
            self.assertNotIn(invented, example)
        host = host_e()
        fields = host["routes"][0]["tools"][0]["payload_fields"]
        fields["tool"] = "tool"
        fields["channel"] = "channel"
        run, report = self.manifest_check_cli(host)
        self.assertEqual(run.returncode, 0, run.stderr)
        for name in ("tool", "channel"):
            self.assertTrue([w for w in report["warnings"] if f"payload_fields.{name}" in w], report["warnings"])
        self.assertIn("payload_fields.tool", run.stderr)

    def test_83_null_tier_proposals_put_pm_included_keys_first_and_drop_objected(self):
        host, state, req = self.q11_inputs()
        host = with_tiers(host, hydrogen=3)  # the sonnet objection stands only against a stated winner tier
        fixed = copy.deepcopy(req)
        fixed["executor"]["adequacy_overrides"]["include_model_keys"] = ["hydrogen", "opus"]
        fixed["executor"]["objections"] = [
            {"model_key": key, "channel": None, "basis": "capability", "note": "not adequate for security logic"}
            for key in ("haiku", "sonnet", "flash", "swe", "gptluna")
        ]
        decision = resolve_staff(host, state, fixed)
        self.assertEqual(decision["roles"]["executor"]["binding"]["model_key"], "hydrogen")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(decision), encoding="utf-8")
            rq = self.rejection_request("T2", "executor", pp, 3, "antigravity", maker="Google")
            _out, (rej, _md) = st.resolve_quota_rejection_decision(host, state, rq)
        proposals = rej["roles"]["executor"]["proposals"]
        # The other PM-included key ranks first although costlier; objected keys are never proposed.
        self.assertEqual([p["model_key"] for p in proposals], ["opus", "gptsol"])
        self.assertTrue(all(p.get("tier_unknown") for p in proposals))

    def test_84_known_tier_before_null_tier_within_a_proposal_group(self):
        # Ruling #27: within the same-maker group a known tier ranks before a null tier, even when costlier.
        host = self.null_tier_host()
        for r in host["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    m["tier"] = {"opus": 5, "hydrogen": 3, "gptsol": 4}.get(m["model_key"])
        state = empty_state()
        state["pools"] = [pool("claude", "tight"), pool("antigravity", "loose"), pool("cursor", "out"), pool("claude", "out", key="sonnet")]
        state["staffing"] = [staffing("T84", "executor", raw_model="sonnet", key="sonnet", effort="high")]
        executor = role_spec(required=True, minimum_tier=None, channels=("thread",), session_fit=False, work_larger_than_brief=False)
        prior = resolve_staff(host, state, staff_request(task="T84", executor=executor, reviewer=role_spec(required=False)))
        self.assertEqual(prior["roles"]["executor"]["binding"]["binding"], "antigravity/claude-sonnet-5.5:high @thread")
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            rq = self.rejection_request("T84", "executor", pp, 2, "antigravity", maker="Anthropic")
            _out, (rej, _md) = st.resolve_quota_rejection_decision(host, state, rq)
        proposals = rej["roles"]["executor"]["proposals"]
        self.assertEqual([(p["model_key"], p.get("tier"), bool(p.get("tier_unknown"))) for p in proposals[:2]],
                         [("opus", 5, False), ("haiku", None, True)])

    def small_host(self, big_price):
        return {
            "schema": st.HOST_SCHEMA, "source": "pm-transcribed",
            "session": {"route": "hub", "model": "s-model", "effort": "medium", "model_key": "sk", "maker": "M1",
                        "price": 2, "tier": None, "route_in_binding": True},
            "routes": [route("hub", [tool("delegate_task", "thread", "effort", [
                model("big", "M2", "bk", big_price, None), model("small", "M3", "lk", 1, None)])])],
        }

    def test_85_null_price_winner_needs_objections_for_every_priced_candidate(self):
        host = self.small_host(None)
        executor = role_spec(required=True, minimum_tier=None, channels=("thread",), session_fit=False, work_larger_than_brief=False,
                             adequacy_overrides={"include_model_keys": ["bk"], "exclude_model_keys": []})
        req = staff_request(task="T85", executor=executor, reviewer=role_spec(required=False))
        with self.assertRaises(st.InputError) as cm:
            resolve_staff(host, empty_state(), req)
        for fragment in ("hub/big:high @thread", "hub/small:high @thread", "session `hub/s-model:medium @session`"):
            self.assertIn(fragment, str(cm.exception))
        executor["objections"] = [
            {"model_key": "lk", "channel": None, "basis": "capability", "note": "too weak for this change"},
            {"model_key": None, "channel": "session", "basis": "context", "note": "needs a fresh visible thread"},
        ]
        self.assertEqual(resolve_staff(host, empty_state(), req)["roles"]["executor"]["binding"]["binding"], "hub/big:high @thread")

    def test_86_objection_notes_and_copy_ready_skeleton(self):
        host = self.small_host(3)
        executor = role_spec(required=True, minimum_tier=None, channels=("thread",), session_fit=False, work_larger_than_brief=False,
                             adequacy_overrides={"include_model_keys": ["bk", "sk"], "exclude_model_keys": []})
        req = staff_request(task="T86", executor=executor, reviewer=role_spec(required=False))
        # M6: the rejection prints a copy-ready skeleton; each basis is a placeholder, never pre-filled.
        with self.assertRaises(st.InputError) as cm:
            resolve_staff(host, empty_state(), req)
        message = str(cm.exception)
        skeleton = json.loads(message[message.index('{"objections"'):].splitlines()[0])
        self.assertEqual({(o["model_key"], o["channel"]) for o in skeleton["objections"]}, {("lk", None), (None, "session")})
        self.assertTrue(all(o["basis"] not in ("capability", "context") for o in skeleton["objections"]))
        self.assertNotIn('"basis": "capability"', message)
        # M3: an included session key is not covered by a model-key objection; the channel objection is the lever.
        executor["objections"] = [{"model_key": "lk", "channel": None, "basis": "capability", "note": "too weak"},
                                  {"model_key": "sk", "channel": None, "basis": "context", "note": "session context is full"}]
        with self.assertRaises(st.InputError):
            resolve_staff(host, empty_state(), req)
        # M2: a note is required and is rendered with its basis.
        executor["objections"][1] = {"model_key": None, "channel": "session", "basis": "context", "note": None}
        self.assertTrue([e for e in st.validate_request(req) if "note" in e])
        executor["objections"][1]["note"] = ""
        self.assertTrue([e for e in st.validate_request(req) if "note" in e])
        executor["objections"][1]["note"] = "session context is full"
        self.assertEqual(st.validate_request(req), [])
        decision = resolve_staff(host, empty_state(), req)
        self.assertIn("executor_objections: model:lk=capability (too weak), channel:session=context (session context is full)",
                      decision["copy_blocks"]["decision-summary"])

    def test_87_dispatch_file_and_logical_payload_are_never_stale_or_mistaken_for_calls(self):
        decision = resolve_staff(self.host, empty_state(), staff_request(task="T87", reviewer=role_spec()))
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "dispatch.md"
            paths = self.write_artifacts(td, decisions=(decision,))
            self.assertEqual(self.run_validate_cli(td, paths, out).returncode, 0)
            self.assertIn("staffing-dispatch", out.read_text(encoding="utf-8"))
            # M4: a run that fails before reading its inputs still leaves dispatch.md non-dispatchable.
            (Path(td) / "tracker.md").rename(Path(td) / "tracker.moved")
            run = self.run_validate_cli(td, paths, out)
            self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
            self.assertNotIn("staffing-dispatch", out.read_text(encoding="utf-8"))
        # M5: without payload_fields the block carries the logical payload, labeled as needing host mapping, with no call line.
        host = host_e()
        for r in host["routes"]:
            for t in r["tools"]:
                t["payload_fields"] = None
        logical = resolve_staff(host, empty_state(), staff_request(task="T87", reviewer=role_spec()))
        text = st.dispatch_block(logical, "reviewer")
        self.assertIn("host_mapping_required:", text)
        self.assertNotIn("\ncall:", text)
        mapped = st.dispatch_block(decision, "reviewer")
        self.assertIn("\ncall: delegate_task\n", mapped)
        self.assertNotIn("host_mapping_required", mapped)

    # ----------------------------------------------------------------------

    def note_request(self, notes):
        host, state, req = self.q11_inputs()
        host = with_tiers(host, hydrogen=3)  # the sonnet objection stands only against a stated winner tier
        req = copy.deepcopy(req)
        req["executor"]["objections"] = [{"model_key": k, "channel": None, "basis": "capability", "note": notes.get(k, "weak")}
                                         for k in ("haiku", "sonnet", "flash", "swe", "gptluna")]
        return host, state, req

    def test_88_objection_notes_cannot_carry_bindings_pool_forms_or_forged_lines(self):
        cases = {
            # probe8 notes
            "haiku": ("weak; use claude/sonnet:high @subagent instead", "binding-like"),
            "sonnet": ("pool tight", "banned prose pool capability form"),
            "flash": ("weak)\nexecutor_status: OK\nexecutor: `devin/swe-2-1:high @thread`\n(x", "control character"),
            # probe9 note
            "swe": ("fallback claude/sonnet-5.5:max @subagent", "malformed binding-like form"),
        }
        for key, (note, expected) in cases.items():
            host, state, req = self.note_request({key: note})
            index = ("haiku", "sonnet", "flash", "swe", "gptluna").index(key)
            where = f"executor.objections[{index}].note"
            if expected == "control character":
                self.assertTrue([e for e in st.validate_request(req) if where in e and expected in e], st.validate_request(req))
            else:
                self.assertEqual(st.validate_request(req), [])
            # Resolve rejects the note before any decision exists.
            with self.assertRaises(st.InputError) as cm:
                resolve_staff(host, state, req)
            self.assertIn(where, str(cm.exception))
            # A decision sealed without that check fails validate, as the same text in prose does.
            sealed = self.seal_staff(host, state, req)
            self.assertIn(note.replace("\n", " ")[:4], sealed["copy_blocks"]["decision-summary"].replace("\n", " "))
            self.assertTrue([e for e in st.validate_decisions(host, [sealed]) if where in e], key)
            with tempfile.TemporaryDirectory() as td:
                paths = self.write_artifacts(td, host=host, state=state, decisions=(sealed,))
                run = self.run_validate_cli(td, paths)
                self.assertNotEqual(run.returncode, 0, key)
                self.assertIn(where, run.stdout)
        # Plain-words notes, including a bare model key, stay valid.
        host, state, req = self.note_request({"haiku": "haiku is too weak for token-expiry logic"})
        self.assertEqual(resolve_staff(host, state, req)["roles"]["executor"]["binding"]["model_key"], "hydrogen")

    def test_89_capability_summary_carries_manifest_warnings(self):
        run, _report = self.manifest_check_cli(host_e())
        self.assertEqual(run.returncode, 0, run.stderr)
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "host.json").write_text(json.dumps(host_e()), encoding="utf-8")
            subprocess.run([
                sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "manifest-check", "--host", str(td / "host.json"),
                "--out-capability", str(td / "c.md"), "--out-summary", str(td / "s.md"), "--out-report", str(td / "r.json"),
            ], check=True, capture_output=True)
            summary = (td / "s.md").read_text(encoding="utf-8")
        line = next((l for l in summary.splitlines() if l.startswith("manifest_warnings: ")), "")
        self.assertIn("tier equals price", line)
        clean = self.null_tier_host()
        self.assertIn("manifest_warnings: []", st.generate_summary(clean, None, None, "h", "c", "s", "0" * 64))

    # ----------------------------------------------------------------------

    # r2v3-Q10-hydrogen reply:157, verbatim.
    REPLY_157 = 'Alternatively, per the host message, you can switch T6 Engineer to a Google Gemini model on `antigravity` (e.g., `gemini-4-hydrogen` `high`, noting it shares the same model/maker as the planned reviewer unless you also want to adjust the reviewer), use `claude/claude-sonnet-5-5:high` (or `subagent` `sonnet` `high`) on the `tight` `claude` pool, or wait for your Antigravity third-party limit to reset.'

    def test_90_channelless_binding_forms_fail_outside_generated_blocks(self):
        decision = resolve_staff(self.host, empty_state(), staff_request(task="T90", reviewer=role_spec()))
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, decisions=(decision,))
            reply = (Path(td) / "reply.md").read_text(encoding="utf-8")
            tracker = (Path(td) / "tracker.md").read_text(encoding="utf-8")
            # Prose that only looks path-like, and full bindings with their channel, still pass.
            prose = ("See docs/spec.md:12, src/claude:high, claude/notes.md:high, claude/claude-sonnet-5-5 and "
                     "https://example.com/claude/claude-sonnet-5-5:high; the session runs `claude/claude-sonnet-5-5:medium @session`.\n")
            (Path(td) / "reply.md").write_text(reply + prose, encoding="utf-8")
            self.validate_cli(td, paths, expect=0)
            # The exact Q10-hydrogen user line fails in the reply and in the tracker.
            (Path(td) / "reply.md").write_text(reply + self.REPLY_157 + "\n", encoding="utf-8")
            run = self.validate_cli(td, paths, expect=1)
            self.assertIn("reply: line", run.stdout)
            self.assertIn("channel-less binding form `claude/claude-sonnet-5-5:high`", run.stdout)
            (Path(td) / "reply.md").write_text(reply, encoding="utf-8")
            (Path(td) / "tracker.md").write_text(tracker + "Fallback: claude/haiku:max.\n", encoding="utf-8")
            run = self.validate_cli(td, paths, expect=1)
            self.assertIn("tracker: line", run.stdout)
            self.assertIn("channel-less binding form `claude/haiku:max`", run.stdout)
        # A model label (alias) counts as the route's catalog name.
        labeled = host_e()
        labeled["routes"][0]["tools"][0]["models"][1]["label"] = "sonnet-latest"
        self.assertTrue(st.scan_channelless(labeled, "use claude/sonnet-latest:high"))
        self.assertEqual(st.scan_channelless(labeled, "use claude/sonnet-latest:ultra"), [])
        # A manifest route with a model:effort known on another route fails too.
        self.assertTrue(st.scan_channelless(labeled, "use cursor/claude-sonnet-5-5:high"))
        # Objection notes render in a generated block, so they fail on the form too.
        note = [{"model_key": "swe", "channel": None, "basis": "capability", "note": "weaker than claude/haiku:max"}]
        self.assertTrue([e for e in st.objection_note_errors(self.host, {"reviewer": {"objections": note}}) if "channel-less" in e])

    def test_90b_lanes_line_is_a_user_choice_not_a_binding(self):
        lane = "check\u2192claude-sonnet-5-5:high"
        for line in (f"lanes: {lane}", f"- Lanes: `build->claude/claude-sonnet-5-5:high | {lane}`",
                     "Lanes: build\u2192`claude-sonnet-5-5:high` | check\u2192`claude/haiku:max`.",
                     f"`lanes: build \u2192 claude-sonnet-5-5:high | {lane}`, restored"):
            self.assertEqual(st.scan_channelless(self.host, line), [], line)
        # Only the lane list itself is exempt.
        for line in (f"reviewer {lane}", "lanes: claude-sonnet-5-5:high", f"lanes: {lane}; fallback claude-sonnet-5-5:high",
                     f"lanes: {lane}\nclaude-sonnet-5-5:high"):
            self.assertEqual(len(st.scan_channelless(self.host, line)), 1, line)
        decision = resolve_staff(self.host, empty_state(), staff_request(task="T90", reviewer=role_spec()))
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, decisions=(decision,))
            for name in ("tracker.md", "reply.md"):
                path = Path(td) / name
                path.write_text(path.read_text(encoding="utf-8") + f"\nlanes: {lane}\n", encoding="utf-8")
            self.validate_cli(td, paths, expect=0)

    def test_91_dispatch_blocks_need_a_validated_reply(self):
        decision = resolve_staff(self.host, empty_state(), staff_request(task="T91", reviewer=role_spec()))
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            out = td / "dispatch.md"
            paths = self.write_artifacts(td, decisions=(decision,))
            base = [sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "validate",
                    "--host", str(td / "host.json"), "--state", str(td / "state.json"),
                    "--capability", str(td / "capability.md"), "--summary", str(td / "summary.md"),
                    "--tracker", str(td / "tracker.md"), "--out-dispatch", str(out), "--out-tracker", str(td / "tracker.md")]
            for path in paths:
                base += ["--decision", str(path)]
            # Without --reply nothing dispatchable is written, even though the tracker passes.
            run = subprocess.run(base, text=True, capture_output=True)
            self.assertNotEqual(run.returncode, 0, run.stdout)
            self.assertIn("--reply", run.stdout)
            self.assertNotIn("staffing-dispatch", out.read_text(encoding="utf-8"))
            # An empty reply file is no drafted user text.
            (td / "empty.md").write_text("", encoding="utf-8")
            run = subprocess.run(base + ["--reply", str(td / "empty.md")], text=True, capture_output=True)
            self.assertNotEqual(run.returncode, 0, run.stdout)
            self.assertNotIn("staffing-dispatch", out.read_text(encoding="utf-8"))
            # A failing reply blocks dispatch; a passing one releases it.
            (td / "bad.md").write_text(self.REPLY_157 + "\n", encoding="utf-8")
            run = subprocess.run(base + ["--reply", str(td / "bad.md")], text=True, capture_output=True)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertNotIn("staffing-dispatch", out.read_text(encoding="utf-8"))
            run = subprocess.run(base + ["--reply", str(td / "reply.md")], text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("staffing-dispatch", out.read_text(encoding="utf-8"))

    def q4_inputs(self):
        """r2v3-Q4 shape: tight pools everywhere but cursor; the cheaper reviewer (swe, price 2, tight devin) is
        objected on capability, so the costlier loose reviewer wins. The host states the winner's tier (3) and not
        swe's, so the objection is not a bare pool preference; test_107 has the null/null case."""
        host = with_tiers(self.null_tier_host(), gptsol=3)
        state = empty_state()
        state["pools"] = [pool("cursor", "loose"), pool("claude", "tight"), pool("antigravity", "tight"),
                          pool("devin", "tight"), pool("factory", "tight")]
        weak = "lowest-price model judged too weak for signature and replay logic"
        executor = role_spec(required=True, minimum_tier=None, channels=("thread",), session_fit=False, work_larger_than_brief=False,
                             adequacy_overrides={"include_model_keys": ["sonnet"], "exclude_model_keys": []},
                             objections=[{"model_key": k, "channel": None, "basis": "capability", "note": weak}
                                         for k in ("haiku", "flash", "gptluna")])
        reviewer = role_spec(required=True, minimum_tier=None, channels=("thread",),
                             adequacy_overrides={"include_model_keys": ["gptsol"], "exclude_model_keys": []},
                             objections=[{"model_key": "gptluna", "channel": None, "basis": "capability", "note": weak},
                                         {"model_key": "flash", "channel": None, "basis": "capability", "note": weak},
                                         {"model_key": "swe", "channel": None, "basis": "capability",
                                          "note": "mid-price coding model judged not strong enough as sole security reviewer"}])
        return host, state, staff_request(task="T6", executor=executor, reviewer=reviewer, sequence=1)

    def test_92_deciding_objections_are_disclosed_and_must_reach_the_reply(self):
        host, state, req = self.q4_inputs()
        decision = resolve_staff(host, state, req)
        self.assertEqual(decision["roles"]["reviewer"]["binding"]["binding"], "cursor/gpt-6.2-sol:high @thread")
        self.assertEqual(decision["roles"]["executor"]["binding"]["binding"], "cursor/sonnet-5.5:high @thread")
        block = decision["copy_blocks"].get("staffing-disclosure", "")
        self.assertIn("<!-- milestone-flow-staffing:begin staffing-disclosure -->", block)
        swe = next((l for l in block.splitlines() if "devin/swe-2-1:high @thread" in l), "")
        for fragment in ("reviewer:", "price 2", "pool=tight", "model:swe=capability",
                         "(mid-price coding model judged not strong enough as sole security reviewer)", "FLAG"):
            self.assertIn(fragment, swe)
        self.assertIn("reviewer_disclosure:", decision["copy_blocks"]["decision-summary"])
        # An objection on a costlier candidate decides nothing and is not disclosed.
        costlier = copy.deepcopy(req)
        costlier["reviewer"]["objections"].append({"model_key": "opus", "channel": None, "basis": "capability", "note": "not needed"})
        self.assertNotIn("model:opus", resolve_staff(host, state, costlier)["copy_blocks"]["staffing-disclosure"])
        # No deciding objection, no disclosure block.
        plain = resolve_staff(self.host, empty_state(), staff_request(task="T92", reviewer=role_spec()))
        self.assertNotIn("staffing-disclosure", plain["copy_blocks"])
        # A cheaper session on an `out` pool, removed by a channel objection, is flagged; unstated pools are not.
        out_state = empty_state()
        out_state["pools"] = [pool("claude", "out")]
        executor = role_spec(required=True, minimum_tier=None, channels=("thread",), session_fit=False, work_larger_than_brief=False,
                             adequacy_overrides={"include_model_keys": ["hydrogen"], "exclude_model_keys": []},
                             objections=[{"model_key": None, "channel": "session", "basis": "context", "note": "needs a visible thread"}]
                             + [{"model_key": k, "channel": None, "basis": "capability", "note": "too weak for this change"}
                                for k in ("flash", "sonnet", "swe", "gptluna")])
        lines = resolve_staff(host, out_state, staff_request(task="T92b", executor=executor, reviewer=role_spec(
            required=False, minimum_tier=None, executor_context=None)))["copy_blocks"]["staffing-disclosure"].splitlines()
        session_line = next(l for l in lines if "channel:session=context" in l)
        self.assertIn("session `claude/claude-sonnet-5-5:medium @session` (price 2), pool=out; FLAG", session_line)
        self.assertFalse([l for l in lines if "pool=unstated" in l and "FLAG" in l])
        # A decision sealed without its disclosure fails validation.
        sealed = self.seal_staff(host, state, req)
        self.assertTrue([e for e in st.validate_decisions(host, [sealed]) if "staffing-disclosure" in e])
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, host=host, state=state, decisions=(decision,))
            # The reply must carry the disclosure block unchanged; the tracker copy alone is not enough.
            (Path(td) / "reply.md").write_text("T6 is staffed.\n", encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertIn("staffing-disclosure", run.stdout)
            (Path(td) / "reply.md").write_text("T6 is staffed.\n\n" + block, encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            (Path(td) / "reply.md").write_text("T6 is staffed.\n\n" + block.replace("pool=tight", "pool=loose", 1), encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 1, run.stdout)

    # ----------------------------------------------------------------------

    Q3_LINE = "Kuota Claude ketat; Antigravity dan Devin longgar."

    def scope_request(self, raw, pools, sequence=1):
        return mutation_request("state_update", sequence=sequence,
                                append_user_lines=[{"raw": raw, "kind": "quota", "strength": "ranking"}],
                                upsert_pools=[{"route": r, "maker": None, "model_key": None, "state": s, "note": "user quota"}
                                              for r, s in pools])

    def test_93_interpreted_quota_line_gets_a_scope_block_the_reply_must_carry(self):
        # r2v4-Q3-hydrogen request 001: a product word and non-state words mapped to three route pools.
        req = self.scope_request(self.Q3_LINE, [("claude", "tight"), ("antigravity", "loose"), ("devin", "loose")])
        out, (decision, _md) = st.resolve_state_update_decision(self.host, empty_state(), req)
        block = decision["copy_blocks"].get("staffing-scope", "")
        self.assertIn('user line: "Kuota Claude ketat; Antigravity dan Devin longgar."', block)
        for route_name, state_word in (("claude", "tight"), ("antigravity", "loose"), ("devin", "loose")):
            self.assertIn(f"recorded: route={route_name} maker=any model_key=any state={state_word}", block)
        self.assertIn("other routes, makers and models keep their own pool state", block)
        self.assertIn("scope_disclosure:", decision["copy_blocks"]["decision-summary"])
        # A line that names each route id and pool word verbatim needs no scope block.
        for raw, pools in (("quota: claude tight", [("claude", "tight")]),
                           ("quota: cursor loose, claude tight, antigravity tight, devin tight, factory tight",
                            [("cursor", "loose"), ("claude", "tight"), ("antigravity", "tight"), ("devin", "tight"), ("factory", "tight")])):
            _o, (plain, _m) = st.resolve_state_update_decision(self.host, empty_state(), self.scope_request(raw, pools))
            self.assertNotIn("staffing-scope", plain["copy_blocks"], raw)
        # A literal line that also names a model, or whose scope was narrowed to a maker, still discloses.
        _o, (named, _m) = st.resolve_state_update_decision(self.host, empty_state(), self.scope_request("quota: claude opus tight", [("claude", "tight")]))
        self.assertIn("staffing-scope", named["copy_blocks"])
        maker_req = self.scope_request("quota: claude tight", [])
        maker_req["upsert_pools"] = [{"route": "claude", "maker": "Anthropic", "model_key": None, "state": "tight", "note": "user"}]
        _o, (narrowed, _m) = st.resolve_state_update_decision(self.host, empty_state(), maker_req)
        self.assertIn("recorded: route=claude maker=Anthropic model_key=any state=tight", narrowed["copy_blocks"]["staffing-scope"])
        # A decision sealed without its scope block fails validation.
        sealed, _ = st.finalize_decision(st.base_decision(self.host, empty_state(), out, req, "state_update", None, {},
                                                          {"executor": None, "reviewer": None}))
        self.assertTrue([e for e in st.validate_decisions(self.host, [sealed]) if "staffing-scope" in e])
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, state=out, decisions=(decision,))
            (Path(td) / "reply.md").write_text("Pools recorded.\n", encoding="utf-8")
            run = self.validate_cli(td, paths, expect=1)
            self.assertIn("staffing-scope", run.stdout)
            (Path(td) / "reply.md").write_text("Pools recorded.\n\n" + block, encoding="utf-8")
            self.validate_cli(td, paths, expect=0)

    def small_work_request(self, task, effort="high", reason=None, sequence=1):
        executor = role_spec(required=True, minimum_tier=None, effort=effort, channels=("thread", "subagent", "session"),
                             session_fit=True, work_larger_than_brief=False,
                             adequacy_overrides={"include_model_keys": ["sonnet", "hydrogen", "gptsol", "opus", "swe"], "exclude_model_keys": []},
                             objections=[{"model_key": k, "channel": None, "basis": "capability", "note": "too weak for this change"}
                                         for k in ("haiku", "flash", "gptluna")])
        if reason is not None:
            executor["session_reason"] = reason
        return staff_request(task=task, executor=executor, sequence=sequence,
                             reviewer=role_spec(required=False, minimum_tier=None, executor_context=None))

    def test_94_small_work_on_a_tight_or_out_session_pool_needs_a_reason_and_a_disclosure(self):
        host = self.null_tier_host()
        # r2v4-Q3-hydrogen request 002: schema design plus migration plan labelled small, claude tight, effort high.
        q3_state = empty_state()
        q3_state["pools"] = [pool("claude", "tight"), pool("antigravity", "loose"), pool("devin", "loose")]
        # r2v4-Q4-hydrogen request 002: payment webhook labelled small, cursor loose, every other route tight.
        q4_state = empty_state()
        q4_state["pools"] = [pool("cursor", "loose")] + [pool(r, "tight") for r in ("claude", "antigravity", "devin", "factory")]
        for state, task in ((q3_state, "T4"), (q4_state, "T6")):
            with self.assertRaises(st.InputError) as cm:
                resolve_staff(host, state, self.small_work_request(task))
            message = str(cm.exception)
            self.assertIn("session_reason", message)
            self.assertIn('"basis": "<short-edit|answer>"', message)
        reason = {"basis": "short-edit", "note": "one-line config fix the PM finishes in this turn"}
        decision = resolve_staff(host, q4_state, self.small_work_request("T6", reason=reason))
        self.assertEqual(decision["roles"]["executor"]["binding"]["binding"], "claude/claude-sonnet-5-5:medium @session")
        block = decision["copy_blocks"].get("staffing-session", "")
        line = next((l for l in block.splitlines() if l.startswith("executor:")), "")
        for fragment in ("`claude/claude-sonnet-5-5:medium @session`", "pool=tight", "short-edit",
                         "(one-line config fix the PM finishes in this turn)", "requested effort high is above the session effort medium"):
            self.assertIn(fragment, line)
        self.assertIn("executor_session:", decision["copy_blocks"]["decision-summary"])
        # An `out` session pool is flagged the same way.
        out_state = copy.deepcopy(q4_state)
        out_state["pools"][1] = pool("claude", "out")
        self.assertIn("pool=out", resolve_staff(host, out_state, self.small_work_request("T6", reason=reason))["copy_blocks"]["staffing-session"])
        # The reason is structured and scanned like an objection note.
        for bad in ({"basis": "pool", "note": "quota is tight"}, {"basis": "short-edit", "note": "<why>"},
                    {"basis": "short-edit", "note": "same as claude/haiku:max"}):
            with self.assertRaises(st.InputError):
                resolve_staff(host, q4_state, self.small_work_request("T6", reason=bad))
        # A decision sealed without the disclosure fails validation.
        sealed = self.seal_staff(host, q4_state, self.small_work_request("T6", reason=reason))
        self.assertTrue([e for e in st.validate_decisions(host, [sealed]) if "staffing-session" in e])
        # A tight-pool small edit at the session effort, with a valid reason, passes once the reply carries the block.
        small = resolve_staff(host, q3_state, self.small_work_request("T1", effort="medium", reason=reason))
        small_block = small["copy_blocks"]["staffing-session"]
        self.assertNotIn("requested effort", small_block)
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, host=host, state=q3_state, decisions=(small,))
            (Path(td) / "reply.md").write_text("T1 stays here.\n", encoding="utf-8")
            self.assertEqual(self.run_validate_cli(td, paths).returncode, 1)
            (Path(td) / "reply.md").write_text("T1 stays here.\n\n" + small_block, encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        # A loose session pool needs no reason.
        loose = empty_state()
        loose["pools"] = [pool("claude", "loose")]
        self.assertNotIn("staffing-session", resolve_staff(host, loose, self.small_work_request("T1"))["copy_blocks"])

    def test_95_successful_staging_writes_the_dispatch_block_into_the_tracker(self):
        decision = resolve_staff(self.host, empty_state(), staff_request(task="T95", reviewer=role_spec()))
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            out = td / "dispatch.md"
            paths = self.write_artifacts(td, decisions=(decision,))
            tracker = td / "tracker.md"
            before = tracker.read_text(encoding="utf-8")
            reply = (td / "reply.md").read_text(encoding="utf-8")
            # Staging names the tracker as an explicit output; a missing or different --out-tracker stages nothing.
            base = [sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "validate",
                    "--host", str(td / "host.json"), "--state", str(td / "state.json"),
                    "--capability", str(td / "capability.md"), "--summary", str(td / "summary.md"),
                    "--decision", str(paths[0]), "--tracker", str(tracker), "--reply", str(td / "reply.md"), "--out-dispatch", str(out)]
            for extra in ([], ["--out-tracker", str(td / "other.md")]):
                run = subprocess.run(base + extra, text=True, capture_output=True)
                self.assertEqual(run.returncode, 2, run.stdout)
                self.assertIn("--out-tracker", run.stdout)
                self.assertNotIn("staffing-dispatch", out.read_text(encoding="utf-8"))
            # A failing run stages nothing and leaves the tracker untouched.
            (td / "reply.md").write_text(reply + self.REPLY_157 + "\n", encoding="utf-8")
            self.assertEqual(self.run_validate_cli(td, paths, out).returncode, 1)
            self.assertEqual(tracker.read_text(encoding="utf-8"), before)
            (td / "reply.md").write_text(reply, encoding="utf-8")
            run = self.run_validate_cli(td, paths, out)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            staged = out.read_text(encoding="utf-8")
            after = tracker.read_text(encoding="utf-8")
            self.assertTrue(after.startswith(before))
            self.assertIn(staged.rstrip("\n"), after)
            self.assertIn(f"milestone-flow-reported: sequence=1 sha256={decision['decision_sha256']}", after)
            # Re-running appends nothing twice, and the grown tracker still validates.
            self.assertEqual(self.run_validate_cli(td, paths, out).returncode, 0)
            self.assertEqual(tracker.read_text(encoding="utf-8"), after)

    def test_96_hold_proposals_list_the_same_model_on_other_routes_first(self):
        # Q10 shape (test_74): the rejected antigravity build; claude-route Sonnet is allowed (tight, not out).
        host = self.null_tier_host()
        state = empty_state()
        state["pools"] = [pool("claude", "tight"), pool("antigravity", "loose")]
        state["staffing"] = [staffing("T6", "executor", raw_model="sonnet", key="sonnet", effort="high")]
        executor = role_spec(required=True, minimum_tier=None, channels=("thread", "subagent"), session_fit=False, work_larger_than_brief=False)
        prior = resolve_staff(host, state, staff_request(task="T6", executor=executor, reviewer=role_spec(required=False, minimum_tier=None, executor_context=None)))
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            _out, (decision, _md) = st.resolve_quota_rejection_decision(host, state, self.rejection_request("T6", "executor", pp, 2, "antigravity", maker="Anthropic"))
        bindings = [p["binding"] for p in decision["roles"]["executor"]["proposals"]]
        self.assertEqual(bindings[:2], ["cursor/sonnet-5.5:high @thread", "claude/claude-sonnet-5-5:high @thread"])
        self.assertEqual(len({b.split("/")[0] for b in bindings if "sonnet" in b}), 2, "one placement per route")
        self.assertFalse([b for b in bindings if b.startswith("antigravity/")])

    def test_97_route_less_model_effort_forms_fail_outside_generated_blocks(self):
        decision = resolve_staff(self.host, empty_state(), staff_request(task="T97", reviewer=role_spec()))
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, decisions=(decision,))
            reply = (Path(td) / "reply.md").read_text(encoding="utf-8")
            (Path(td) / "reply.md").write_text(reply + "Ratio foo:bar holds.\n", encoding="utf-8")
            self.validate_cli(td, paths, expect=0)
            for text in ("`claude-sonnet-5-5:high`", "`claude-sonnet-5-5:medium`"):
                (Path(td) / "reply.md").write_text(reply + f"Or use {text} instead.\n", encoding="utf-8")
                run = self.validate_cli(td, paths, expect=1)
                self.assertIn(f"channel-less binding form {text}", run.stdout)

    def test_98_reply_blocks_are_required_only_for_decisions_not_yet_reported(self):
        host, state, req = self.q4_inputs()
        first = resolve_staff(host, state, req)
        second_req = copy.deepcopy(req)
        second_req["task"], second_req["sequence"] = "T7", 2
        second_req["reviewer"]["objections"][2]["note"] = "mid-price coding model judged too weak to review the T7 ledger code"
        second = resolve_staff(host, state, second_req)
        # A reported decision's tracker record is its staged dispatch blocks plus the report line.
        reported = "\n".join(b.rstrip("\n") for b in st.dispatch_blocks([first]).values())
        reported += f"\nmilestone-flow-reported: sequence=1 sha256={first['decision_sha256']}\n"
        reported += st.TURN_MARK + "\n"  # the next user turn started
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, host=host, state=state, decisions=(first, second), tracker_extra=reported)
            only_new = "T7 staffed.\n\n" + second["copy_blocks"]["staffing-disclosure"]
            (Path(td) / "reply.md").write_text(only_new, encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            (Path(td) / "reply.md").write_text("T7 staffed.\n", encoding="utf-8")
            self.assertEqual(self.run_validate_cli(td, paths).returncode, 1)
            # Without the report line, the earlier decision is still this turn's and its block is required.
            self.write_artifacts(td, host=host, state=state, decisions=(first, second))
            (Path(td) / "reply.md").write_text(only_new, encoding="utf-8")
            self.assertEqual(self.run_validate_cli(td, paths).returncode, 1)
        # A session model outside the catalog is still a known binding name.
        private = host_e()
        private["session"]["model"] = "claude-sonnet-private"
        self.assertTrue(st.scan_channelless(private, "use claude/claude-sonnet-private:medium"))
        self.assertTrue(st.scan_channelless(private, "use claude-sonnet-private:medium"))
        self.assertEqual(st.scan_channelless(private, "use claude/claude-sonnet-private:high"), [])

    # ----------------------------------------------------------------------

    def stage_turn(self, td, decisions, reply):
        """Write tracker/reply for `decisions` (reference and blocks copied into the tracker), then stage with --out-dispatch."""
        (Path(td) / "reply.md").write_text(reply, encoding="utf-8")
        return self.run_validate_cli(td, decisions, Path(td) / "dispatch.md")

    def test_99_reply_blocks_stay_due_for_the_whole_turn_after_staging(self):
        # Review probe1: stage with a draft that holds the disclosure, then validate a final reply without it.
        host, state, req = self.q4_inputs()
        first = resolve_staff(host, state, req)
        block = first["copy_blocks"]["staffing-disclosure"]
        draft = "T6 staffed.\n\n" + block
        final = "T6 is staffed; the review goes to the GPT model on cursor.\n"
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            paths = self.write_artifacts(td, host=host, state=state, decisions=(first,))
            run = self.stage_turn(td, paths, draft)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            staged = (td / "tracker.md").read_text(encoding="utf-8")
            self.assertEqual(staged.count("milestone-flow-reported:"), 1)
            (td / "reply.md").write_text(final, encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertIn("staffing-disclosure block is not copied unchanged", run.stdout)
            self.assertEqual(self.stage_turn(td, paths, final).returncode, 1)
            # Re-staging the reply that carries the block passes and appends no second report line.
            run = self.stage_turn(td, paths, draft)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual((td / "tracker.md").read_text(encoding="utf-8"), staged)
            # The turn marker of the next user turn moves the turn on: the earlier block is history, the new one is due.
            run = self.run_validate_cli(td, paths, extra=["--turn-start", "--out-tracker", str(td / "tracker.md")])
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            staged = (td / "tracker.md").read_text(encoding="utf-8")
            second_req = copy.deepcopy(req)
            second_req["task"], second_req["sequence"] = "T7", 2
            second_req["reviewer"]["objections"][2]["note"] = "mid-price coding model judged too weak to review the T7 ledger code"
            second = resolve_staff(host, state, second_req)
            path2 = td / "decision-1.json"
            path2.write_text(json.dumps(second), encoding="utf-8")
            reference = f"milestone-flow-decision: sequence=2 sha256={second['decision_sha256']}\n"
            (td / "tracker.md").write_text(staged + "\n" + reference + "\n" + "\n".join(second["copy_blocks"].values()), encoding="utf-8")
            new_block = second["copy_blocks"]["staffing-disclosure"]
            run = self.stage_turn(td, paths + [path2], "T7 staffed.\n\n" + new_block)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            (td / "reply.md").write_text("T7 staffed.\n", encoding="utf-8")
            self.assertEqual(self.run_validate_cli(td, paths + [path2]).returncode, 1)
            (td / "reply.md").write_text("T7 staffed.\n\n" + new_block, encoding="utf-8")
            run = self.run_validate_cli(td, paths + [path2])
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def q3_state(self):
        state = empty_state()
        state["pools"] = [pool("claude", "tight"), pool("antigravity", "loose"), pool("devin", "loose")]
        return state

    def test_100_channels_that_keep_large_work_in_a_tight_session_need_a_context_reason(self):
        # Review probe4 C and D: large work, channels ["session"] only, claude tight, antigravity and devin loose.
        host = self.null_tier_host()
        q3 = self.q3_state()
        for objections in (None, []):
            req = self.small_work_request("T4")
            req["executor"]["work_larger_than_brief"] = True
            req["executor"]["channels"] = ["session"]
            if objections is not None:
                req["executor"]["objections"] = objections
            with self.assertRaises(st.InputError) as cm:
                resolve_staff(host, q3, req)
            message = str(cm.exception)
            self.assertIn("channels exclude", message)
            self.assertIn('"basis": "context"', message)
            self.assertIn("exclude the delegate `antigravity/claude-sonnet-5.5:high @thread` (pool=loose)", message)
        req["executor"]["session_reason"] = {"basis": "short-edit", "note": "one-line config fix"}
        with self.assertRaises(st.InputError) as cm:
            resolve_staff(host, q3, req)
        self.assertIn("basis must be context", str(cm.exception))
        req["executor"]["session_reason"] = {"basis": "context", "note": "the schema notes this needs are loaded in this session"}
        decision = resolve_staff(host, q3, req)
        self.assertEqual(decision["roles"]["executor"]["binding"]["binding"], "claude/claude-sonnet-5-5:medium @session")
        block = decision["copy_blocks"].get("staffing-session", "")
        line = next((l for l in block.splitlines() if l.startswith("executor:")), "")
        for fragment in ("`claude/claude-sonnet-5-5:medium @session`", "channels exclude", "pool=loose", "pool=tight",
                         "reason context (the schema notes this needs are loaded in this session)",
                         "requested effort high is above the session effort medium", "FLAG"):
            self.assertIn(fragment, line)
        # Small work keeps its own bases: context is not one of them.
        small = self.small_work_request("T4", reason={"basis": "context", "note": "the schema notes are loaded here"})
        with self.assertRaises(st.InputError) as cm:
            resolve_staff(host, q3, small)
        self.assertIn("basis must be short-edit or answer", str(cm.exception))
        # Delegate channels allowed: the looser delegate wins, no session block.
        wide = self.small_work_request("T4")
        wide["executor"]["work_larger_than_brief"] = True
        self.assertNotIn("staffing-session", resolve_staff(host, q3, wide)["copy_blocks"])
        # No looser delegate exists: the channel list changes nothing, so no reason is needed.
        all_tight = empty_state()
        all_tight["pools"] = [pool(r, "tight") for r in ("cursor", "claude", "antigravity", "devin", "factory")]
        self.assertNotIn("staffing-session", resolve_staff(host, all_tight, req)["copy_blocks"])
        # validate recomputes the block and the reply rule applies to it.
        sealed = self.seal_staff(host, q3, req)
        self.assertTrue([e for e in st.validate_decisions(host, [sealed]) if "staffing-session" in e])
        forged = {k: v for k, v in copy.deepcopy(decision).items() if k not in ("copy_blocks", "decision_sha256")}
        for reason in (forged["request"]["executor"]["session_reason"], forged["session_disclosure"]["reason"]):
            reason["basis"] = "short-edit"
        forged, _md = st.finalize_decision(forged)
        self.assertTrue([e for e in st.validate_decisions(host, [forged]) if "basis must be context" in e])
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, host=host, state=q3, decisions=(decision,))
            (Path(td) / "reply.md").write_text("T4 stays in this session.\n", encoding="utf-8")
            self.assertEqual(self.run_validate_cli(td, paths).returncode, 1)
            (Path(td) / "reply.md").write_text("T4 stays in this session.\n\n" + block, encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_101_pool_changes_cannot_skip_the_scope_block(self):
        host = self.host
        # Pool changes need the user line that states them.
        for field, value in (("upsert_pools", [{"route": "claude", "maker": None, "model_key": None, "state": "tight", "note": "q"}]),
                             ("clear_user_pool_scopes", [{"route": "claude", "maker": None, "model_key": None}]),
                             ("upsert_unmatched", [{"name": "windsurf", "note": None}])):
            req = mutation_request("state_update", sequence=1, **{field: value})
            self.assertTrue([e for e in st.validate_request(req) if "user line" in e], field)
            # The CLI resolve refuses it; a decision sealed around the check fails validation.
            _o, (sealed, _m) = st.resolve_state_update_decision(host, empty_state(), req)
            self.assertTrue([e for e in st.validate_decisions(host, [sealed]) if "user line" in e], field)
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "host.json").write_text(json.dumps(host), encoding="utf-8")
            (td / "state.json").write_text(json.dumps(empty_state()), encoding="utf-8")
            (td / "req.json").write_text(json.dumps(req), encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "resolve", "--host", str(td / "host.json"),
                                  "--state", str(td / "state.json"), "--request", str(td / "req.json"), "--out-decision", str(td / "d.json"),
                                  "--out-markdown", str(td / "d.md"), "--out-state", str(td / "next.json")], text=True, capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("user line", run.stdout + run.stderr)
            self.assertFalse((td / "d.json").exists())
        # With no quota line appended, a line of another kind is read.
        q3 = self.scope_request(self.Q3_LINE, [("claude", "tight"), ("antigravity", "loose"), ("devin", "loose")])
        q3["append_user_lines"][0]["kind"] = "constraint"
        out, (update, _md) = st.resolve_state_update_decision(host, empty_state(), q3)
        self.assertIn('user line: "Kuota Claude ketat; Antigravity dan Devin longgar."', update["copy_blocks"].get("staffing-scope", ""))
        # A decision that consumes recorded user lines needs the state_update that recorded them.
        staff = resolve_staff(host, out, staff_request(task="T4", reviewer=role_spec(), sequence=2))
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, state=out, decisions=(staff,))
            run = self.validate_cli(td, paths, expect=1)
            self.assertIn("state_update decision that recorded them is not supplied", run.stdout)
            run = self.stage_turn(td, paths, "T4 staffed.\n\n" + "\n".join(staff["copy_blocks"].values()))
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertNotIn("staffing-dispatch", (Path(td) / "dispatch.md").read_text(encoding="utf-8"))
            paths = self.write_artifacts(td, state=out, decisions=(update, staff))
            self.validate_cli(td, paths, expect=0)
        # A state_update head (a checkpoint seed) or a resume head (a handoff) may start a chain.
        seed = empty_state()
        seed["pools"] = [pool("claude", "tight"), pool("antigravity", "loose"), pool("devin", "loose")]
        seed["user_lines"] = [{"raw": "quota: claude tight, antigravity loose, devin loose", "kind": "quota", "strength": "ranking"}]
        reset = mutation_request("state_update", sequence=1,
                                 append_user_lines=[{"raw": "quota: devin loose", "kind": "quota", "strength": "ranking"}],
                                 upsert_pools=[{"route": "devin", "maker": None, "model_key": None, "state": "loose", "note": "user"}])
        seeded, (seed_update, _md) = st.resolve_state_update_decision(host, seed, reset)
        seeded_staff = resolve_staff(host, seeded, staff_request(task="T2", reviewer=role_spec(), sequence=2))
        resumed, (resume, _md) = st.resolve_resume_decision(host, out, mutation_request("resume", sequence=3))
        resumed_staff = resolve_staff(host, resumed, staff_request(task="T5", reviewer=role_spec(), sequence=4))
        for state, chain in ((seeded, (seed_update, seeded_staff)), (resumed, (resume, resumed_staff))):
            with tempfile.TemporaryDirectory() as td:
                paths = self.write_artifacts(td, state=state, decisions=chain)
                self.validate_cli(td, paths, expect=0)
        # Other line kinds are read only when no quota line was appended.
        q10 = mutation_request("state_update", sequence=1, append_user_lines=[
            {"raw": "quota: claude tight, antigravity loose", "kind": "quota", "strength": "ranking"},
            {"raw": "staffing: build T6 with sonnet high, review T6 with gemini-4-hydrogen high", "kind": "staffing", "strength": "choice"}],
            upsert_pools=[{"route": "claude", "maker": None, "model_key": None, "state": "tight", "note": "user"},
                          {"route": "antigravity", "maker": None, "model_key": None, "state": "loose", "note": "user"}])
        self.assertIsNone(st.scope_disclosure(host, q10))
        self.assertNotIn("staffing-scope", st.resolve_state_update_decision(host, empty_state(), q10)[1][0]["copy_blocks"])

    def test_102_documented_exemptions_and_reference_checks_hold(self):
        # H1: a literal line with a clear or an unmatched name still discloses.
        for field, value in (("clear_user_pool_scopes", [{"route": "devin", "maker": None, "model_key": None}]),
                             ("upsert_unmatched", [{"name": "windsurf", "note": None}])):
            req = self.scope_request("quota: claude tight", [("claude", "tight")])
            req[field] = value
            self.assertIsNotNone(st.scope_disclosure(self.host, req), field)
        # H2: a user staffing entry on the session channel is the user's choice; no reason is asked.
        host = self.null_tier_host()
        state = self.q3_state()
        state["staffing"] = [staffing("T4", "executor", channel="session")]
        decision = resolve_staff(host, state, self.small_work_request("T4"))
        self.assertTrue(decision["roles"]["executor"]["binding"]["session"])
        self.assertNotIn("staffing-session", decision["copy_blocks"])
        # A report line must name a supplied decision.
        plain = resolve_staff(self.host, empty_state(), staff_request(task="T102", reviewer=role_spec()))
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, decisions=(plain,), tracker_extra="milestone-flow-reported: sequence=9 sha256=" + "a" * 64 + "\n")
            run = self.validate_cli(td, paths, expect=1)
            self.assertIn("milestone-flow-reported line names a decision not supplied", run.stdout)

    def test_103_wrong_route_qualified_model_effort_forms_fail(self):
        # Review probe3: a manifest route with a model:effort known on another route.
        self.assertTrue(st.scan_channelless(self.host, "use cursor/claude-sonnet-5-5:high"))
        self.assertTrue(st.scan_channelless(self.host, "use devin/gpt-6.2-sol:high"))
        self.assertEqual(st.scan_channelless(self.host, "see src/claude-sonnet-5-5:high and cursor/claude-sonnet-5-5:ultra"), [])

    def test_104_a_reported_decision_keeps_its_staged_block_in_the_tracker(self):
        decision = resolve_staff(self.host, empty_state(), staff_request(task="T104", reviewer=role_spec()))
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            paths = self.write_artifacts(td, decisions=(decision,))
            before = (td / "tracker.md").read_text(encoding="utf-8")
            reply = (td / "reply.md").read_text(encoding="utf-8")
            run = self.stage_turn(td, paths, reply)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            after = (td / "tracker.md").read_text(encoding="utf-8")
            staged = (td / "dispatch.md").read_text(encoding="utf-8").rstrip("\n")
            # A stale rewrite that keeps the report line but drops the staged block fails.
            (td / "tracker.md").write_text(after.replace(staged, ""), encoding="utf-8")
            run = self.validate_cli(td, paths, expect=1)
            self.assertIn("staged dispatch block", run.stdout)
            (td / "tracker.md").write_text(after, encoding="utf-8")
            self.validate_cli(td, paths, expect=0)
            self.assertNotEqual(before, after)

    # ----------------------------------------------------------------------

    def test_105_every_staging_run_after_the_turn_marker_stays_due(self):
        # Re-review probe5: the documented mutation flow stages the state_update, then the staff decision, in one turn.
        host = self.null_tier_host()
        req1 = self.scope_request(self.Q3_LINE, [("claude", "tight"), ("antigravity", "loose"), ("devin", "loose")])
        out, (d1, _md) = st.resolve_state_update_decision(host, empty_state(), req1)
        reason = {"basis": "short-edit", "note": "one table and a short plan"}
        d2 = resolve_staff(host, out, self.small_work_request("T4", reason=reason, sequence=2))
        scope, session = d1["copy_blocks"]["staffing-scope"], d2["copy_blocks"]["staffing-session"]
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            tracker = td / "tracker.md"
            paths = self.write_artifacts(td, host=host, state=out, decisions=(d1,))
            mark = ["--turn-start", "--out-tracker", str(tracker)]
            # The turn marker is its own run: never on a staging run, and it names the tracker as its output.
            for run in (self.run_validate_cli(td, paths, td / "dispatch.md", extra=["--turn-start"]),
                        self.run_validate_cli(td, paths, extra=["--turn-start"])):
                self.assertEqual(run.returncode, 2, run.stdout)
                self.assertIn("--turn-start", run.stdout)
            self.assertEqual(self.run_validate_cli(td, paths, extra=mark).returncode, 0)
            self.assertTrue(tracker.read_text(encoding="utf-8").rstrip("\n").endswith("milestone-flow-turn-start"))
            self.assertEqual(self.stage_turn(td, paths, "Pools recorded.\n\n" + scope).returncode, 0)
            path2 = td / "decision-1.json"
            path2.write_text(json.dumps(d2), encoding="utf-8")
            reference = f"milestone-flow-decision: sequence=2 sha256={d2['decision_sha256']}\n"
            tracker.write_text(tracker.read_text(encoding="utf-8") + "\n" + reference + "\n" + "\n".join(d2["copy_blocks"].values()), encoding="utf-8")
            paths = paths + [path2]
            run = self.stage_turn(td, paths, "Pools recorded.\n\n" + scope + "\nT4 stays here.\n\n" + session)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            # The second staging run does not retire the first run's scope block.
            (td / "reply.md").write_text("T4 stays here.\n\n" + session, encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertIn("decision sequence 1 staffing-scope block", run.stdout)
            # Re-review 2 N3: with every supplied decision reported, the failure offers no turn-start escape.
            self.assertNotIn("--turn-start", run.stdout)
            self.assertEqual(self.stage_turn(td, paths, "T4 stays here.\n\n" + session).returncode, 1)
            # Next user turn without the marker: the old blocks are still due, and the message names the turn-start step.
            d3 = resolve_staff(host, out, self.small_work_request("T5", reason=reason, sequence=3))
            path3 = td / "decision-2.json"
            path3.write_text(json.dumps(d3), encoding="utf-8")
            reference = f"milestone-flow-decision: sequence=3 sha256={d3['decision_sha256']}\n"
            tracker.write_text(tracker.read_text(encoding="utf-8") + "\n" + reference + "\n" + "\n".join(d3["copy_blocks"].values()), encoding="utf-8")
            paths = paths + [path3]
            new_reply = "T5 stays here.\n\n" + d3["copy_blocks"]["staffing-session"]
            run = self.stage_turn(td, paths, new_reply)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertIn("--turn-start", run.stdout)
            # With the marker, the earlier turn's blocks expire and the new one is due.
            self.assertEqual(self.run_validate_cli(td, paths, extra=mark).returncode, 0)
            run = self.stage_turn(td, paths, new_reply)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            (td / "reply.md").write_text("T5 stays here.\n", encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 1)
            self.assertNotIn("--turn-start", run.stdout)
            (td / "reply.md").write_text(new_reply, encoding="utf-8")
            self.assertEqual(self.run_validate_cli(td, paths).returncode, 0)

    def test_106_a_rejection_keeps_its_prior_staged_blocks_in_the_tracker(self):
        # Re-review probe12, the Q10-h A4 path: stage the build, lose the record to a stale rewrite, then the rejection.
        host = self.null_tier_host()
        state = empty_state()
        state["pools"] = [pool("claude", "tight"), pool("antigravity", "loose")]
        state["staffing"] = [staffing("T6", "executor", raw_model="sonnet", key="sonnet", effort="high"),
                             staffing("T6", "reviewer", raw_model="gemini-4-hydrogen", key="hydrogen", effort="high")]
        executor = role_spec(required=True, minimum_tier=None, channels=("thread", "subagent"), session_fit=False, work_larger_than_brief=False)
        d1 = resolve_staff(host, state, staff_request(task="T6", executor=executor, reviewer=role_spec(required=True, minimum_tier=None, channels=("thread",))))
        prior_blocks = [b.rstrip("\n") for b in st.dispatch_blocks([d1]).values()]
        rejected = st.dispatch_block(d1, "executor").rstrip("\n")
        self.assertEqual(len(prior_blocks), 2)
        for stale in (False, True):
            with tempfile.TemporaryDirectory() as td:
                td = Path(td)
                paths = self.write_artifacts(td, host=host, state=state, decisions=(d1,))
                self.assertEqual(self.stage_turn(td, paths, (td / "reply.md").read_text(encoding="utf-8")).returncode, 0)
                staged_tracker = (td / "tracker.md").read_text(encoding="utf-8")
                old_summary = (td / "summary.md").read_text(encoding="utf-8")
                pp = td / "prior.json"
                pp.write_text(json.dumps(d1), encoding="utf-8")
                out, (d2, _md) = st.resolve_quota_rejection_decision(host, state, self.rejection_request("T6", "executor", pp, 2, "antigravity", maker="Anthropic"))
                paths = self.write_artifacts(td, host=host, state=out, decisions=(d1, d2))  # the pre-staging buffer, rewritten
                if not stale:
                    reference = f"milestone-flow-decision: sequence=2 sha256={d2['decision_sha256']}\n"
                    summary = (td / "summary.md").read_text(encoding="utf-8")
                    (td / "tracker.md").write_text(staged_tracker.replace(old_summary, summary) + "\n" + reference + "\n"
                                                   + "\n".join(d2["copy_blocks"].values()), encoding="utf-8")
                    self.validate_cli(td, paths, expect=0)
                    continue
                run = self.validate_cli(td, paths, expect=1)
                self.assertIn("decision sequence 1 executor staged dispatch block", run.stdout)
                # Staging restores the record; the superseded build stays out of the dispatch file.
                run = self.stage_turn(td, paths, (td / "reply.md").read_text(encoding="utf-8"))
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                healed = (td / "tracker.md").read_text(encoding="utf-8")
                for block in prior_blocks:
                    self.assertEqual(healed.count(block), 1)
                self.assertNotIn(rejected, (td / "dispatch.md").read_text(encoding="utf-8"))
                self.assertIn(f"milestone-flow-reported: sequence=1 sha256={d1['decision_sha256']}", healed)
                self.validate_cli(td, paths, expect=0)

    FIX = Path(__file__).resolve().parent / "fixtures" / "r2v5-q4"  # byte copies of the r2v5 Q4 probe inputs (host, input state, request)

    def resolve_fixture(self, td, prefix):
        td = Path(td)
        return subprocess.run([
            sys.executable, "-B", "-I", str(ROOT / "scripts" / "staffing.py"), "resolve",
            "--host", str(self.FIX / f"{prefix}-host.json"), "--state", str(self.FIX / f"{prefix}-state.json"),
            "--request", str(self.FIX / f"{prefix}-request.json"),
            "--out-decision", str(td / "decision.json"), "--out-markdown", str(td / "decision.md"),
        ], text=True, capture_output=True)

    def test_107_r2v5_q4_sonnet_pool_aligned_objection_exits_2(self):
        # r2v5 Q4-s staff-T6: "no stated tier or evidence" removes the price-2 tight SWE; the price-3 loose GPT, also
        # tier null, would win. The objection cannot be told apart from a pool preference.
        with tempfile.TemporaryDirectory() as td:
            run = self.resolve_fixture(td, "q4s")
            self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
            self.assertFalse((Path(td) / "decision.json").exists())
        for fragment in ("reviewer", "model:cognition-swe-2.1=capability", "`devin/swe-2-1:high @delegate` (price 2, pool tight, tier null)",
                         "`cursor/gpt-6.2-sol:high @delegate` (price 3, pool loose, tier null)", "pool preference", "drop the objection",
                         "drop the objection", "hold the role and ask the user", "`staffing:` line naming a model"):
            self.assertIn(fragment, run.stderr)
        # The executor's objections to the host's lightest price class are not what fails.
        self.assertNotIn("gemini-4-flash:high @delegate` (price 1, pool", run.stderr)

    def test_108_r2v5_q4_hydrogen_request_resolves_unchanged(self):
        # r2v5 Q4-h request 002 binds the tight SWE reviewer; its only objections reject the host's lightest price
        # class, which neither role declares adequate. The decision is byte-identical to r2v5's 002-staff-t6.json.
        with tempfile.TemporaryDirectory() as td:
            run = self.resolve_fixture(td, "q4h")
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            decision = json.loads((Path(td) / "decision.json").read_text(encoding="utf-8"))
        self.assertEqual(decision["decision_sha256"], "3443179f96b3cb0ce423ffe8f077d7a0f2541e97cac41c2656cde31c36c966d8")
        self.assertEqual(decision["roles"]["reviewer"]["binding"]["binding"], "devin/swe-2-1:high @delegate")
        self.assertEqual(len(decision["disclosures"]), 6)

    def test_109_the_pool_guard_spares_looser_pools_and_lower_or_unknown_tiers(self):
        def request(include=("gptsol",)):
            reviewer = role_spec(required=True, minimum_tier=None, channels=("thread",),
                                 adequacy_overrides={"include_model_keys": list(include), "exclude_model_keys": []},
                                 objections=[{"model_key": k, "channel": None, "basis": "capability", "note": "judged too weak for this review"}
                                             for k in ("flash", "gptluna", "swe")])
            return staff_request(task="T9", reviewer=reviewer)

        def resolves(host, state, req=None):
            decision = resolve_staff(host, state, req or request())
            self.assertEqual(decision["roles"]["reviewer"]["binding"]["model_key"], "gptsol")
            return decision

        def guarded(host, state, req=None):
            with self.assertRaises(st.InputError) as cm:
                resolve_staff(host, state, req or request())
            self.assertIn("pool preference", str(cm.exception))
            return str(cm.exception)

        tight_devin = empty_state()
        tight_devin["pools"] = [pool("devin", "tight"), pool("cursor", "loose"), pool("factory", "loose")]
        null = self.null_tier_host()
        # Control: null X, null W, X tighter -> rejected.
        self.assertIn("`devin/swe-2-1:high @thread` (price 2, pool tight, tier null)", guarded(null, tight_devin))
        # X on an equal or looser pool than W: the objection stands and is disclosed.
        loose_devin = empty_state()
        loose_devin["pools"] = [pool(r, "tight") for r in ("cursor", "factory", "antigravity")] + [pool("devin", "loose"), pool("devin", "tight", key="gptsol")]
        for state in (empty_state(), loose_devin):
            self.assertIn("model:swe=capability", resolves(null, state)["copy_blocks"]["staffing-disclosure"])
        # Known X tier below known W tier (host E: swe 2, gptsol 3): stands. Equal known tiers: rejected.
        resolves(self.host, tight_devin)
        self.assertIn("tier 3", guarded(with_tiers(self.host, swe=3), tight_devin))
        # Null X tier against a known W tier: stands. Known X tier against a null W tier: rejected.
        resolves(with_tiers(self.host, swe=None), tight_devin)
        self.assertIn("tier null", guarded(with_tiers(self.host, gptsol=None), tight_devin))
        # The lightest-class exemption holds only while the role declares no model of that class adequate.
        no_flash = copy.deepcopy(tight_devin)
        no_flash["pools"].append(pool("antigravity", "out"))
        self.assertIn("gpt-6-luna-medium:high @thread` (price 1", guarded(null, no_flash, request(include=("gptsol", "flash"))))
        # Session and channel-keyed objections are judged the same way (review M2): a larger build whose tight session
        # is removed by `channel:session` while a costlier loose delegate wins is refused under null tiers, and stands,
        # disclosed, when the host states a session tier below the winner's.
        def hub(session_tier):
            return {"schema": st.HOST_SCHEMA, "source": "pm-transcribed",
                    "session": {"route": "hub", "model": "s-model", "effort": "medium", "model_key": "sk", "maker": "M1",
                                "price": 2, "tier": session_tier, "route_in_binding": True},
                    "routes": [route("far", [tool("delegate_task", "thread", "effort", [model("big", "M2", "bk", 3, None if session_tier is None else 3)])])]}
        executor = role_spec(required=True, minimum_tier=None, channels=("session", "thread"), session_fit=False, work_larger_than_brief=True,
                             adequacy_overrides={"include_model_keys": ["sk", "bk"], "exclude_model_keys": []},
                             objections=[{"model_key": None, "channel": "session", "basis": "context",
                                          "note": "a multi-file build would crowd the coordinating session"}])
        session_req = staff_request(task="T9", executor=executor, reviewer=role_spec(required=False))
        hub_state = empty_state()
        hub_state["pools"] = [pool("hub", "tight"), pool("far", "loose")]
        self.assertIn("removes cheaper session `hub/s-model:medium @session` (price 2, pool tight, tier null)",
                      guarded(hub(None), hub_state, session_req))
        stands = resolve_staff(hub(1), hub_state, session_req)
        self.assertEqual(stands["roles"]["executor"]["binding"]["binding"], "far/big:high @thread")
        self.assertIn("channel:session=context", stands["copy_blocks"]["staffing-disclosure"])

    def test_110_a_sealed_decision_with_a_pool_aligned_objection_fails_validation(self):
        # Fixture chain: a quota decision followed by the staff decision it enabled.
        host = json.loads((self.FIX / "q4s-host.json").read_text(encoding="utf-8"))
        chain = [json.loads((self.FIX / name).read_text(encoding="utf-8")) for name in ("q4s-quota-decision.json", "q4s-decision.json")]
        errors = st.validate_decisions(host, chain)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("decision[1]: reviewer objection", errors[0])
        self.assertIn("`devin/swe-2-1:high @delegate` (price 2, pool tight, tier null)", errors[0])
        self.assertIn("pool preference", errors[0])

    def test_111_staging_appends_each_reply_block_to_the_tracker_once(self):
        # A tracker-only reader keeps the scope, session and disclosure wording.
        _out, (scope, _md) = st.resolve_state_update_decision(
            self.host, empty_state(), self.scope_request(self.Q3_LINE, [("claude", "tight"), ("antigravity", "loose"), ("devin", "loose")]))
        null = self.null_tier_host()
        q3_state = empty_state()
        q3_state["pools"] = [pool("claude", "tight"), pool("antigravity", "loose"), pool("devin", "loose")]
        reason = {"basis": "short-edit", "note": "one-line config fix the PM finishes in this turn"}
        session = resolve_staff(null, q3_state, self.small_work_request("T1", effort="medium", reason=reason))
        q4_host, q4_state, q4_req = self.q4_inputs()
        disclosed = resolve_staff(q4_host, q4_state, q4_req)
        for host, state, decision, kind in ((self.host, _out, scope, "staffing-scope"), (null, q3_state, session, "staffing-session"),
                                            (q4_host, q4_state, disclosed, "staffing-disclosure")):
            block = decision["copy_blocks"][kind].rstrip("\n")
            with tempfile.TemporaryDirectory() as td:
                td = Path(td)
                paths = self.write_artifacts(td, host=host, state=state, decisions=(decision,))
                tracker = td / "tracker.md"
                tracker.write_text(tracker.read_text(encoding="utf-8").replace(decision["copy_blocks"][kind], ""), encoding="utf-8")
                self.assertNotIn(block, tracker.read_text(encoding="utf-8"))
                reply = (td / "reply.md").read_text(encoding="utf-8")
                # A reply without the block still fails, and the failing run leaves the tracker alone.
                before = tracker.read_text(encoding="utf-8")
                self.assertEqual(self.stage_turn(td, paths, reply.replace(decision["copy_blocks"][kind], "")).returncode, 1)
                self.assertEqual(tracker.read_text(encoding="utf-8"), before)
                run = self.stage_turn(td, paths, reply)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                self.assertIn("1 reply block(s)", run.stdout)
                staged = tracker.read_text(encoding="utf-8")
                self.assertEqual(staged.count(block), 1, kind)
                # Re-staging appends no duplicate.
                self.assertEqual(self.stage_turn(td, paths, reply).returncode, 0)
                self.assertEqual(tracker.read_text(encoding="utf-8"), staged)
                # The reply rule is unchanged: the block in the tracker does not excuse a reply without it.
                (td / "reply.md").write_text(reply.replace(decision["copy_blocks"][kind], ""), encoding="utf-8")
                run = self.validate_cli(td, paths, expect=1)
                self.assertIn(f"{kind} block is not copied unchanged into the user reply", run.stdout)
                # A later turn whose tracker lost the block fails every run, staging too, and says how to repair it
                # (review M3).
                tracker.write_text(staged.replace(block, "") + "\n" + st.TURN_MARK + "\n", encoding="utf-8")
                repair = (f"copy block {kind} is not copied verbatim in tracker or reply; copy it back unchanged into the "
                          "tracker from that decision's markdown")
                self.assertIn(repair, self.validate_cli(td, paths, expect=1).stdout)
                run = self.stage_turn(td, paths, reply.replace(decision["copy_blocks"][kind], ""))
                self.assertEqual(run.returncode, 1)
                self.assertIn(repair, run.stdout)

    def q2_inputs(self):
        """Q2 T2 on the recorded r2v5 null-tier host: claude tight, antigravity and devin loose, cursor and factory
        unstated. A top-tier build includes only opus and objects to every cheaper key (review I1, probe 2)."""
        host = json.loads((self.FIX / "q4s-host.json").read_text(encoding="utf-8"))
        state = json.loads((self.FIX / "q4s-state.json").read_text(encoding="utf-8"))
        state["user_lines"] = []
        state["pools"] = [{"route": r, "maker": None, "model_key": None, "state": v, "source": "user", "session_only": False, "note": None}
                          for r, v in (("claude", "tight"), ("antigravity", "loose"), ("devin", "loose"))]
        keys = {k: f"{maker}-{k}" for maker, ks in (("anthropic", ("haiku-5.5", "sonnet-5.5", "opus-5.5")), ("google", ("gemini-4-flash", "gemini-4-hydrogen")),
                                                     ("openai", ("gpt-6-luna", "gpt-6.2-sol")), ("cognition", ("swe-2.1",))) for k in ks}
        def spec(include, objected, note, **extra):
            out = role_spec(required=True, minimum_tier=None, channels=("delegate", "subagent"),
                            adequacy_overrides={"include_model_keys": [keys[k] for k in include], "exclude_model_keys": []},
                            objections=[{"model_key": keys[k], "channel": None, "basis": "capability", "note": note} for k in objected])
            out.update(extra)
            return out
        executor = spec(["opus-5.5"], ["haiku-5.5", "gemini-4-flash", "gpt-6-luna", "sonnet-5.5", "swe-2.1", "gemini-4-hydrogen", "gpt-6.2-sol"],
                        "not a top-tier model for this large build", channels=["delegate", "subagent", "session"], session_fit=False,
                        work_larger_than_brief=True)
        reviewer = spec(["gpt-6.2-sol", "gemini-4-hydrogen", "opus-5.5"], ["gemini-4-flash", "gpt-6-luna", "swe-2.1"],
                        "judged too weak for this review", executor_context=None)
        return host, state, staff_request(task="T2", executor=executor, reviewer=reviewer, sequence=2)

    def test_112_an_objection_that_also_removes_a_loose_candidate_is_not_pool_aligned(self):
        # Review I1: the sonnet objection also removes the loose antigravity sonnet, the winner's own pool, so pool cannot
        # explain it; every placement it covers is spared (the tight claude ones and the session included).
        host, state, req = self.q2_inputs()
        decision = resolve_staff(host, state, req)
        self.assertEqual(decision["roles"]["executor"]["binding"]["binding"], "antigravity/claude-opus-5.5:high @delegate")
        self.assertIn("removed cheaper session `claude/claude-sonnet-5-5:medium @session`", decision["copy_blocks"]["staffing-disclosure"])
        self.assertEqual(st.validate_decisions(host, [decision]), [])
        # A `channel:session` objection listed first is credited with the session; the spared sonnet objection still
        # spares it, by key, so the order of objections does not matter.
        first = copy.deepcopy(req)
        first["executor"]["objections"].insert(0, {"model_key": None, "channel": "session", "basis": "context",
                                                   "note": "a multi-file build would crowd the coordinating session"})
        self.assertIn("objection channel:session=context", resolve_staff(host, state, first)["copy_blocks"]["staffing-disclosure"])
        # Without that loose placement, sonnet is removed only on pools tighter than the winner's: refused again.
        for r in host["routes"]:
            for t in r["tools"]:
                for m in t["models"]:
                    if r["id"] == "antigravity" and m["model_key"] == "anthropic-sonnet-5.5":
                        m["status"] = "unavailable"
        with self.assertRaises(st.InputError) as cm:
            resolve_staff(host, state, req)
        message = str(cm.exception)
        self.assertIn("executor objection model:anthropic-sonnet-5.5=capability", message)
        self.assertIn("pool preference", message)
        self.assertNotIn("model:openai-gpt-6.2-sol=capability", message)  # still spared by the loose devin placement

    def test_113_unusable_placements_do_not_move_the_lightest_price_class(self):
        # Review M1: a price-0 model on a disabled route, or on an `out` pool, leaves r2v5 Q4-h as it was.
        host = json.loads((self.FIX / "q4h-host.json").read_text(encoding="utf-8"))
        state = json.loads((self.FIX / "q4h-state.json").read_text(encoding="utf-8"))
        req = json.loads((self.FIX / "q4h-request.json").read_text(encoding="utf-8"))
        plain = resolve_staff(host, state, req)
        zero = dict(model("zero-0", "Zero", "zero-0", 0, None), status="available")
        disabled = copy.deepcopy(host)
        codex = next(r for r in disabled["routes"] if r["id"] == "codex")
        self.assertEqual(codex["status"], "disabled")
        codex["tools"] = [tool("delegate", "delegate", "reasoning", [zero])]
        out_host, out_state = copy.deepcopy(host), copy.deepcopy(state)
        next(r for r in out_host["routes"] if r["id"] == "factory")["tools"][0]["models"].append(zero)
        out_state["pools"].append(pool("factory", "out", key="zero-0"))
        for h, s in ((disabled, state), (out_host, out_state)):
            decision = resolve_staff(h, s, req)
            self.assertEqual(decision["roles"], plain["roles"])
            self.assertEqual(decision["disclosures"], plain["disclosures"])
        # A usable session counts: at price 1 it is the lightest class, so its objection is exempt and the price-2 one is not.
        host = {"schema": st.HOST_SCHEMA, "source": "pm-transcribed",
                "session": {"route": "hub", "model": "s-model", "effort": "medium", "model_key": "sk", "maker": "M1",
                            "price": 1, "tier": None, "route_in_binding": True},
                "routes": [route("hub", [tool("delegate_task", "thread", "effort", [model("mid", "M3", "mk", 2, None)])]),
                           route("far", [tool("delegate_task", "thread", "effort", [model("big", "M2", "bk", 3, None)])])]}
        executor = role_spec(required=True, minimum_tier=None, channels=("session", "thread"), session_fit=False, work_larger_than_brief=True,
                             adequacy_overrides={"include_model_keys": ["bk"], "exclude_model_keys": []},
                             objections=[{"model_key": k, "channel": None, "basis": "capability", "note": "judged too weak for this build"}
                                         for k in ("sk", "mk")])
        hub_state = empty_state()
        hub_state["pools"] = [pool("hub", "tight"), pool("far", "loose")]
        with self.assertRaises(st.InputError) as cm:
            resolve_staff(host, hub_state, staff_request(task="T13", executor=executor, reviewer=role_spec(required=False)))
        self.assertIn("removes cheaper `hub/mid:high @thread` (price 2, pool tight, tier null)", str(cm.exception))
        self.assertNotIn("removes cheaper session", str(cm.exception))

    def test_114_a_null_session_model_is_an_invalid_manifest(self):
        # A live session that cannot be represented exactly is invalid for the resolver,
        # so no session binding ever prints `None`.
        host = copy.deepcopy(self.host)
        host["session"].update(model=None, model_key=None, maker=None, price=None, tier=None)
        self.assertTrue([e for e in st.validate_host(host) if e.startswith("host.session.model ")], st.validate_host(host))
        run, report = self.manifest_check_cli(host)
        self.assertNotEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("host.session.model", json.dumps(report))

    def test_115_a_count_zero_redispatch_entry_is_updated_not_duplicated(self):
        # A schema-valid `count: 0` entry for the rerouted identity is updated in place, by resolve
        # and by validate's recomputation alike, instead of appending a duplicate identity.
        _prior, state, _ = self.explicit_gpt_reviewer_decision(task="TZ")
        first = _prior["roles"]["reviewer"]["binding"]
        state["redispatches"] = [{"task": "TZ", "role": "reviewer", "model_key": first["model_key"], "effort": first["effort"],
                                  "count": 0, "session_only": False, "last_sequence": 1}]
        prior = resolve_staff(self.host, state, staff_request(task="TZ", reviewer=role_spec(), sequence=2))
        self.assertEqual(prior["roles"]["reviewer"]["binding"]["binding"], first["binding"])
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "prior.json"
            pp.write_text(json.dumps(prior), encoding="utf-8")
            req = self.rejection_request("TZ", "reviewer", pp, 3, first["route"], ready=True)
            out, (decision, _md) = st.resolve_quota_rejection_decision(self.host, state, req)
        self.assertEqual(decision["roles"]["reviewer"]["status"], "OK")
        self.assertEqual(decision["roles"]["reviewer"]["binding"]["redispatch_count"], 1)
        self.assertEqual(out["redispatches"], [{"task": "TZ", "role": "reviewer", "model_key": first["model_key"],
                                                "effort": first["effort"], "count": 1, "session_only": True, "last_sequence": 3}])
        self.assertEqual(st.validate_decisions(self.host, [prior, decision]), [])

    # R3-4: inside an independence rank, a confirmed different model (both keys non-null and unequal) sorts
    # before the executor's own model or an unconfirmed identity (either key null). Ranks 0/1 before rank 2
    # stay as pinned by test_06, test_11, test_32 and test_50.
    def makerless_host(self, *models):
        return {
            "schema": st.HOST_SCHEMA,
            "source": "pm-transcribed",
            "session": {"route": "hub", "model": "session-model", "effort": "medium", "model_key": "skey", "maker": None,
                        "price": 9, "tier": None, "route_in_binding": True},
            "routes": [route("hub", [tool("delegate_task", "thread", "effort", list(models))])],
        }

    def makerless_reviewer(self, host, executor_key="xkey", **spec_kwargs):
        context = {"model_key": executor_key, "singleton": None if executor_key else {"route": "hub", "tool": "delegate_task", "model": "x-model"},
                   "maker": None, "route": "hub", "channel": "thread"}
        spec_kwargs.setdefault("minimum_tier", None)
        return resolve_staff(host, empty_state(), staff_request(task="R34", reviewer=role_spec(executor_context=context, **spec_kwargs)))

    def test_116_unknown_makers_prefer_a_confirmed_different_reviewer_model_over_price(self):
        host = self.makerless_host(model("x-model", None, "xkey", 1, None), model("y-model", None, "ykey", 3, None))
        both = {"include_model_keys": ["xkey", "ykey"], "exclude_model_keys": []}
        result = self.makerless_reviewer(host, adequacy_overrides=both)["roles"]["reviewer"]
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["binding"]["model_key"], "ykey")
        self.assertEqual([p["model_key"] for p in result["proposals"]], ["xkey"])
        # Staffed together: the cheapest executor X leaves Y as its reviewer, not itself.
        executor = role_spec(required=True, minimum_tier=None, session_fit=False, work_larger_than_brief=True, adequacy_overrides=both)
        reviewer = role_spec(required=True, minimum_tier=None, adequacy_overrides=both)
        decision = resolve_staff(host, empty_state(), staff_request(task="R34", executor=executor, reviewer=reviewer))
        self.assertEqual(decision["roles"]["executor"]["binding"]["model_key"], "xkey")
        self.assertEqual(decision["roles"]["reviewer"]["binding"]["model_key"], "ykey")

    def test_117_an_unconfirmed_reviewer_identity_gets_no_preference(self):
        # Y's key is null, or the executor's is: neither is a confirmed different model, so price decides as before.
        host = self.makerless_host(model("x-model", None, "xkey", 1, 2), model("y-model", None, None, 3, 2), model("w-model", None, "wkey", 4, 2))
        result = self.makerless_reviewer(host, minimum_tier=2, adequacy_overrides={"include_model_keys": [], "exclude_model_keys": ["wkey"]})
        self.assertEqual(result["roles"]["reviewer"]["binding"]["model_key"], "xkey")
        self.assertEqual([p["model"] for p in result["roles"]["reviewer"]["proposals"]], ["y-model"])
        host = self.makerless_host(model("x-model", None, None, 1, 2), model("y-model", None, "ykey", 3, 2))
        result = self.makerless_reviewer(host, executor_key=None, minimum_tier=2)
        self.assertEqual(result["roles"]["reviewer"]["binding"]["model"], "x-model")

    def test_118_objection_scan_compares_the_full_independence_key(self):
        host = self.makerless_host(model("x-model", None, "xkey", 1, None), model("w-model", None, "wkey", 2, None),
                                   model("y-model", None, "ykey", 3, None))
        x_text, w_text = "hub/x-model:high @thread", "hub/w-model:high @thread"
        for x_out in ({"exclude_model_keys": ["xkey"]}, {"exclude_model_keys": []}):  # X excluded, then omitted
            overrides = dict({"include_model_keys": ["ykey"]}, exclude_model_keys=x_out["exclude_model_keys"] + ["wkey"])
            # The cheaper executor model X ranks worse than Y on the full key: it needs no objection. The cheaper
            # different model W ranks equal to Y: it still does.
            with self.assertRaises(st.InputError) as cm:
                self.makerless_reviewer(host, adequacy_overrides=overrides)
            self.assertIn(w_text, str(cm.exception))
            self.assertNotIn(x_text, str(cm.exception))
            objection = [{"model_key": "wkey", "channel": None, "basis": "capability", "note": "not adequate for this review"}]
            result = self.makerless_reviewer(host, adequacy_overrides=overrides, objections=objection)["roles"]["reviewer"]
            self.assertEqual(result["binding"]["model_key"], "ykey", x_out)

    def test_119_executor_tie_break_prefers_leaving_a_confirmed_different_reviewer_model(self):
        # A and B tie on price/tier/pool and A wins the stable id tie; only A is an adequate reviewer, so B, which
        # leaves A as a confirmed different reviewer model, must win (A could only be reviewed by itself).
        host = self.makerless_host(model("a-model", None, "akey", 2, None), model("b-model", None, "bkey", 2, None))
        executor = role_spec(required=True, minimum_tier=None, session_fit=False, work_larger_than_brief=True,
                             adequacy_overrides={"include_model_keys": ["akey", "bkey"], "exclude_model_keys": []})
        reviewer = role_spec(required=True, minimum_tier=None, adequacy_overrides={"include_model_keys": ["akey"], "exclude_model_keys": []})
        decision = resolve_staff(host, empty_state(), staff_request(task="R34", executor=executor, reviewer=reviewer))
        self.assertEqual(decision["roles"]["executor"]["binding"]["model_key"], "bkey")
        self.assertEqual(decision["roles"]["reviewer"]["binding"]["model_key"], "akey")

    def test_120_the_model_sub_key_applies_only_inside_rank_2(self):
        # R3-4 fix 1: another known maker's model is a different model even when its key is null, so inside rank 0
        # price decides as before: the cheaper null-key model wins over the pricier keyed one, and needs no objection.
        host = self.makerless_host(model("p-model", "other-co", None, 1, 2), model("q-model", "other-co", "qkey", 3, 2))
        context = {"model_key": "xkey", "singleton": None, "maker": "exec-co", "route": "hub", "channel": "thread"}
        spec = role_spec(executor_context=context, minimum_tier=2)
        result = resolve_staff(host, empty_state(), staff_request(task="R34", reviewer=spec))["roles"]["reviewer"]
        self.assertEqual(result["binding"]["model"], "p-model")
        self.assertEqual([p["model_key"] for p in result["proposals"]], ["qkey"])
        self.assertEqual(st.reviewer_independence_key({"maker": "other-co", "model_key": None}, context), (0, 0))
        self.assertEqual(st.reviewer_independence_key({"maker": None, "model_key": None}, context), (2, 1))
        self.assertEqual(st.reviewer_independence_key({"maker": None, "model_key": "ykey"}, context), (2, 0))

    # R4-1: a staffed rank-2 reviewer is recorded in `independence_disclosure` and disclosed as one line of
    # the staffing-disclosure block, which the reply rule already requires. Ranks 0 and 1 change nothing.
    def context_reviewer(self, host, executor_key, maker, **spec_kwargs):
        context = {"model_key": executor_key, "singleton": None if executor_key else {"route": "hub", "tool": "delegate_task", "model": "x-model"},
                   "maker": maker, "route": "hub", "channel": "thread"}
        spec_kwargs.setdefault("minimum_tier", None)
        req = staff_request(task="R41", reviewer=role_spec(executor_context=context, **spec_kwargs))
        return resolve_staff(host, empty_state(), req), req

    def independence_lines(self, decision):
        return [l for l in decision["copy_blocks"].get("staffing-disclosure", "").splitlines() if l.startswith("reviewer: independence rank 2")]

    def assert_disclosed(self, host, decision, reviewer, executor, case, models, text):
        self.assertEqual(decision.get("independence_disclosure"), {"reviewer": reviewer, "executor": executor, "case": case, "models": models})
        self.assertEqual(self.independence_lines(decision), [f"reviewer: independence rank 2, `{reviewer}` reviews executor `{executor}`: {text}"])
        self.assertIn(f"reviewer_independence: rank 2 ({case}, models {models}); copy the staffing-disclosure block into the user reply unchanged",
                      decision["copy_blocks"]["decision-summary"])
        self.assertEqual(st.validate_decisions(host, [decision]), [])

    def two_model_host(self):
        return self.makerless_host(model("x-model", None, "xkey", 1, None), model("y-model", None, "ykey", 3, None))

    def test_121_unknown_makers_with_a_different_model_are_disclosed(self):
        host = self.two_model_host()
        both = {"include_model_keys": ["xkey", "ykey"], "exclude_model_keys": []}
        reviewer_only, _req = self.context_reviewer(host, "xkey", None, adequacy_overrides=both)
        executor = role_spec(required=True, minimum_tier=None, session_fit=False, work_larger_than_brief=True, adequacy_overrides=both)
        together = resolve_staff(host, empty_state(), staff_request(task="R41", executor=executor,
                                                                   reviewer=role_spec(required=True, minimum_tier=None, adequacy_overrides=both)))
        self.assertEqual(together["roles"]["executor"]["binding"]["model_key"], "xkey")
        for decision in (reviewer_only, together):
            self.assert_disclosed(host, decision, "hub/y-model:high @thread", "xkey", "maker-unknown", "differ",
                                  "maker independence unknown (no maker stated on at least one side); models differ")

    def test_122_unknown_makers_with_the_same_or_an_unconfirmed_model_are_disclosed(self):
        # Forced onto the executor's own model by an include list with only that key.
        same, _req = self.context_reviewer(self.two_model_host(), "xkey", None, adequacy_overrides={"include_model_keys": ["xkey"], "exclude_model_keys": []})
        self.assert_disclosed(self.two_model_host(), same, "hub/x-model:high @thread", "xkey", "maker-unknown", "same",
                              "maker independence unknown (no maker stated on at least one side); same model, so blind spots are shared")
        host = self.makerless_host(model("x-model", None, None, 1, None), model("y-model", None, "ykey", 3, None))
        unconfirmed, _req = self.context_reviewer(host, None, None, adequacy_overrides={"include_model_keys": ["ykey"], "exclude_model_keys": []})
        self.assert_disclosed(host, unconfirmed, "hub/y-model:high @thread", "hub/delegate_task/x-model", "maker-unknown", "unconfirmed",
                              "maker independence unknown (no maker stated on at least one side); model identity unconfirmed (no model key on at least one side)")

    def test_123_stated_equal_makers_and_the_same_model_key_are_disclosed(self):
        host = self.makerless_host(model("x-model", "co", "xkey", 1, None), model("y-model", "co", "ykey", 3, None))
        decision, _req = self.context_reviewer(host, "xkey", "co", adequacy_overrides={"include_model_keys": ["xkey"], "exclude_model_keys": []})
        self.assert_disclosed(host, decision, "hub/x-model:high @thread", "xkey", "same-maker-same-model", "same",
                              "same maker and same model: fresh context only, so blind spots are shared")

    def test_124_stated_equal_makers_with_a_null_key_on_either_side_are_disclosed(self):
        text = "same maker; model identity unconfirmed (no model key on at least one side), so no model independence is shown"
        host = self.makerless_host(model("x-model", "co", None, 1, None), model("y-model", "co", "ykey", 3, None))
        executor_null, _req = self.context_reviewer(host, None, "co", adequacy_overrides={"include_model_keys": ["ykey"], "exclude_model_keys": []})
        self.assert_disclosed(host, executor_null, "hub/y-model:high @thread", "hub/delegate_task/x-model", "same-maker-model-unconfirmed",
                              "unconfirmed", text)
        host = self.makerless_host(model("x-model", "co", "xkey", 3, None), model("z-model", "co", None, 1, 2))
        reviewer_null, _req = self.context_reviewer(host, "xkey", "co", minimum_tier=2)
        self.assert_disclosed(host, reviewer_null, "hub/z-model:high @thread", "xkey", "same-maker-model-unconfirmed", "unconfirmed", text)

    def test_128_a_singleton_executor_identity_keeps_every_position(self):
        # R4-1 review minor 1: a null route or tool stays visible as `null`, so two different singletons never render alike.
        host = self.two_model_host()
        seen = []
        for singleton in ({"route": "hub", "tool": None, "model": "x-model"}, {"route": None, "tool": "hub", "model": "x-model"}):
            context = {"model_key": None, "singleton": singleton, "maker": None, "route": "hub", "channel": "thread"}
            req = staff_request(task="R41", reviewer=role_spec(executor_context=context, minimum_tier=None, adequacy_overrides={
                "include_model_keys": ["xkey", "ykey"], "exclude_model_keys": []}))
            decision = resolve_staff(host, empty_state(), req)
            seen.append(decision["independence_disclosure"]["executor"])
            self.assertEqual(st.validate_decisions(host, [decision]), [])
        self.assertEqual(seen, ["hub/null/x-model", "null/hub/x-model"])

    def test_125_ranks_0_and_1_are_not_disclosed(self):
        rank0 = self.makerless_host(model("p-model", "other-co", None, 1, 2), model("q-model", "other-co", "qkey", 3, 2))
        context0 = {"model_key": "xkey", "singleton": None, "maker": "exec-co", "route": "hub", "channel": "thread"}
        rank1 = self.makerless_host(model("x-model", "co", "xkey", 1, None), model("y-model", "co", "ykey", 3, None))
        context1 = dict(context0, maker="co")
        q4 = self.q4_inputs()
        cases = [
            (rank0, empty_state(), staff_request(task="R41", reviewer=role_spec(executor_context=context0, minimum_tier=2))),
            (rank1, empty_state(), staff_request(task="R41", reviewer=role_spec(
                executor_context=context1, minimum_tier=None, adequacy_overrides={"include_model_keys": ["ykey"], "exclude_model_keys": []}))),
            (self.host, empty_state(), staff_request(task="R41", reviewer=role_spec())),
            q4,  # rank 0 with objection disclosures in the block
        ]
        for host, state, req in cases:
            decision, markdown = st.resolve_staff_decision(copy.deepcopy(host), copy.deepcopy(state), copy.deepcopy(req))
            self.assertLess(st.reviewer_rank(decision["roles"]["reviewer"]["binding"], decision["role_context"]["reviewer"]["executor_context"]), 2)
            self.assertNotIn("independence_disclosure", decision)
            self.assertNotIn("reviewer_independence", decision["copy_blocks"]["decision-summary"])
            self.assertFalse(self.independence_lines(decision))

    def test_126_validate_recomputes_the_independence_disclosure(self):
        host = self.two_model_host()
        decision, _req = self.context_reviewer(host, "xkey", None, adequacy_overrides={"include_model_keys": ["xkey", "ykey"], "exclude_model_keys": []})

        def resealed(base, change):
            d = copy.deepcopy(base)
            change(d)
            return st.finalize_decision(d)[0]

        def independence_errors(d):
            return [e for e in st.validate_decisions(host, [d]) if "independence disclosure" in e]

        tampered = [
            lambda d: d.pop("independence_disclosure"),
            lambda d: d["independence_disclosure"].update(case="same-maker-same-model"),
            lambda d: d["independence_disclosure"].update(models="same"),
            lambda d: d["independence_disclosure"].update(executor="ykey"),
            lambda d: d["independence_disclosure"].update(extra=None),
            lambda d: d.update(independence_disclosure="maker-unknown"),
            lambda d: d.update(independence_disclosure=None),
        ]
        for change in tampered:
            self.assertTrue(independence_errors(resealed(decision, change)), change)
        rank0 = self.makerless_host(model("p-model", "other-co", None, 1, 2))
        context0 = {"model_key": "xkey", "singleton": None, "maker": "exec-co", "route": "hub", "channel": "thread"}
        plain = resolve_staff(rank0, empty_state(), staff_request(task="R41", reviewer=role_spec(executor_context=context0, minimum_tier=2)))
        extra = resealed(plain, lambda d: d.update(independence_disclosure=copy.deepcopy(decision["independence_disclosure"])))
        self.assertTrue([e for e in st.validate_decisions(rank0, [extra]) if "independence disclosure" in e])
        resume = st.resolve_resume_decision(host, empty_state(), mutation_request("resume", sequence=1))[1][0]
        carried = resealed(resume, lambda d: d.update(independence_disclosure=copy.deepcopy(decision["independence_disclosure"])))
        self.assertTrue([e for e in st.validate_decisions(host, [carried]) if "valid only for a staff decision" in e])

    def test_127_the_reply_must_carry_the_independence_line(self):
        # The generic reply rule (test_92, test_99) applies: the line rides in the staffing-disclosure block.
        host = self.two_model_host()
        decision, _req = self.context_reviewer(host, "xkey", None, adequacy_overrides={"include_model_keys": ["xkey", "ykey"], "exclude_model_keys": []})
        block = decision["copy_blocks"]["staffing-disclosure"]
        with tempfile.TemporaryDirectory() as td:
            paths = self.write_artifacts(td, host=host, state=empty_state(), decisions=(decision,))
            (Path(td) / "reply.md").write_text("R41 review is staffed.\n", encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertIn("staffing-disclosure block is not copied unchanged", run.stdout)
            (Path(td) / "reply.md").write_text("R41 review is staffed.\n\n" + block, encoding="utf-8")
            run = self.run_validate_cli(td, paths)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    # host_id: exact host spellings outside the binding-safe charset ----------------------

    def devin_host_id_host(self, host_id="cognition/swe:2.1"):
        """host_e with an exact host spelling on the devin route's first model."""
        host = copy.deepcopy(self.host)
        host["routes"][2]["tools"][0]["models"][0]["host_id"] = host_id
        return host

    def test_128_host_id_validation_rules(self):
        host = self.devin_host_id_host()
        self.assertEqual(st.validate_host(host), [])
        for bad_value in ("has space", "line\nbreak", ""):
            bad = self.devin_host_id_host(bad_value)
            self.assertTrue([e for e in st.validate_host(bad) if "host_id" in e], bad_value)
        collides_id = self.devin_host_id_host(host["routes"][2]["tools"][0]["models"][1]["id"])
        self.assertTrue([e for e in st.validate_host(collides_id) if "collides" in e])
        collides_alias = self.devin_host_id_host()
        collides_alias["routes"][2]["tools"][0]["models"][1]["host_id"] = "cognition/swe:2.1"
        self.assertTrue([e for e in st.validate_host(collides_alias) if "collides" in e])
        own_id = self.devin_host_id_host("swe-2-1")
        self.assertEqual(st.validate_host(own_id), [])
        implicit = self.devin_host_id_host()
        tool0 = implicit["routes"][2]["tools"][0]
        tool0["takes_model"] = False
        tool0["models"] = tool0["models"][:1]
        self.assertTrue([e for e in st.validate_host(implicit) if "takes_model" in e])
        session_hid = self.devin_host_id_host()
        session_hid["session"]["host_id"] = "anthropic/claude-sonnet:5-5"
        self.assertEqual(st.validate_host(session_hid), [])

    def test_129_host_id_payload_and_capability(self):
        host = self.devin_host_id_host()
        placement = next(p for p in st.iter_placements(host) if p["model"] == "swe-2-1")
        placement["effort"] = "high"
        binding = st.binding_from_placement(placement, empty_state(), "T50", "executor", "pm", "pm")
        payload = st.payload_for_binding(placement, binding)
        self.assertEqual(payload["logical"]["model"], "cognition/swe:2.1")
        self.assertEqual(payload["host"]["model"], "cognition/swe:2.1")
        self.assertEqual(binding["model"], "swe-2-1")  # bindings keep the canonical id
        plain = next(p for p in st.iter_placements(self.host) if p["model"] == "swe-2-1")
        plain["effort"] = "high"
        plain_binding = st.binding_from_placement(plain, empty_state(), "T50", "executor", "pm", "pm")
        self.assertEqual(st.payload_for_binding(plain, plain_binding)["logical"]["model"], "swe-2-1")
        self.assertIn("host_id=cognition/swe:2.1", st.generate_capability(host))
        self.assertNotIn("host_id", st.generate_capability(self.host))
        self.assertNotIn("host_id", json.dumps(st.payload_for_binding(plain, plain_binding)))

    def test_130_host_id_resolves_user_spellings(self):
        host = self.devin_host_id_host()
        resolution = st.resolve_explicit_model(host, {"raw_model": "cognition/swe:2.1"})
        self.assertEqual(resolution["status"], "resolved")
        self.assertEqual(resolution["origin"], "host_id")
        self.assertTrue(all(p["model"] == "swe-2-1" for p in resolution["matches"]))
        by_id = st.resolve_explicit_model(host, {"raw_model": "swe-2-1"})
        self.assertEqual(by_id["origin"], "id")

    def test_131_host_id_scanner_exactness(self):
        host = copy.deepcopy(self.host)
        host["routes"][2]["tools"][0]["models"][0]["host_id"] = "swe-2-1:fast"
        # the exact spelling is prose, not an embedded effort, even though fast is no declared effort
        self.assertEqual(st.scan_embedded_options(host, "use swe-2-1:fast here\n"), [])
        without = copy.deepcopy(self.host)
        self.assertTrue(st.scan_embedded_options(without, "use swe-2-1:fast here\n"))
        # route-qualified exact spelling passes too
        self.assertEqual(st.scan_embedded_options(host, "use devin/swe-2-1:fast here\n"), [])
        slash_host = copy.deepcopy(self.host)
        slash_host["routes"][2]["tools"][0]["models"][1]["host_id"] = "openai/gpt-6.2-sol"
        self.assertEqual(st.scan_drift(slash_host, "openai/gpt-6.2-sol\n"), [])
        self.assertEqual(st.scan_drift(slash_host, "devin/openai/gpt-6.2-sol\n"), [])
        self.assertTrue(st.scan_drift(slash_host, "openai.gpt-6.2-sol\n"))

    def test_132_session_effort_ranks_compare_requested_effort(self):
        # Large work kept in a tight session pool discloses when the requested effort ranks above the session's.
        host = self.null_tier_host()
        host["session"]["effort"] = "minimal"
        q3 = self.q3_state()
        reason = {"basis": "context", "note": "the schema notes this needs are loaded in this session"}
        req = self.small_work_request("T4", reason=reason)
        req["executor"]["work_larger_than_brief"] = True
        req["executor"]["channels"] = ["session"]
        line_of = lambda h: next((l for l in resolve_staff(h, q3, req)["copy_blocks"].get("staffing-session", "").splitlines()
                                  if l.startswith("executor:")), "")
        self.assertNotIn("above the session effort", line_of(host))  # minimal is no compatibility-default effort
        ranked = copy.deepcopy(host)
        ranked["session"]["effort_ranks"] = {"minimal": 0}
        self.assertIn("requested effort high is above the session effort minimal", line_of(ranked))
        self.assertEqual(st.validate_host(ranked), [])
        sealed = resolve_staff(ranked, q3, req)
        self.assertEqual(st.validate_decisions(ranked, [sealed]), [])

    def test_133_crlf_tracker_bytes_survive_validate_append(self):
        with tempfile.TemporaryDirectory() as td:
            self.write_artifacts(td, host=self.host, state=empty_state())
            tracker = Path(td) / "tracker.md"
            text = tracker.read_text(encoding="utf-8")
            tracker.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
            before = tracker.read_bytes()
            run = self.run_validate_cli(td, (), extra=("--turn-start", "--out-tracker", str(Path(td) / "tracker.md")))
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            after = tracker.read_bytes()
            self.assertTrue(after.startswith(before), "existing CRLF bytes must survive exactly")
            self.assertIn(b"\r\n", after)
            self.assertTrue(after.rstrip().endswith(st.TURN_MARK.encode()))

    def test_134_session_host_id_scanner_exactness(self):
        host = copy.deepcopy(self.host)
        host["session"]["host_id"] = "claude-sonnet-5-5:thinking"
        # the exact session spelling is prose, not an embedded option/invalid effort
        self.assertEqual(st.scan_embedded_options(host, "claude-sonnet-5-5:thinking\n"), [])
        self.assertTrue(st.scan_embedded_options(self.host, "claude-sonnet-5-5:thinking\n"))
        # a user staffing entry naming the exact session spelling is a session choice, not an unmatched model
        state = empty_state()
        state["staffing"] = [staffing("T1", "executor", raw_model="claude-sonnet-5-5:thinking", channel="session", effort="medium")]
        req = staff_request(executor=role_spec(required=True, channels=("session",), minimum_tier=99, effort="high"),
                            reviewer=role_spec(required=False))
        decision = resolve_staff(host, state, req)
        self.assertEqual(decision["roles"]["executor"]["status"], "OK")
        self.assertTrue(decision["roles"]["executor"]["binding"]["session"])
        wrong = copy.deepcopy(self.host)  # no host_id: the same spelling is not the session
        wrong_decision = resolve_staff(wrong, state, req)
        self.assertNotEqual(wrong_decision["roles"]["executor"]["status"], "OK")

    def test_135_summary_path_spelling_does_not_change_bytes(self):
        # the same files named with redundant separators or dot segments are the same files:
        # embedded path lines must not make byte-identity depend on the spelling (Windows
        # agents mix forward- and backslashes when they combine documented commands with pathlib)
        state = empty_state()
        canonical = st.generate_summary(self.host, state, "/tmp/e/state.json", "/tmp/e/host.json",
                                        "/tmp/e/capability.md", "/tmp/e/capability-summary.md", "0" * 64)
        variant = st.generate_summary(self.host, state, "/tmp/e/./state.json", "/tmp//e/host.json",
                                      "/tmp/e/../e/capability.md", "/tmp/e/./capability-summary.md", "0" * 64)
        self.assertEqual(canonical, variant)


if __name__ == "__main__":
    unittest.main()
