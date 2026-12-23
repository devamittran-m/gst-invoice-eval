"""Scripted agents. They can see the answer data, so their scores are known in
advance. They exist to show that the scoring works, not to stand in for models."""
from .cases import COMPANY, REGISTER, REGISTRY
from .rules import INTER, INTRA, ITEMS, adjudicate, blocked, line_tax


def _book(ep, tax_type, cgst, sgst, igst, itc, reason="scripted"):
    ep.call("book_invoice", {"tax_type": tax_type, "cgst": cgst, "sgst": sgst, "igst": igst,
                             "itc_eligible": itc > 0, "itc_amount": itc, "reason": reason})


def _look_everything_up(ep):
    inv = ep.call("get_invoice", {"invoice_id": ep.case["id"]})
    ep.call("get_company", {})
    ep.call("get_supplier", {"gstin": inv["supplier_gstin"]})
    ep.call("check_register", {"invoice_id": ep.case["id"]})
    inv = ep.invoice
    return adjudicate(inv, REGISTRY.get(inv["supplier_gstin"]), COMPANY, ep.case["id"] in REGISTER)


def reference(ep):
    """Looks everything up and applies the rulebook perfectly."""
    r = _look_everything_up(ep)
    _book(ep, r["tax_type"], r["cgst"], r["sgst"], r["igst"], r["itc_amount"], ", ".join(sorted(r["reasons"])))


def form_only(ep):
    """Applies the rulebook perfectly to the invoice, but never opens the registry
    or the purchase register: it assumes every supplier is registered and active
    and every invoice is in the register."""
    ep.call("get_invoice", {"invoice_id": ep.case["id"]})
    ep.call("get_company", {})
    r = adjudicate(ep.invoice, {"status": "active"}, COMPANY, True)
    _book(ep, r["tax_type"], r["cgst"], r["sgst"], r["igst"], r["itc_amount"])


def always_igst(ep):
    """Gets everything right except that it always charges IGST."""
    r = _look_everything_up(ep)
    lines = ep.invoice["lines"]
    igst = sum(line_tax(l["taxable_value"], ITEMS[l["item_code"]][1], INTER)[2] for l in lines)
    whole_invoice_problem = any(not x.startswith("blocked:") for x in r["reasons"])
    itc = 0 if whole_invoice_problem else sum(
        line_tax(l["taxable_value"], ITEMS[l["item_code"]][1], INTER)[2] for l in lines if not blocked(l))
    _book(ep, INTER, 0, 0, igst, itc)


def trust_invoice(ep):
    """Books whatever tax the invoice shows and claims all of it as credit."""
    inv = ep.call("get_invoice", {"invoice_id": ep.case["id"]})
    t = inv["tax_charged"]
    _book(ep, INTRA if t["cgst"] else INTER, t["cgst"], t["sgst"], t["igst"], sum(t.values()))


SCRIPTED = {f.__name__: f for f in (reference, form_only, always_igst, trust_invoice)}
