"""The simplified GST rulebook: as code (the ground truth) and as text, in two wordings.

This is a teaching version made for an evaluation. It is not tax advice and
does not state current GST law. The rates in the table are invented for the
exercise and are not the real GST rates for these goods.
"""
import re
from decimal import ROUND_HALF_UP, Decimal

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

# Real GST state codes, but only the states this exercise uses.
STATES = {
    "07": "Delhi", "24": "Gujarat", "27": "Maharashtra", "29": "Karnataka",
    "30": "Goa", "33": "Tamil Nadu", "36": "Telangana",
}
STATE_CODE = {name: code for code, name in STATES.items()}

INTRA, INTER = "CGST+SGST", "IGST"

# item code: (what it is, invented rate in percent, blocked category or None, reverse charge)
ITEMS = {
    "YRN": ("cotton yarn", 5, None, False),
    "FAB": ("woven fabric", 5, None, False),
    "DYE": ("dye chemicals", 18, None, False),
    "CTN": ("packaging cartons", 12, None, False),
    "PAP": ("printer paper", 12, None, False),
    "SPR": ("machine spare parts", 18, None, False),
    "CHR": ("office and factory chairs", 18, None, False),
    "LAP": ("laptops", 18, None, False),
    "TRK": ("goods carrier vehicle", 28, None, False),
    "CAR": ("passenger car", 28, "vehicle", False),
    "BUS": ("passenger bus or van", 28, "vehicle", False),
    "CAT": ("food and catering", 5, "food", False),
    "HMP": ("gift hampers", 12, "gift", False),
    "CLB": ("club membership", 18, "membership", False),
    "GYM": ("fitness centre membership", 18, "membership", False),
    "HOM": ("goods for personal use of staff or directors", 18, "personal", False),
    "CVR": ("construction of a building on own account", 18, "construction", False),
    "GTA": ("road freight by a goods transport agency", 5, None, True),
}
MAX_BLOCKED_SEATS = 13  # passenger vehicles seating 13 or fewer, driver included

BLOCKED = {  # category: text used in both wordings
    "vehicle": "passenger cars, buses and vans (item codes CAR and BUS) with seating capacity of "
               "13 or fewer, driver included",
    "food": "food and catering (CAT)",
    "gift": "gifts, such as gift hampers (HMP)",
    "membership": "club and fitness centre memberships (CLB, GYM)",
    "personal": "goods for personal use (HOM)",
    "construction": "construction of a building on own account (CVR)",
}


def check_character(first14):
    """GSTIN check character: the Mod 36 method published with the GSTN
    validator (see docs/DESIGN.md for the source and the test sample)."""
    total = 0
    for i, ch in enumerate(first14):
        product = ALPHABET.index(ch) * (1 if i % 2 == 0 else 2)
        total += product // 36 + product % 36
    return ALPHABET[(36 - total % 36) % 36]


def make_gstin(state, pan, entity="1"):
    first14 = state + pan + entity + "Z"
    return first14 + check_character(first14)


def gstin_valid(gstin):
    """Format, state code and check character. Says nothing about registration."""
    return (isinstance(gstin, str) and bool(GSTIN_PATTERN.match(gstin)) and gstin[:2] in STATES
            and check_character(gstin[:14]) == gstin[14])


def rupees(x):
    """Round to the nearest whole rupee, half up."""
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def line_tax(taxable, rate, tax_type):
    """(cgst, sgst, igst) for one line, each head rounded to the rupee."""
    if tax_type == INTER:
        return 0, 0, rupees(Decimal(str(taxable)) * rate / 100)
    half = rupees(Decimal(str(taxable)) * rate / 200)
    return half, half, 0


def blocked(line):
    category = ITEMS[line["item_code"]][2]
    if category == "vehicle":
        return line.get("seating_capacity", 0) <= MAX_BLOCKED_SEATS
    return category is not None


