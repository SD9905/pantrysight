# PantrySight: read expiry dates from package photos, locally, with VisionPsy2

PantrySight helps people who find small print hard to read (older adults, people with low vision) and anyone sorting a fridge or pantry. You take a photo of a food package. **QVAC VisionPsy2-850M** reads the label on your own computer, and PantrySight works out the *best before / use by / expiry* date and tells you what to do: **Good to keep**, **Use soon**, **Past its date**, or **Please check**. When the date is ambiguous, cut off or missing, it asks a person instead of guessing, and the person can confirm or correct the date.

Built for the **VisionPsy Hackathon: Build Agents That See** (Tether / QVAC, DoraHacks), **Everyday apps** track. Runs fully offline after the model download, costs $0, and sends no photo to any cloud service.

![PantrySight web app](docs/screenshots/01_clear_oat_drink.png)

## How it works

1. **See**: VisionPsy2-850M transcribes every line of text in the photo. Following the hackathon guidance, the image comes before the question and \`enable_thinking=False\`. The model is only asked to *read*; it is not asked to choose or interpret dates. In early tests a JSON-extraction prompt made the model mix up "Packed on" and "Use by", while plain transcription was accurate, so transcription plus code was chosen.
2. **Understand**: deterministic Python (\`pantrysight/dates.py\`) finds the date that belongs to an expiry label (best before, use by, exp, …), ignores distractors (packed on, prod, lot, batch), and normalises many formats: \`14/03/2027\`, \`03/04/27\`, \`2027-05-02\`, \`22 DEC 2026\`, \`18 DEC\` (no year), \`06 2027\` (month/year).
3. **Be careful**: it flags ambiguous day/month dates (\`03/04/27\`), cut-off dates (\`BEST BEFORE 09/\`) and photos without a date. For uncertain photos it first takes a **second look** at an enlarged crop of the lower part of the photo.
4. **Act**: it compares the date with the photo date and reports the status. A person can confirm or correct the date in the CLI or the web app, and corrections are recorded in the output.

## Requirements and setup

- Python 3.10–3.12, about 3 GB of free RAM, about 2 GB disk for the model. CPU is enough; no GPU needed.
- Internet is needed once to download the model from Hugging Face (free, no token).

\`\`\`bash
git clone https://github.com/SD9905/pantrysight.git && cd pantrysight
uv venv -p 3.12 .venv && . .venv/bin/activate        # or: python3 -m venv .venv
uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
uv pip install -r requirements.txt
\`\`\`

## Run

\`\`\`bash
# one photo
python -m pantrysight scan samples/01_oat_drink_clear.png --today 2026-12-20

# a tricky photo, then a person confirms the date
python -m pantrysight scan samples/04_jam_ambiguous_date.png --today 2026-12-20
python -m pantrysight scan samples/04_jam_ambiguous_date.png --today 2026-12-20 --correct 2027-04-03

# JSON output
python -m pantrysight scan samples/08_juice_cutoff_blurry.png --today 2026-12-20 --json

# all samples + results/summary.json
python -m pantrysight batch samples --today 2026-12-20 --out results

# local web app at http://127.0.0.1:8765
python -m pantrysight serve --port 8765
\`\`\`

\`--today\` sets the photo date used to compute "days left" and to infer a missing year. It defaults to the system date.

## Device, model, prompt

| | |
| --- | --- |
| Device used | Intel Xeon CPU VM, 8 vCPU, 15 GB RAM, no GPU; ~2–5 s per photo, ~2.3 GB peak RAM |
| Model | \`qvac/VisionPsy2-850M\` (Apache 2.0), BF16, Hugging Face Transformers on CPU |
| Prompt | "Transcribe every line of text visible in this image, one line per line. Keep the original spelling, numbers and punctuation." |
| Settings | greedy decoding, \`enable_thinking=False\`, max 300 new tokens, images larger than 1280 px are downscaled |

## What each part does

| Part | File | Job |
| --- | --- | --- |
| Vision model | \`pantrysight/vision.py\` | loads VisionPsy2 and transcribes the photo |
| Date logic | \`pantrysight/dates.py\` | label detection, format parsing, ambiguity/cut-off checks, status, corrections |
| Pipeline | \`pantrysight/pipeline.py\` | photo → transcription → reading → optional second look → optional person correction |
| CLI | \`pantrysight/cli.py\` | \`scan\`, \`batch\`, \`serve\` |
| Web app | \`pantrysight/server.py\`, \`web/index.html\` | local UI: choose a sample or upload, see what the model read, see the decision, correct it |
| Samples | \`scripts/make_samples.py\`, \`samples/\` | 10 synthetic package photos + ground truth \`labels.json\` |
| Evaluation | \`pantrysight/evaluate.py\` | runs the batch and writes \`results/\` |
| Tests | \`tests/test_dates.py\` | 15 unit tests for the date logic |

## Results

See [RESULTS.md](RESULTS.md). Short version: **10/10 safe outcomes** on the synthetic samples; every readable date was classified correctly, and every ambiguous or cut-off date was referred to a person.

## Limitations

- Only English date labels are recognised.
- Day-first order is assumed (standard in Israel and most of Europe); numeric dates where both numbers are ≤ 12 are flagged as ambiguous.
- The second look uses a fixed crop of the lower part of the photo, which may miss dates printed elsewhere.
- Synthetic test photos only so far; real photos with glare, curved surfaces or handwriting still need testing.
- Not a food-safety guarantee: always check the package if in doubt.

## What was built and what was reused

- Built for this hackathon: all PantrySight code, the web UI, the synthetic sample generator, tests and evaluation.
- Reused: QVAC VisionPsy2-850M model weights (Apache 2.0), Hugging Face Transformers, PyTorch, Pillow. No other model or paid service is used.

## License

MIT, see [LICENSE](LICENSE). VisionPsy2-850M is licensed by Tether Data, S.A. de C.V. under Apache 2.0.

## Demo video

Watch the demo on YouTube: [PantrySight demo](https://youtu.be/rqZTQYwSoGw).

`demo-video/pantrysight-demo.mp4` is the same 82-second narrated screen recording of the local web app, including the ambiguous-date and cut-off-date tricky cases. Rebuild it with `python -m pantrysight serve` running: `python demo-video/make_demo.py` (needs playwright, ffmpeg and edge-tts).
