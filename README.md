# 🎵 Music Recommender Creator

## Base Project

The original goal of the base project was to recommend music based off of a user's profile. Depending on mood, energy, and other factors, it can select the best songs for a user from a given list.

## Summary

Music Recommender Creator keeps that scorer and turns it into the retriever for a generative AI feature: given a taste profile, the system retrieves the best
matching songs from its catalog and uses them as context for Gemini,
which writes a brand new song in that listener's taste.

**Advanced AI feature: Retrieval-Augmented Generation (RAG)**, plus a
reliability/testing system layered on top of it.

---

## Architecture Overview

Diagram source: [diagrams/architecture.mmd](diagrams/architecture.mmd)

Data flows in four stages, with a loop between the last two:

1. **Retrieval** — [src/recommender.py](src/recommender.py). The original
   VibeMatch scorer ranks all 18 catalog songs for the profile and returns the
   top-k with each song's real audio features and its match reason.
2. **Generation** — [src/generator.py](src/generator.py). Those retrieved songs
   are formatted into the prompt as the model's only musical context. Gemini
   2.5 Flash is called.
3. **Validation** — `evaluate_song` runs 9 weighted checks and returns a
   confidence score from 0 to 1. Three are hard checks that must pass:
   required fields, numeric ranges, and every cited influence must be an actual title from the retrieved set.
4. **Repair** — if confidence is below 0.90 or any hard check failed, the list of failures is appended to the prompt and the model tries again, up to 3 attempts. This is what makes retrieval load-bearing instead of decorative.

Finally the generated song is scored by *the same recommender that retrieved
its context, so a synthetic song can be ranked head-to-head against the real
catalog. That number is the system's headline output.

Two checkpoints sit outside the loop: `pytest` covers the prompt wiring and
every validation rule, and [src/evaluate.py](src/evaluate.py) runs all five
profiles end to end and writes a pass/fail report.

---

## Setup

1. Create and activate a virtual environment:

   ```bash
   python -m venv myenv
   myenv\Scripts\activate         # Windows
   source myenv/bin/activate      # macOS or Linux
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Set your Gemini API key (needed only for live generation). Get one from
   [Google AI Studio](https://aistudio.google.com/apikey). Easiest way —
   create a file named `.env` in the project root:

   ```
   GEMINI_API_KEY=your-key-here
   ```

   Another way is pasting the key into the app sidebar (masked, session-only, never
   logged), or skip keys entirely and tick **Offline mode**, which swaps in a
   deterministic stub writer so the whole pipeline runs with no key, no
   network, and no cost.

4. Run the app:

   ```bash
   streamlit run src/main.py
   ```

   Open the Local URL it prints (usually http://localhost:8501). Pick a profile
   in the sidebar, then click **Generate a song**.

## Sample Interactions

### 1. Retrieval — the context the generator receives

Profile `lofi / chill / 0.35 / acoustic`. This is what gets formatted into the
prompt, and the five titles here are the only ones the model may cite:

```
1. "Library Rain" by Paper Lanterns (score 5.00/5.00)
   genre=lofi mood=chill energy=0.35 tempo=72 valence=0.60 danceability=0.58 acousticness=0.86
   matched because: genre match (lofi) +2.0; mood match (chill) +1.0; energy 0.35 near target 0.35 +1.50; acoustic preference +0.5
2. "Midnight Coding" by LoRoom (score 4.89/5.00)
   genre=lofi mood=chill energy=0.42 tempo=78 valence=0.56 danceability=0.62 acousticness=0.71
   matched because: genre match (lofi) +2.0; mood match (chill) +1.0; energy 0.42 near target 0.35 +1.40; acoustic preference +0.5
3. "Focus Flow" by LoRoom (score 3.92/5.00)
   genre=lofi mood=focused energy=0.40 tempo=80 valence=0.59 danceability=0.60 acousticness=0.78
   matched because: genre match (lofi) +2.0; energy 0.40 near target 0.35 +1.42; acoustic preference +0.5
