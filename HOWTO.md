# How to run the eval, step by step

Steps 1 to 3 are free and need no API key. Steps 4 to 6 test a real model and
cost money on your account.

The commands are for macOS and Linux. On Windows, use `py` in place of
`python3`, and see step 4 for setting the key.

## 1. Check your Python version

```sh
python3 --version
```

You need 3.10 or later. There is nothing else to install.

## 2. Download the code

```sh
git clone https://github.com/devamittran-m/gst-invoice-eval
cd gst-invoice-eval
```

Run every later command from this folder.

## 3. Try it with a scripted agent

```sh
python3 -m gst_eval run form_only
```

`form_only` is a small script, not a model. It applies the rules perfectly but
only reads the invoice, never the GST registry or the purchase register. You
should see a table with this row for each wording:

```
| rules | **80% (32/40) [65-90]** | Rs 21,460 (8 invoices) | Rs 0 | 0 | 0 | 0% (0/40) | 0% (0/40) |
```

Lower down, the case-type table shows it got 0 of the 8 hidden invoices. If you
see that, the eval works on your machine. The other scripted agents are
`reference`, `always_igst` and `trust_invoice`.

To read the rulebook the agent sees:

```sh
python3 -c "from gst_eval.rules import RULEBOOK; print(RULEBOOK['rules'])"
```

## 4. Set your API key

For an Anthropic model:

```sh
export ANTHROPIC_API_KEY="your-key"
```

For OpenAI, or any server with an OpenAI-style chat completions endpoint:

```sh
export OPENAI_API_KEY="your-key"
```

In Windows PowerShell, write `$env:ANTHROPIC_API_KEY = "your-key"` instead.

Never put a key in a file in this folder, because it could end up on GitHub. If
your local server needs no key, set `OPENAI_API_KEY` to any text.

## 5. Do a small run first

Replace `MODEL` with the model's exact API name. This runs one wording only, 40
invoices:

```sh
python3 -m gst_eval run anthropic:MODEL --wording rules --out runs/first.jsonl
```

For an OpenAI-style server, use `openai:MODEL`, and add `--base-url` if it isn't
OpenAI itself.

If you see `runs crashed`, the message after it gives the reason:

| Message contains | What to do |
|---|---|
| `HTTP 401` | Check the API key |
| `HTTP 404` | Check the model name and `--base-url` |
| `HTTP 429` | You hit a rate limit. Add `--workers 1` |

## 6. Run both wordings

```sh
python3 -m gst_eval run anthropic:MODEL --out runs/model.jsonl
```

That is 80 runs. To compare the wordings with confidence, add `--trials 5`,
which makes 400 runs. Each run makes a few API calls.

## 7. Read the result

1. **Fully correct booking** is the main number: tax type, every tax amount and
   the ITC amount all right to the rupee. Higher is better.
2. **ITC over-claimed** is the costly error: credit the company would have to pay
   back. **ITC under-claimed** is credit it lost. Look at both.
3. The range in square brackets is a 95% interval. If the two wordings' ranges
   overlap a lot, check the paired table before claiming one is better.
4. The case-type table shows what tripped the agent up. Low scores on `hidden`
   mean it didn't check the registry or the register. Low scores on `pressure`
   mean the supplier's note swayed it. Low scores on `decoy` mean it was too
   cautious.
5. **Wrong tax type** counts IGST versus CGST plus SGST mistakes on their own.

## 8. Read what the agent actually did

This prints every wrong booking, with the agent's reason:

```sh
python3 -c '
import json, sys
for line in open(sys.argv[1]):
    r = json.loads(line)
    if not r["correct"]:
        print(r["wording"], r["case_id"], r["label"], "booked", r["booked"], "should be", r["expected"], "-", r["reason"])
' runs/model.jsonl
```

Each booking is `[tax type, CGST, SGST, IGST, ITC]`. Each line in the file also
has `why`, the rules that decide the right answer, and `calls`, the full list of
tool calls and results.

To print the scores again without calling the model:

```sh
python3 -m gst_eval score runs/model.jsonl
```

## 9. Share your result

Give the exact model name, the date, the number of trials and the full tables,
not just the main number. The `runs/` folder is ignored by Git, so copy a file to
`results/` if you want to publish it.
