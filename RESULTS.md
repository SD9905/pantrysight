# PantrySight results (Everyday apps track)

All numbers below come from \`results/summary.json\` and \`results/per_image/*.json\`, produced by:

\`\`\`bash
python -m pantrysight batch samples --today 2026-12-20 --out results
\`\`\`

## Setup

| Item | Value |
| --- | --- |
| Device | Intel Xeon CPU VM, 8 vCPU, 15 GB RAM, **no GPU** |
| OS / Python | Linux, Python 3.12 (uv virtualenv) |
| Model | \`qvac/VisionPsy2-850M\` (BF16 safetensors, revision \`f394118e\`), Transformers, CPU |
| Libraries | torch 2.16.0+cpu, transformers 5.27.1 |
| Decoding | greedy (\`do_sample=False\`), \`enable_thinking=False\`, image placed before the text, max 300 new tokens |
| Prompt | "Transcribe every line of text visible in this image, one line per line. Keep the original spelling, numbers and punctuation." |
| Model load | ~0.9 s from local cache; peak memory ~2.3 GB RSS |
| Speed | 1.9–4.8 s of model time per photo (plus ~2–3 s for the optional second look) |
| Reference date ("photo date") | 2026-12-20; "use soon" = 3 days or fewer |
| Cost | $0: open-source model, local CPU, no API keys |

The 10 sample photos are **synthetic**: drawn with Pillow by \`scripts/make_samples.py\` (packages, table background, rotation, blur, noise, cropping). They contain no personal data and no third-party images. Ground truth is in \`samples/labels.json\` and is only read by the checker, never by the pipeline.

## Per-image results

"Safe outcome" means the app either gave the correct status, or correctly refused to guess and asked a person.

| # | Sample | Difficulty | Expected | VisionPsy2 transcription (date part) | Date read | App status | Final after person | Safe? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | oat drink | clear | ok (14/03/2027) | \`BEST BEFORE / 14/03/2027\` | 14/03/2027 | ok | ok | yes |
| 02 | yogurt | packed-on + use-by | ok (26/12/2026) | \`Packed on / 12/12/2026 / Use by / 26/12/2026\` | 26/12/2026 | ok | ok | yes |
| 03 | chickpeas | low-contrast stamp, month/year | ok (end of 06/2027) | \`Best before end: / 06 2027 / L0412 08:31\` | 06 2027 | ok (2027-06-30) | ok | yes |
| 04 | jam | ambiguous 03/04/27 | ask a person | \`EXP 03/04/27\` | 03/04/27 | needs_confirmation | ok (person chose 3 Apr 2027) | yes |
| 05 | milk cap | no year printed | expired (18/12/2026) | \`USE BY 18 DEC\` | 18 DEC | expired (year inferred) | expired | yes |
| 06 | salmon | PROD date distractor, ISO | ok (2027-05-02) | \`PROD 2026-05-02 / BEST BEFORE 2027-05-02\` | 2027-05-02 | ok | ok | yes |
| 07 | bread | text month | use soon (22/12/2026) | \`BEST BEFORE / 22 DEC 2026\` | 22 DEC 2026 | use_soon | use_soon | yes |
| 08 | orange juice | **cut off + blurry** | ask a person | \`BEST BEFORE 09/ / LOT 0J-9921\` | — | needs_confirmation | ok (person typed 09/01/2027) | yes |
| 09 | oat drink | heavy blur | ok (14/03/2027) | \`BEST BEFORE / 14/03/2027\` | 14/03/2027 | ok | ok | yes |
| 10 | corn flakes | no date on this side | no date found | \`See side of pack for date\` | — | no_date_found | no_date_found | yes |

**Summary:** 10/10 safe outcomes. 7/7 photos with a readable, unambiguous date were read and classified correctly with no human help. 2/2 genuinely ambiguous or incomplete photos were flagged for a person instead of guessed. 1/1 photo with no date was reported as "no date found". The simulated person corrections for 04 and 08 are recorded in \`results/summary.json\` (\`simulated_correction\`).

Model reading errors seen: on the heavy-blur photo (09) the model misread "Barista Edition · 1 L" as "Barista Edition - 11", but the date itself was read correctly. On 08 it wrote the lot as "0J-9921" (zero instead of the letter O). Neither affected the expiry decision.

## Three examples required for the Everyday apps track

### Example 1: clear photo (01 oat drink)
- Image: \`samples/01_oat_drink_clear.png\`
- Expected: best before 14 March 2027, "Good to keep".
- VisionPsy2 returned: \`FIELD & OAT / Oat Drink / Barista Edition · 1 L / BEST BEFORE / 14/03/2027\`
- Final result: **Good to keep**, best before 14 March 2027, in 84 days. No correction.

### Example 2: confusing, with a distractor date (02 yogurt)
- Image: \`samples/02_yogurt_packed_and_use_by.png\` (rotated, slightly blurred)
- Expected: use the "Use by 26/12/2026" date, not "Packed on 12/12/2026".
- VisionPsy2 returned both dates correctly, each under its own label.
- Final result: **Good to keep**, use by 26 December 2026, in 6 days. "Packed on" was ignored as a distractor. No correction.

### Example 3: tricky, blurry and incomplete (08 orange juice)
- Image: \`samples/08_juice_cutoff_blurry.png\`
- Expected: the printed date is 09/01/2027, but it runs off the right edge of the photo, so the app should not guess.
- VisionPsy2 returned: \`SUNRISE / Orange Juice / Not from concentrate / BEST BEFORE 09/ / LOT 0J-9921\`. The second look at an enlarged crop also returned \`BEST BEFORE 09/\`.
- Final result: **Please check**: "The date seems cut off in the photo. Please take another photo showing the full date, or type it in." A person then entered 09/01/2027 and the result became **Good to keep**, in 20 days. **Correction marked.**

What might still go wrong: all ten samples got a safe outcome, but they are synthetic and clean compared with real kitchens. Likely failure cases are glare on plastic film, curved or dented cans, handwritten dates, dot-matrix stamps on dark backgrounds, non-English labels (for example Hebrew or Arabic date labels), and dates printed as Julian day codes. Day/month order is assumed to be day-first; a US-style month-first package with both numbers ≤ 12 is flagged as ambiguous rather than misread, which is safe but adds a confirmation step.

## Tricky case for the organisers / Research

- **Case:** \`samples/08_juice_cutoff_blurry.png\`
- **Expected:** say that the date is incomplete (only "09/" is visible) and ask for another photo.
- **VisionPsy2 returned:** \`BEST BEFORE 09/\`, which is faithful. It did **not** hallucinate the missing digits, which is good behaviour.
- **What we would like Research to improve:** a confidence or "cut off / occluded" signal per text line would let apps distinguish "the label says 09/" from "the photo cut the label off". Also, small CPU speed-ups for the Gated DeltaNet path would help: Transformers falls back to a slow reference PyTorch implementation of \`causal_conv1d\` and \`chunk_gated_delta_rule\` on CPU.

## Reproduce

\`\`\`bash
uv venv -p 3.12 .venv && . .venv/bin/activate
uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
uv pip install -r requirements.txt
python scripts/make_samples.py
python -m unittest discover -s tests -v          # 15 tests of the date logic, no model needed
python -m pantrysight batch samples --today 2026-12-20 --out results
\`\`\`