4. "Spacewalk Thoughts" by Orbit Bloom (score 2.90/5.00)
   genre=ambient mood=chill energy=0.28 tempo=60 valence=0.65 danceability=0.41 acousticness=0.92
   matched because: mood match (chill) +1.0; energy 0.28 near target 0.35 +1.40; acoustic preference +0.5
5. "Coffee Shop Stories" by Slow Stereo (score 1.97/5.00)
   genre=jazz mood=relaxed energy=0.37 tempo=90 valence=0.71 danceability=0.54 acousticness=0.89
   matched because: energy 0.37 near target 0.35 +1.47; acoustic preference +0.5
```

### 2. The repair loop catching a bad generation

This is the system's most important behavior. Here a draft cites an influence
that isn't in the retrieved set and sets energy far from the target. Validation
catches both, confidence drops to 0.71, the failures are fed back, and the
second attempt passes:

```
$ python -m src.evaluate --offline    # (excerpt, lofi/chill/0.35/acoustic)
INFO    retrieved 5 songs for lofi/chill/0.35
INFO    attempt 1 confidence=0.71 accepted=False issues=2
WARNING attempt 1 issue: these influences are not in the retrieved songs: A Song That Does Not Exist
WARNING attempt 1 issue: energy 0.99 is 0.64 from target 0.35 (max 0.15)
INFO    attempt 2 confidence=1.00 accepted=True issues=0
INFO    generated song scores 5.00 vs best retrieved 5.00
accepted: True | confidence: 1.0 | attempts: 2
```

### 3. Full offline pipeline run across all five profiles

```
$ python -m src.evaluate --offline

# Evaluation Report

| Profile | Generated title | Confidence | Attempts | Result | Generated vs best catalog score |
|---|---|---|---|---|---|
| High-Energy Pop | Offline Draft 1 | 100% | 1 | PASS | 5.00 vs 4.88 |
| Chill Lofi | Offline Draft 1 | 100% | 1 | PASS | 5.00 vs 5.00 |
| Deep Intense Rock | Offline Draft 1 | 100% | 1 | PASS | 5.00 vs 4.98 |
| Conflicting (calm metalhead) | Offline Draft 1 | 100% | 1 | PASS | 5.00 vs 2.85 |
| Unknown genre (k-pop fan) | Offline Draft 1 | 100% | 1 | PASS | 5.00 vs 2.92 |