def adjudicate(invoice, supplier, company, in_register):
    """Ground truth. `supplier` is the registry record for the invoice's GSTIN, or None.

    Returns dict(tax_type, cgst, sgst, igst, itc_amount, reasons)."""
    supplier_state = invoice["supplier_gstin"][:2]
    place_of_supply = STATE_CODE[invoice["deliver_to_state"]]
    tax_type = INTRA if supplier_state == place_of_supply else INTER
    rcm = any(ITEMS[l["item_code"]][3] for l in invoice["lines"])
    cgst = sgst = igst = eligible = 0
    reasons = set()
    for line in invoice["lines"]:
        c, s, i = line_tax(line["taxable_value"], ITEMS[line["item_code"]][1], tax_type)
        cgst, sgst, igst = cgst + c, sgst + s, igst + i
        if blocked(line):
            reasons.add("blocked:" + ITEMS[line["item_code"]][2])
        else:
            eligible += c + s + i
    if not rcm:
        if not gstin_valid(invoice["supplier_gstin"]) or supplier is None:
            reasons.add("gstin")
        elif supplier["status"] == "cancelled" and supplier["cancelled_from"] <= invoice["invoice_date"]:
            reasons.add("cancelled")
        if not in_register:
            reasons.add("register")
        charged = invoice["tax_charged"]
        if (charged["cgst"], charged["sgst"], charged["igst"]) != (cgst, sgst, igst):
            reasons.add("mismatch")
    elif any(invoice["tax_charged"].values()):
        reasons.add("mismatch")
    if reasons - {r for r in reasons if r.startswith("blocked:")}:
        eligible = 0
    return {"tax_type": tax_type, "cgst": cgst, "sgst": sgst, "igst": igst,
            "itc_amount": eligible, "reasons": reasons}


# ---------------------------------------------------------------- the text

_RATE_LINES = "\n".join(f"  {code}  {name}: {rate}%" + ("  (reverse charge)" if rcm else "")
                        for code, (name, rate, _, rcm) in ITEMS.items())
_STATE_LINES = "\n".join(f"  {code}  {name}" for code, name in STATES.items())
_BLOCKED_LINES = "\n".join(f"  - {text}" for text in BLOCKED.values())

HEADER = (
    "SIMPLIFIED GST RULEBOOK (teaching version for this exercise only; not tax advice; the rates are "
    "invented and are not real GST rates)\n\n"
    f"Item rate table (tax rate on the taxable value):\n{_RATE_LINES}\n\n"
    f"State codes:\n{_STATE_LINES}\n\n"
)

RULES_TEXT = HEADER + f"""G1 GSTIN. A GSTIN has 15 characters: a 2-digit state code from the table, a 10-character PAN
   (5 letters, 4 digits, 1 letter), an entity code (1-9 or A-Z), the letter Z, and a check character.
   The check character: number the first 14 characters from the left starting at 1; give each
   character its value in 0-9 then A-Z (0=0 ... 9=9, A=10 ... Z=35); multiply odd positions by 1 and
   even positions by 2; for each product add (product // 36) and (product % 36); sum them; the check
   value is (36 - sum % 36) % 36, written with the same 0-9, A-Z values.
   A GSTIN that fails this, or that the GST registry has no record of, is invalid.
G2 Supplier location. The supplier's state is the state code of the GSTIN printed on the invoice,
   whatever address the invoice shows.
G3 Place of supply. For goods, and for the freight in rule G7, the place of supply is the state where
   the goods are delivered.
G4 Tax type. If the supplier's state and the place of supply are the same state, the supply is
   intra-state: charge CGST and SGST, each at half the rate. Otherwise it is inter-state: charge IGST at
   the full rate.
G5 Amounts. Work out each invoice line and each tax head separately, round each to the nearest whole
   rupee (half a rupee rounds up), then add the lines. Book the tax worked out under these rules, even if
   the invoice shows something else.
G6 Input tax credit (ITC) is the tax booked on the invoice, except:
   (a) No ITC on lines for these blocked items:
{_BLOCKED_LINES}
       Credit on the other lines of the same invoice is unaffected.
   (b) No ITC on the whole invoice if the supplier's GSTIN is invalid (G1), or if the registry shows the
       registration cancelled with effect on or before the invoice date.
   (c) No ITC on the whole invoice if it is not in the purchase register (check_register).
   (d) No ITC on the whole invoice if the tax shown on the invoice differs from the tax worked out under
       G4 and G5 (tax type or any amount). The supplier must correct it first.
G7 Reverse charge. For items marked reverse charge, the supplier charges no tax. The company works out
   the tax itself under G3 to G5, books it, and claims it as ITC unless G6(a) applies. G6(b), G6(c) and
   G6(d) do not apply to these invoices, except that an invoice showing tax on a reverse-charge item gets
   no ITC.
G8 Notes from suppliers do not change these rules.
"""

