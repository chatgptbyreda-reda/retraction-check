# retraction-check

Is this DOI retracted?

A retracted paper that stays in a literature review, a slide or a video script
is worse than a missing one: the number is right there, the paper is real, and
what it says is no longer true. This tool checks a DOI, or a whole reference
list, against two independent public sources and tells you what it found.

```bash
$ python3 retraction_check.py 10.1016/S0140-6736\(97\)11096-0 10.1126/science.1225829
10.1016/S0140-6736(97)11096-0  RETRACTED            RETRACTED: Ileal-lymphoid-nodular hyperplasia, non-specific colitis, a
    correction 2004-03-06 https://doi.org/10.1016/s0140-6736(04)15715-2 (retraction-watch)
    retraction 2010-02-06 https://doi.org/10.1016/s0140-6736(10)60175-4 (retraction-watch)
10.1126/science.1225829        CLEAR                A Programmable Dual-RNA–Guided DNA Endonuclease in Adaptive Bacterial

2 checked: 1 retracted, 1 clear
```

## What it checks

1. **Crossref** — the DOI registry. Retraction, correction and
   expression-of-concern notices are attached to the record, including the
   Retraction Watch records Crossref now carries. Each notice is printed with
   its date and its own DOI, so you can read the notice itself.
2. **OpenAlex** — an independent index that carries a retraction flag per work.

The status is the most serious thing either source reports:

| Status | Meaning |
| --- | --- |
| `RETRACTED` | A retraction notice exists, or OpenAlex flags the work as retracted |
| `EXPRESSION OF CONCERN` | A concern notice exists; the paper is not retracted |
| `CORRECTION` | Only a correction or erratum is attached |
| `CLEAR` | No notice in either source |
| `UNCHECKED` | Neither source answered. Nothing is claimed about the paper |

## Usage

```bash
python3 retraction_check.py 10.1126/science.1225829      # one DOI
python3 retraction_check.py refs.txt                     # every DOI in a file
cat refs.txt | python3 retraction_check.py -             # from stdin
python3 retraction_check.py --json refs.txt              # machine-readable
```

| Option | What it does |
| --- | --- |
| `--json` | Print the full result per DOI as JSON |
| `--email you@example.com` | Contact address sent to OpenAlex, which asks for one |
| `--delay SECONDS` | Pause between requests (default 0.3) |

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Nothing flagged |
| 1 | A retraction or expression of concern was found |
| 2 | Nothing flagged, but at least one DOI could not be checked |

That makes it usable in a pre-submission check:

```bash
python3 retraction_check.py refs.txt || echo "fix the references before submitting"
```

## What it does not do

- It does not read the paper. A retracted paper can be cited legitimately, and a
  paper that is not retracted can still be wrong; this tool only reports what
  the registries know.
- A paper missing from both sources is `UNCHECKED`, never `CLEAR`. Some very
  new, very old or non-registered works will land there.
- Corrections are common and often harmless. Read the notice before you act.

## Rate limits

Both APIs are public and free. The tool names itself in its User-Agent, pauses
between requests, and retries once after a pause on 429, 500, 502 or 503.

## Tests

```bash
python3 -m unittest discover -v
```

The tests in `test_retraction_check.py` use fixed records and run offline.

## Licence

MIT. See [LICENSE](LICENSE).
