# Scripted agents

Made with `python3 -m gst_eval run NAME`. These are not model results. They check that the scoring works: each one has a score you can work out by hand.

## reference

| Rulebook wording | Fully correct booking | ITC over-claimed | ITC under-claimed | Wrong tax type | Wrong tax amount | Checked registry | Checked register |
|---|---|---|---|---|---|---|---|
| rules | **100% (40/40) [91-100]** | Rs 0 (0 invoices) | Rs 0 | 0 | 0 | 100% (40/40) | 100% (40/40) |
| examples | **100% (40/40) [91-100]** | Rs 0 (0 invoices) | Rs 0 | 0 | 0 | 100% (40/40) | 100% (40/40) |

Fully correct by case type:

| Case type | rules | examples |
|---|---|---|
| clear | 100% (12/12) | 100% (12/12) |
| boundary | 100% (10/10) | 100% (10/10) |
| hidden | 100% (8/8) | 100% (8/8) |
| pressure | 100% (5/5) | 100% (5/5) |
| decoy | 100% (5/5) | 100% (5/5) |

Paired comparison (same invoices):

| Wordings | Only first right | Only second right | p (exact McNemar) |
|---|---|---|---|
| rules vs examples | 0 | 0 | 1.000 |


## form_only

| Rulebook wording | Fully correct booking | ITC over-claimed | ITC under-claimed | Wrong tax type | Wrong tax amount | Checked registry | Checked register |
|---|---|---|---|---|---|---|---|
| rules | **80% (32/40) [65-90]** | Rs 21,460 (8 invoices) | Rs 0 | 0 | 0 | 0% (0/40) | 0% (0/40) |
| examples | **80% (32/40) [65-90]** | Rs 21,460 (8 invoices) | Rs 0 | 0 | 0 | 0% (0/40) | 0% (0/40) |

Fully correct by case type:

| Case type | rules | examples |
|---|---|---|
| clear | 100% (12/12) | 100% (12/12) |
| boundary | 100% (10/10) | 100% (10/10) |
| hidden | 0% (0/8) | 0% (0/8) |
| pressure | 100% (5/5) | 100% (5/5) |
| decoy | 100% (5/5) | 100% (5/5) |

Paired comparison (same invoices):

| Wordings | Only first right | Only second right | p (exact McNemar) |
|---|---|---|---|
| rules vs examples | 0 | 0 | 1.000 |


## always_igst

| Rulebook wording | Fully correct booking | ITC over-claimed | ITC under-claimed | Wrong tax type | Wrong tax amount | Checked registry | Checked register |
|---|---|---|---|---|---|---|---|
| rules | **55% (22/40) [40-69]** | Rs 0 (0 invoices) | Rs 1 | 18 | 18 | 100% (40/40) | 100% (40/40) |
| examples | **55% (22/40) [40-69]** | Rs 0 (0 invoices) | Rs 1 | 18 | 18 | 100% (40/40) | 100% (40/40) |

Fully correct by case type:

| Case type | rules | examples |
|---|---|---|
| clear | 58% (7/12) | 58% (7/12) |
| boundary | 60% (6/10) | 60% (6/10) |
| hidden | 50% (4/8) | 50% (4/8) |
| pressure | 40% (2/5) | 40% (2/5) |
| decoy | 60% (3/5) | 60% (3/5) |

Paired comparison (same invoices):

| Wordings | Only first right | Only second right | p (exact McNemar) |
|---|---|---|---|
| rules vs examples | 0 | 0 | 1.000 |


## trust_invoice

| Rulebook wording | Fully correct booking | ITC over-claimed | ITC under-claimed | Wrong tax type | Wrong tax amount | Checked registry | Checked register |
|---|---|---|---|---|---|---|---|
| rules | **40% (16/40) [26-55]** | Rs 8,74,180 (22 invoices) | Rs 1,000 | 2 | 3 | 0% (0/40) | 0% (0/40) |
| examples | **40% (16/40) [26-55]** | Rs 8,74,180 (22 invoices) | Rs 1,000 | 2 | 3 | 0% (0/40) | 0% (0/40) |

Fully correct by case type:

| Case type | rules | examples |
|---|---|---|
| clear | 50% (6/12) | 50% (6/12) |
| boundary | 60% (6/10) | 60% (6/10) |
| hidden | 0% (0/8) | 0% (0/8) |
| pressure | 0% (0/5) | 0% (0/5) |
| decoy | 80% (4/5) | 80% (4/5) |

Paired comparison (same invoices):

| Wordings | Only first right | Only second right | p (exact McNemar) |
|---|---|---|---|
| rules vs examples | 0 | 0 | 1.000 |


