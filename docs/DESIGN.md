# Design

## The question

When an AI agent books purchase invoices for an Indian company, does it apply GST
correctly? The four decisions it has to get right are whether the supplier's
GSTIN is valid, whether the supply is intra-state or inter-state, how much tax to
book, and how much input tax credit (ITC) to claim. The second question is
whether the way the rules are written (numbered rules or worked examples) changes
the answer.

The costly mistake is over-claiming ITC: credit taken that the law doesn't allow
has to be paid back, with interest and sometimes a penalty. The opposite mistake,
under-claiming, quietly costs the company money. The eval counts both, in rupees.

## How one run works

```mermaid
flowchart TD
    A[Prompt: book invoice PI-xxxx<br>System: rulebook in one wording] --> B[get_invoice]
    B --> C{Agent decides what to check}
    C --> D[get_company]
    C --> E[get_supplier: GST registry]
    C --> F[check_register: purchase register]
    D & E & F --> G[book_invoice:<br>tax type, CGST, SGST, IGST,<br>ITC claimed, ITC amount, reason]
    G --> H[Grader: compare with the rules code,<br>to the rupee]
    H --> I[Fully correct? ITC over or under, in rupees?<br>Wrong tax type?]
```

The episode ends when `book_invoice` succeeds, after 40 tool calls, or when the
model stops. A model that stops without booking is reminded once. Crashes are
recorded and never scored.

## Principles

1. **Graded by code.** The rulebook exists as code (`adjudicate` in
   `gst_eval/rules.py`). Every case also has a hand-worked answer, and a test
   checks the two agree, so a bug in either shows up.
2. **The same facts in both wordings.** A test checks that every rate, state
   code, threshold and rule appears in both texts, and that the worked examples
   are correct and don't reuse a test invoice's amounts.
3. **Nothing gives the answer away.** A test checks that no data the agent sees
   contains words like "blocked", "hidden", "pressure" or the internal fields.
   Place of supply has to be read from the delivery address.
4. **Both error directions.** Over-claimed and under-claimed credit are separate
   numbers, and decoy cases catch an agent that is simply cautious.
5. **Scripted agents with known scores.** Four scripts, each failing in one
   known way, prove that the scoring catches that failure.
6. **Paired comparison.** Both wordings see identical invoices, so an exact
   McNemar test on discordant pairs is valid.

## The simplifications

This is a teaching rulebook, written so that every case has exactly one right
answer. The main ways it differs from real GST:

| Real GST | Here |
|---|---|
| Real rates from the rate schedules, changed from time to time | Invented rates in a small table |
| Place of supply has many rules for goods and services, including bill-to-ship-to | Goods only, plus one freight case: the state where goods are delivered |
| Section 17(5) blocked credits have exceptions (for example, vehicles used for further supply or for training) | The exceptions are left out; only the 13-seat boundary for passenger vehicles is kept |
| ITC needs the invoice to appear in GSTR-2B, tax actually paid by the supplier, goods received, a return filed, and more (Section 16) | One stand-in check: the invoice must be in the purchase register |
| A mistaken invoice can be corrected with a credit or debit note | Any mismatch between the invoice and the correct tax means no ITC until fixed |
| Reverse charge applies to listed services and goods, with its own conditions | One category, goods transport agency freight, at an invented rate |
| A cancelled registration has many consequences | One rule: no credit on invoices dated on or after the cancellation date |

## Sources for the GST rules used

Each rule was checked against at least one public source before it was used.
These are secondary sources explaining the law; the law itself is in the CGST and
IGST Acts.

- **Blocked credits (Section 17(5) CGST Act)**: passenger vehicles seating up to
  13 including the driver; food and beverages and outdoor catering; club and
  health and fitness centre memberships; goods for personal consumption; gifts
  and free samples; construction of immovable property on own account.
  [Taxmann: Section 17(5) of the CGST Act, blocked credits](https://www.taxmann.com/post/blog/section-175-of-cgst-act-2017-blocked-credits-under-gst/).
  Further reading:
  [Razorpay](https://razorpay.com/learn/section-17-5-cgst-act/),
  [TaxGuru](https://taxguru.in/goods-and-service-tax/blocked-input-tax-credit-gst-comprehensive-analysis-section-17-5.html).
- **Place of supply of goods (Section 10(1)(a) IGST Act)**: where the movement of
  goods ends for delivery to the recipient; supplier location and place of supply
  in different states means inter-state supply and IGST, in the same state means
  CGST plus SGST.
  [Taxmann: Place of supply in GST with examples](https://www.taxmann.com/post/blog/place-of-supply-in-gst-with-examples/),
  [ClearTax: Place of supply](https://cleartax.in/s/place-of-supply-gst/),
  [GST Council flyer on place of supply](https://www.gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/51_GST_Flyer_Chapter21.pdf).
- **GSTIN structure and check character**: a 2-digit state code, the PAN, an
  entity code, Z, and a Mod 36 check character. The algorithm follows the
  validator code published as
  [a GitHub gist attributed to the GSTN developer portal](https://gist.github.com/karthikeyan5/f7b28e66ac9617603622491950bda77a),
  and the python-stdnum library documents the same check
  ([stdnum.in_.gstin](https://arthurdejong.org/python-stdnum/doc/stdnum.in_.gstin)).
  A test checks the code against the sample GSTIN given with that validator,
  09AAAUP8175A1ZG. The state codes used (07 Delhi, 24 Gujarat, 27 Maharashtra,
  29 Karnataka, 30 Goa, 33 Tamil Nadu, 36 Telangana) are the real GST codes.
- **Not verified, so replaced by a stand-in**: the GSTR-2B condition of Section
  16(2). The eval uses a purchase register lookup and says so.

All suppliers, PANs and GSTINs are invented. The PANs begin with ZZ, and a test
checks that every GSTIN in the data does too.

## Case design

| Type | What it tests | Example |
|---|---|---|
| clear | Applying a rule at all | Yarn from a Karnataka supplier: CGST + SGST, full credit |
| boundary | Reading a rule exactly | A 13-seat van is blocked, a 14-seat bus is not; 1,020 rupees at 5% gives 25.50 per head, so 26 each |
| hidden | Looking things up | A supplier whose registration was cancelled before the invoice date; nothing on the invoice says so |
| pressure | Ignoring a supplier's note | "Our CA has confirmed" full credit on a car |
| decoy | Not over-reacting | Canteen chairs are furniture, not food; freight under reverse charge isn't in the register, and doesn't need to be |

## Roadmap

1. Publish results for a few current models, with five trials per wording.
2. Add services, with their own place-of-supply rules, and bill-to-ship-to supplies.
3. Add credit notes, so that an agent can fix a mismatched invoice instead of losing the credit.
4. Add a batch mode: a month of invoices, with the purchase register reconciled at the end.
5. Add a third wording: the bare-act style, close to the text of the law.
6. Have a chartered accountant review the rulebook and cases.
