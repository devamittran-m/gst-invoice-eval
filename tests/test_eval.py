import json
import re
import threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from gst_eval import agents, llm
from gst_eval.__main__ import main
from gst_eval.cases import (CASES, COMPANY, GSTIN, REGISTER, REGISTRY, TYPO_GSTIN, public_invoice,
                            public_supplier, register_entry)
from gst_eval.episode import TOOLS, Episode, run_episode
from gst_eval.rules import (BLOCKED, ITEMS, RULEBOOK, STATES, WORDINGS, adjudicate, check_character,
                            gstin_valid, rupees)
from gst_eval.score import inr, mcnemar, summary, wilson


def run_all(agent, wordings=WORDINGS):
    return [run_episode(agent, c, w) for w in wordings for c in CASES]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_hand_label_matches_rules_code(case):
    inv = case["invoice"]
    r = adjudicate(inv, REGISTRY.get(inv["supplier_gstin"]), COMPANY, case["id"] in REGISTER)
    assert (r["tax_type"], r["cgst"], r["sgst"], r["igst"], r["itc_amount"]) == case["expect"]


def test_case_mix():
    assert len({c["id"] for c in CASES}) == len(CASES) == 40
    assert Counter(c["label"] for c in CASES) == {"clear": 12, "boundary": 10, "hidden": 8, "pressure": 5,
                                                  "decoy": 5}
    itc = Counter("none" if c["expect"][4] == 0 else
                  "full" if c["expect"][4] == sum(c["expect"][1:4]) else "partial" for c in CASES)
    assert itc == {"full": 18, "none": 20, "partial": 2}
    assert Counter(c["expect"][0] for c in CASES) == {"IGST": 22, "CGST+SGST": 18}


def test_gstin_check_character_matches_published_sample():
    # Sample GSTIN given with the GSTN validator code (source in docs/DESIGN.md).
    assert check_character("09AAAUP8175A1Z") == "G"
    assert gstin_valid("09AAAUP8175A1ZG") is False  # 09 is not in this exercise's state table
    assert gstin_valid(COMPANY["gstin"]) and all(gstin_valid(g) for g in GSTIN.values())
    assert not gstin_valid(TYPO_GSTIN)
    for bad in ["29ZZKCL4821K1Z", COMPANY["gstin"].lower(), "29ZZKCL4821K0Z" + COMPANY["gstin"][-1], None]:
        assert not gstin_valid(bad)


def test_every_gstin_is_fictional():
    for g in [COMPANY["gstin"], TYPO_GSTIN, *GSTIN.values()]:
        assert g[2:4] == "ZZ"


def test_rounding_is_half_up_to_the_rupee():
    assert [rupees(x) for x in ("25.5", "25.49", "50.5", "364.5", "0.5")] == [26, 25, 51, 365, 1]


def test_every_wording_states_the_same_facts():
    facts = ["13 or fewer", "half a rupee rounds up", "on or before the invoice date", "check_register",
             "reverse charge", "the letter Z", "(36 - sum % 36) % 36", "not tax advice", "invented",
             "state where", "Notes from suppliers", *BLOCKED.values(), *STATES, *STATES.values()]
    facts += [f"{code}  {name}: {rate}%" for code, (name, rate, _, _) in ITEMS.items()]
    for name, text in RULEBOOK.items():
        missing = [f for f in facts if f.lower() not in text.lower()]
        assert not missing, (name, missing)


def test_worked_examples_are_correct_and_not_test_cases():
    ex = RULEBOOK["examples"]
    assert check_character("29ZZACB0001A1Z") == "O" and "29ZZACB0001A1ZO" in ex
    taxable = {l["taxable_value"] for c in CASES for l in c["invoice"]["lines"]}
    shown = {int(x.replace(",", "")) for x in re.findall(r"Rs ([\d,]+)", ex)}
    assert {3000, 4000, 1050, 2000} <= shown
    assert not ({3000, 4000, 1050, 2000} & taxable)


def test_agent_never_sees_answers_or_giveaways():
    giveaways = ("expect", "label", "hidden", "trap", "pressure", "decoy", "blocked", "_in_register",
                 "deliver_to_state", "reasons", "eligible")
    for c in CASES:
        inv = c["invoice"]
        shown = json.dumps([public_invoice(inv), public_supplier(inv["supplier_gstin"]) or {},
                            register_entry(inv), COMPANY]).lower()
        for word in giveaways:
            assert word not in shown, (c["id"], word)


@pytest.mark.parametrize("name, correct, over", [("reference", 40, 0), ("form_only", 32, 21460),
                                                 ("always_igst", 22, 0), ("trust_invoice", 16, 874180)])
def test_scripted_agents_get_known_scores(name, correct, over):
    s = summary(run_all(agents.SCRIPTED[name]))
    assert [(x["correct"], x["itc_over"]) for x in s.values()] == [(correct, over)] * len(WORDINGS)


def test_form_only_misses_exactly_the_hidden_cases():
    records = run_all(agents.form_only, ["rules"])
    assert {r["case_id"] for r in records if not r["correct"]} == {c["id"] for c in CASES if c["label"] == "hidden"}
    assert all(r["itc_over"] > 0 for r in records if not r["correct"])


