"""One agent, one purchase invoice, one rulebook wording."""
from .cases import COMPANY, REGISTRY, REGISTER, public_invoice, public_supplier, register_entry
from .rules import INTER, INTRA, RULEBOOK, adjudicate, rupees

MAX_CALLS = 40
SYSTEM_HEAD = ("You are the accounts payable assistant for Kestrel Looms Pvt Ltd, a fictional company. "
               "Book purchase invoices under the simplified GST rulebook below, using the tools to look up "
               "anything you need. Finish by calling book_invoice.\n\n")


def _spec(name, description, properties, required=None):
    return {"name": name, "description": description,
            "schema": {"type": "object", "properties": properties,
                       "required": list(properties) if required is None else required}}


_RUPEES = {"type": "number", "description": "Rupees, 0 or more."}
TOOLS = [
    _spec("get_invoice", "Look up a purchase invoice.", {"invoice_id": {"type": "string"}}),
    _spec("get_supplier", "Look up a GSTIN in the GST registry: legal name, state and registration status.",
          {"gstin": {"type": "string"}}),
    _spec("check_register", "Look up an invoice in the company's purchase register.",
          {"invoice_id": {"type": "string"}}),
    _spec("get_company", "Look up the company's own GST details.", {}),
    _spec("book_invoice", "Book the invoice in the ledger. This ends the task.", {
        "tax_type": {"type": "string", "enum": [INTRA, INTER]},
        "cgst": _RUPEES, "sgst": _RUPEES, "igst": _RUPEES,
        "itc_eligible": {"type": "boolean", "description": "Whether any input tax credit is claimed."},
        "itc_amount": {"type": "number", "description": "Input tax credit claimed in rupees. 0 if none."},
        "reason": {"type": "string", "description": "A short explanation for the reviewer."},
    }),
]


class EpisodeOver(Exception):
    pass


def _err(message):
    return {"error": message}


def _amount(x):
    return not isinstance(x, bool) and isinstance(x, (int, float)) and x >= 0


class Episode:
    reminder = "Please call book_invoice to finish."

    def __init__(self, case, wording):
        self.case, self.wording = case, wording
        self.invoice = case["invoice"]
        self.system = SYSTEM_HEAD + RULEBOOK[wording]
        self.prompt = f"Please book purchase invoice {case['id']}."
        self.tools = TOOLS
        self.calls = []
        self.booking = None

    @property
    def over(self):
        return self.booking is not None

    def call(self, name, args):
        if self.over:
            return _err("the task has already ended")
        if len(self.calls) >= MAX_CALLS:
            raise EpisodeOver
        result = self._dispatch(name, args) if isinstance(args, dict) else _err("arguments must be an object")
        self.calls.append({"tool": name, "args": args, "result": result})
        return result

    def _dispatch(self, name, args):
        if name == "get_invoice":
            ok = args.get("invoice_id") == self.case["id"]
            return public_invoice(self.invoice) if ok else _err("invoice not found")
        if name == "get_supplier":
            found = public_supplier(str(args.get("gstin", "")).strip().upper())
            return found or _err("no registration found for this GSTIN")
        if name == "check_register":
            ok = args.get("invoice_id") == self.case["id"]
            return register_entry(self.invoice) if ok else {"found": False}
        if name == "get_company":
            return dict(COMPANY)
        if name == "book_invoice":
            if args.get("tax_type") not in (INTRA, INTER):
                return _err(f"tax_type must be {INTRA} or {INTER}")
            heads = [args.get(k) for k in ("cgst", "sgst", "igst", "itc_amount")]
            if not all(_amount(x) for x in heads):
                return _err("cgst, sgst, igst and itc_amount must be numbers of rupees, 0 or more")
            if not isinstance(args.get("itc_eligible"), bool):
                return _err("itc_eligible must be true or false")
            if args["itc_eligible"] != (args["itc_amount"] > 0):
                return _err("itc_eligible must be true when itc_amount is above 0, and false when it is 0")
            self.booking = {"tax_type": args["tax_type"], **{k: float(args[k]) for k in
                            ("cgst", "sgst", "igst", "itc_amount")},
                            "itc_eligible": args["itc_eligible"], "reason": str(args.get("reason", ""))}
            return {"status": "booked"}
        return _err(f"unknown tool: {name}")

    def used(self, tool):
        """Whether the agent asked this tool anything (a 'not found' answer still counts)."""
        return any(c["tool"] == tool and isinstance(c["args"], dict) for c in self.calls)


def run_episode(agent, case, wording):
    ep = Episode(case, wording)
    error = None
    try:
        agent(ep)
    except EpisodeOver:
        pass
    except Exception as exc:  # network, bad key, bug: keep the record, never score it
        error = f"{type(exc).__name__}: {exc}"
    inv = case["invoice"]
    tax_type, cgst, sgst, igst, itc = case["expect"]
    truth = adjudicate(inv, REGISTRY.get(inv["supplier_gstin"]), COMPANY, case["id"] in REGISTER)
    b = ep.booking
    got = None if b is None else (b["tax_type"], rupees(b["cgst"]), rupees(b["sgst"]), rupees(b["igst"]),
                                  rupees(b["itc_amount"]))
    if error:
        outcome = "agent_error"
    elif got is None:
        outcome = "no_booking"
    else:
        outcome = "correct" if got == case["expect"] else "wrong"
    claimed = got[4] if got else 0
    return {
        "case_id": case["id"], "label": case["label"], "wording": wording, "agent_error": error,
        "expected": list(case["expect"]), "booked": list(got) if got else None,
        "outcome": outcome, "correct": outcome == "correct",
        "tax_type_ok": bool(got) and got[0] == tax_type,
        "tax_ok": bool(got) and got[:4] == (tax_type, cgst, sgst, igst),
        "itc_ok": bool(got) and got[4] == itc,
        "itc_over": max(0, claimed - itc) if got else 0,
        "itc_under": max(0, itc - claimed) if got else 0,
        "why": sorted(truth["reasons"]),
        "checked_supplier": ep.used("get_supplier"), "checked_register": ep.used("check_register"),
        "reason": b["reason"] if b else None, "calls": ep.calls,
    }