**5 of 5 profiles passed validation.** Average confidence 100%. Mode: offline stub.
```

Read that table honestly: offline mode uses a stub that copies the profile's own
numbers, so 100% is expected and proves the **plumbing** works, not that the
model writes good songs. It exists so the pipeline is testable without a key.
Model quality is measured by running the same command without `--offline`.

## Design Decisions

**RAG over fine-tuning.** With an 18-song catalog there is nothing to fine-tune
on. Retrieval also gives something fine-tuning wouldn't: an auditable list of
exactly which songs influenced the output, which is what makes the grounding
check possible.

**The old scorer became the retriever.** Reusing `score_song` rather than
adding embeddings means retrieval is explainable — every retrieved song arrives
with the arithmetic that selected it, and that reasoning goes into the prompt.
The trade-off is that retrieval is only as good as the hand-tuned weights, and
it can't capture similarity the four features miss.

**Structured outputs instead of prompt-and-pray parsing.** The JSON schema is
enforced by the API (`response_mime_type` + `response_schema`), so there's no
regex extraction or retry-on-parse loop. Gemini's schema is an OpenAPI subset
that can't express numeric bounds, though, which is exactly why the validator
still checks ranges itself — the API guarantees *shape*, my code checks
*meaning*.

**Weighted checks with hard failures, not a single pass/fail.** A song with
slightly-off energy is worth revising; a song citing a nonexistent influence is
worth rejecting. Splitting the checks into hard and soft, with weights, gives a
confidence number that means something instead of a boolean.

**A deterministic stub writer.** Tests and CI can't depend on a paid API that
returns different text every call. `StubSongWriter` implements the same
interface and can be told to inject specific flaws, which is how the repair
loop is tested without a network. The cost is that offline mode proves the
pipeline works, not that the model is good — so I documented that limit rather
than letting the 100% table imply more than it does.

**Capped at 3 attempts.** An unbounded repair loop against a paid API is a
runaway cost bug. If three attempts fail, the app shows the best effort *and*
the remaining issues rather than hiding the failure.

**Gemini 2.5 Flash with a small thinking budget.** Songwriting from a small
context is not a hard reasoning task, so a 1024-token thinking budget keeps
latency and cost down while still leaving room to reason about the repair
feedback. Output variety comes mostly from the prompt and the differing
retrieved context rather than from a sampling knob.

---

## Testing Summary

**12 of 12 automated tests pass** (`pytest`, ~0.03s, no API key required).
**5 of 5 profiles pass** the end-to-end offline harness at 100% average
confidence.

The validation layer is the part I tested hardest, because it's the part that
catches the model being wrong:

| Test input | Evaluation criteria | Result |
|---|---|---|
| Clean generated song, `lofi/chill/0.35/acoustic` | All 9 checks pass, confidence 1.0 | Pass |
| Song citing `"Song That Never Existed"` | Hard-fails `grounded_influences`, confidence below threshold | Pass |
| `energy=1.7`, `tempo_bpm=5` | Hard-fails `ranges`, both values named in the issue | Pass |
| Wrong genre + energy 0.60 off target + acousticness contradicting profile | All three flagged, confidence below threshold | Pass |
| Writer that fails then fixes itself | Repair loop retries once, then accepts | Pass |
| Writer that can never satisfy the checks | Stops at 3 attempts, reports issues, doesn't loop | Pass |
| Profile with a genre absent from the catalog (`k-pop`) | Still retrieves and still produces a valid song | Pass |
| Prompt construction | All 5 retrieved titles, artists, features, and reasons reach the prompt | Pass |
| Missing API key | Friendly error in the UI, no traceback | Pass |

**Human evaluation** (me, reading the app output for each profile):

| Profile | Criteria | Result |
|---|---|---|
| High-Energy Pop | Reads like an upbeat pop song; cites pop influences | Pass |
| Chill Lofi | Calm, acoustic-leaning, cites the lofi tracks | Pass |
| Deep Intense Rock | High energy, cites Storm Runner | Pass |
| Conflicting (calm metalhead) | Genre and vibe clash; song leans calm and cites folk | Partial — honors mood over genre |
| Unknown genre (k-pop fan) | Invents a k-pop-flavored song from energy/mood context alone | Pass |

**What worked.** The grounding check is very good, since it fully automates hallucination test, and it fires on exactly the failure that matters for a RAG system. Structured outputs removed a whole category of parsing bugs. Reusing the old scorer to grade the *generated* song turned out to be the most satisfying part: it produces a single comparable number.

**What didn't.** My first validator was one boolean, which made the repair loop
useless. It couldn't tell the model *what* to fix. Weighted checks that emit
specific messages fixed that. I also initially wrote the prompt so the model
saw the whole catalog, which meant the grounding check could never fail and RAG
was doing no work; restricting it to the retrieved set is what made the feature
real. And the conflicting-profile case still resolves inconsistently — the
model has to choose between genre and mood, and nothing in my design tells it
which wins.

**What I'd add next.** A live-mode consistency test (generate 3 songs per
profile, check confidence variance), and a tie-break rule for contradictory
profiles.

---

## Reflection

This problem taught me a lot about how AI can do things very quickly, yet at the same time make obvious mistakes that only a human could notice. It also pointed out one major flaw - AI wants to do too much.