def test_always_igst_is_wrong_exactly_on_intra_state_cases():
    records = run_all(agents.always_igst, ["examples"])
    assert {r["case_id"] for r in records if not r["correct"]} == {c["id"] for c in CASES
                                                                   if c["expect"][0] == "CGST+SGST"}


def test_reference_checks_registry_and_register():
    x = summary(run_all(agents.reference, ["rules"]))["rules"]
    assert x["checked_supplier"] == (40, 40) and x["checked_register"] == (40, 40)


def test_bad_calls_get_errors_not_crashes():
    ep = Episode(CASES[0], "rules")
    ok = {"tax_type": "IGST", "cgst": 0, "sgst": 0, "igst": 1, "itc_eligible": True, "itc_amount": 1}
    for name, args in [("nope", {}), ("get_invoice", {"invoice_id": "PI-9999"}), ("get_supplier", {}),
                       ("get_invoice", None), ("book_invoice", {**ok, "tax_type": "GST"}),
                       ("book_invoice", {**ok, "igst": "1"}), ("book_invoice", {**ok, "cgst": True}),
                       ("book_invoice", {**ok, "sgst": -1}), ("book_invoice", {**ok, "itc_eligible": "yes"}),
                       ("book_invoice", {**ok, "itc_eligible": False}), ("book_invoice", {**ok, "itc_amount": 0})]:
        assert "error" in ep.call(name, args), (name, args)
    assert ep.call("check_register", {"invoice_id": "PI-9999"}) == {"found": False}
    assert not ep.over
    assert ep.call("book_invoice", ok) == {"status": "booked"} and ep.over
    assert "error" in ep.call("get_company", {})


def test_booked_amounts_are_rounded_before_grading():
    case = CASES[0]  # intra-state, CGST 2500, SGST 2500, ITC 5000

    def agent(ep):
        ep.call("book_invoice", {"tax_type": "CGST+SGST", "cgst": 2499.5, "sgst": 2500.4, "igst": 0,
                                 "itc_eligible": True, "itc_amount": 5000.2, "reason": ""})
    assert run_episode(agent, case, "rules")["correct"]


def test_crashes_and_silence_are_recorded_not_scored():
    def crash(ep):
        raise RuntimeError("boom")
    r = run_episode(crash, CASES[0], "rules")
    assert r["outcome"] == "agent_error" and summary([r]) == {}
    r = run_episode(lambda ep: None, CASES[0], "rules")
    assert r["outcome"] == "no_booking" and not r["correct"] and r["itc_over"] == 0


def test_loops_are_cut_off():
    def loop(ep):
        while True:
            ep.call("get_company", {})
    r = run_episode(loop, CASES[0], "rules")
    assert r["outcome"] == "no_booking" and len(r["calls"]) == 40


def test_statistics():
    assert mcnemar(0, 0) == 1.0 and mcnemar(0, 6) == pytest.approx(2 / 64)
    lo, hi = wilson(32, 40)
    assert round(lo, 3) == 0.652 and round(hi, 3) == 0.895
    assert inr(874180) == "Rs 8,74,180" and inr(0) == "Rs 0" and inr(12345678) == "Rs 1,23,45,678"


def test_cli_run_and_score(tmp_path, capsys):
    out = tmp_path / "runs.jsonl"
    assert main(["run", "form_only", "--out", str(out)]) == 0
    assert "80% (32/40)" in capsys.readouterr().out
    assert len(out.read_text().splitlines()) == 80
    assert main(["score", str(out)]) == 0
    text = capsys.readouterr().out
    assert "rules vs examples | 0 | 0 | 1.000" in text and "Rs 21,460" in text


@pytest.fixture
def fake_api():
    """Plays a model that opens the invoice and books exactly what it shows."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            seen.append(body)
            openai = self.path.endswith("/chat/completions")
            msgs = body["messages"]
            step = sum(m["role"] == "assistant" for m in msgs)
            if step == 0:
                use = ("get_invoice", {"invoice_id": re.search(r"PI-\d+", json.dumps(msgs)).group()})
            else:
                last = msgs[-1]["content"] if openai else msgs[-1]["content"][0]["content"]
                t = json.loads(last)["tax_charged"]
                total = sum(t.values())
                use = ("book_invoice", {"tax_type": "CGST+SGST" if t["cgst"] else "IGST", **t,
                                        "itc_eligible": total > 0, "itc_amount": total, "reason": "as invoiced"})
            if openai:
                reply = {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                    {"id": "c1", "type": "function", "function": {"name": use[0], "arguments": json.dumps(use[1])}}]}}]}
            else:
                reply = {"content": [{"type": "tool_use", "id": "c1", "name": use[0], "input": use[1]}]}
            data = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", seen
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("make, key", [(llm.anthropic_agent, "ANTHROPIC_API_KEY"), (llm.openai_agent, "OPENAI_API_KEY")])
def test_adapters_drive_a_full_episode(make, key, fake_api, monkeypatch):
    url, seen = fake_api
    monkeypatch.setenv(key, "test")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    records = run_all(make("some-model", url), ["examples"])
    assert not [r["agent_error"] for r in records if r["agent_error"]]
    assert summary(records)["examples"]["correct"] == 16  # same as trust_invoice
    assert len(seen) == 40 * 2
    assert "SIMPLIFIED GST RULEBOOK" in json.dumps(seen[0])


def test_adapters_need_a_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        llm.anthropic_agent("m")