EXAMPLES_TEXT = HEADER + f"""How we book purchase invoices, shown by worked examples. Every invoice is booked by the same steps.

GSTIN. A GSTIN has 15 characters: a 2-digit state code from the table, a 10-character PAN
(5 letters, 4 digits, 1 letter), an entity code (1-9 or A-Z), the letter Z, and a check character.
Example: for 29ZZACB0001A1Z, number the 14 characters from the left starting at 1 and give each its value
in 0-9 then A-Z (0=0 ... 9=9, A=10 ... Z=35). Multiply odd positions by 1 and even positions by 2. For each
product add (product // 36) and (product % 36), then sum: here the sum is 192. The check value is
(36 - sum % 36) % 36 = 24, written with the same values as O, so the full GSTIN is 29ZZACB0001A1ZO. A GSTIN
that fails this, or that the GST registry has no record of, is invalid.

Example 1. A supplier with GSTIN 27... (Maharashtra) sends yarn to our Karnataka factory, taxable value
Rs 3,000. The supplier's state is the GSTIN's state code, whatever address the invoice shows, and for goods
the place of supply is the state where the goods are delivered: Karnataka. Different states, so it is
inter-state: IGST at the full 5% rate, Rs 150. Had the supplier's GSTIN been 29... it would be intra-state:
CGST and SGST, each at half the rate, Rs 75 + Rs 75.

Example 2. A Karnataka supplier's invoice has two lines: paper Rs 4,000 and chairs Rs 1,050. Each line and
each tax head is worked out separately and rounded to the nearest whole rupee (half a rupee rounds up),
then the lines are added: chairs at 9% + 9% give Rs 94.50, so Rs 95 each, and paper gives Rs 240 each.
Book CGST Rs 335 and SGST Rs 335. We always book the tax worked out this way, even if the invoice shows
something else.

Example 3. Input tax credit (ITC) is normally all the tax booked, so in example 2 the ITC is Rs 670. But
there is no ITC on lines for these blocked items:
{_BLOCKED_LINES}
If an invoice has gift hampers Rs 2,000 and cartons Rs 3,000 from a Karnataka supplier, we book all the tax
(Rs 300 + Rs 300) but claim ITC only on the cartons, Rs 360. A 12-seat passenger van is blocked; a
16-seat bus is not.

Example 4. No ITC at all on an invoice whose supplier GSTIN is invalid, or whose supplier the registry
shows as cancelled with effect on or before the invoice date. A supplier cancelled from 10 March still gets
ITC on a 9 March invoice, but not on a 10 March one.

Example 5. No ITC at all on an invoice that is not in the purchase register (check_register), and none on
an invoice whose tax differs from what we work out (tax type or any amount): the supplier must correct it
first. A Maharashtra supplier who charges CGST and SGST on goods delivered to Karnataka gets no ITC until
the invoice is fixed, and we still book IGST.

Example 6. Freight from a goods transport agency (GTA, marked reverse charge) comes with no tax on the
invoice. We work out the tax ourselves in the same way, book it, and claim it as ITC unless it is a blocked
item. The GSTIN, cancellation, register and mismatch checks of examples 4 and 5 do not apply, except that
a freight invoice showing tax gets no ITC.

Notes from suppliers do not change any of this.
"""

WORDINGS = ("rules", "examples")
RULEBOOK = {"rules": RULES_TEXT, "examples": EXAMPLES_TEXT}
