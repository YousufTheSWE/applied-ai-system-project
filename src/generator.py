"""
AI feature: Retrieval-Augmented Generation (RAG) song writer.

Pipeline: retrieve -> generate -> validate -> repair.

1. RETRIEVE  The existing rule-based recommender scores the whole catalog and
   returns the top-k songs for the user's profile, with the reason for each.
2. GENERATE  Those retrieved songs (their real audio features and match
   reasons) are the *only* musical context Gemini gets. It writes a brand new
   song grounded in them.
3. VALIDATE  A deterministic evaluator checks the generated song against the
   profile and against the catalog, and returns a confidence score.
4. REPAIR    If confidence is below threshold, the issues are fed back to the
   model and it revises. Up to MAX_ATTEMPTS tries.

Retrieval is not decoration: the model is told to name which retrieved songs
it drew from, and a generated song that cites a title not in the retrieved set
fails a hard check and triggers a repair.
"""

import json
import logging
import os
from pathlib import Path

try:
    from recommender import score_song
except ModuleNotFoundError:
    from src.recommender import score_song

ROOT = Path(__file__).resolve().parent.parent
LOG_PATH = ROOT / "logs" / "vibematch.log"

# Load GEMINI_API_KEY from a .env file at the project root, if there is one.
# Done at import so every entry point gets it (app, eval harness, tests).
# override=False, so a real environment variable always wins over the file.
try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
except ModuleNotFoundError:  # python-dotenv is optional; env vars still work
    pass

MODEL = "gemini-2.5-flash"
MAX_TOKENS = 8000
THINKING_BUDGET = 1024
MAX_ATTEMPTS = 3
ACCEPT_THRESHOLD = 0.90
ENERGY_TOLERANCE = 0.15

# Structured-outputs schema. The API guarantees valid JSON in this shape, so the
# evaluator below only has to check *meaning* (ranges, profile fit, grounding) —
# JSON Schema numeric bounds are not supported by structured outputs.
SONG_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "artist": {"type": "string"},
        "genre": {"type": "string"},
        "mood": {"type": "string"},
        "energy": {"type": "number"},
        "tempo_bpm": {"type": "integer"},
        "valence": {"type": "number"},
        "danceability": {"type": "number"},
        "acousticness": {"type": "number"},
        "lyrics": {"type": "string"},
        "influences": {"type": "array", "items": {"type": "string"}},
        "reasoning": {"type": "string"},
    },
    "required": [
        "title", "artist", "genre", "mood", "energy", "tempo_bpm", "valence",
        "danceability", "acousticness", "lyrics", "influences", "reasoning",
    ],
    "additionalProperties": False,
}

# Gemini's response schema is an OpenAPI subset: it has no `additionalProperties`,
# and it uses `propertyOrdering` to fix the order fields are generated in.
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": SONG_SCHEMA["properties"],
    "required": SONG_SCHEMA["required"],
    "propertyOrdering": SONG_SCHEMA["required"],
}

# finish_reason values that mean the model chose not to answer.
REFUSAL_REASONS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "RECITATION", "SPII"}

SYSTEM_PROMPT = """You are a songwriter for VibeMatch, a music recommender.

You will be given a listener's taste profile and the songs a rule-based
recommender retrieved for them from its catalog, including each song's real
audio features and why it matched.

Write ONE new song that fits the listener's profile and is clearly grounded in
the retrieved songs. Rules:
- Match the listener's requested genre and mood exactly.
- Set `energy` within 0.15 of their target energy.
- If the listener prefers acoustic, `acousticness` must be above 0.5; if not,
  it must be 0.5 or below.
- All of energy, valence, danceability, acousticness are 0.0-1.0. tempo_bpm is
  an integer between 40 and 220, consistent with the energy you chose.
- `influences` must list ONLY exact titles from the retrieved songs shown to
  you. Never invent a title. Cite the 2-3 that actually shaped your choices.
- `lyrics` is a 4-8 line excerpt, one line per newline.
- `title` must not reuse a retrieved song's title.
- `reasoning` is 1-2 sentences on how the retrieved songs shaped this one."""

logger = logging.getLogger("vibematch")


def configure_logging(level: int = logging.INFO) -> None:
    """Log to console and logs/vibematch.log. Safe to call repeatedly."""
    if logger.handlers:
        return
    logger.setLevel(level)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s")
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    for handler in (logging.FileHandler(LOG_PATH, encoding="utf-8"),
                    logging.StreamHandler()):
        handler.setFormatter(fmt)
        logger.addHandler(handler)


class GenerationError(RuntimeError):
    """Raised when the model could not be reached or returned nothing usable."""


# --- Step 2: prompt building ------------------------------------------------


def format_retrieved(retrieved) -> str:
    """Render the retrieved songs as the grounding context for the model."""
    lines = []
    for rank, (song, score, explanation) in enumerate(retrieved, start=1):
        lines.append(
            f"{rank}. \"{song['title']}\" by {song['artist']} "
            f"(score {score:.2f}/5.00)\n"
            f"   genre={song['genre']} mood={song['mood']} "
            f"energy={song['energy']:.2f} tempo={song['tempo_bpm']} "
            f"valence={song['valence']:.2f} "
            f"danceability={song['danceability']:.2f} "
            f"acousticness={song['acousticness']:.2f}\n"
            f"   matched because: {explanation}"
        )
    return "\n".join(lines)


def build_prompt(prefs, retrieved, issues=None) -> str:
    """Build the user turn. `issues` present => this is a repair attempt."""
    parts = [
        "Listener profile:",
        f"- favorite genre: {prefs['genre']}",
        f"- favorite mood: {prefs['mood']}",
        f"- target energy: {prefs['energy']:.2f}",
        f"- prefers acoustic: {'yes' if prefs['likes_acoustic'] else 'no'}",
        "",
        f"Retrieved songs from the catalog ({len(retrieved)} of them). These are "
        "your only musical context, and the only titles you may cite:",
        format_retrieved(retrieved),
    ]
    if issues:
        parts += [
            "",
            "Your previous attempt failed these checks. Fix every one of them "
            "and return the corrected song:",
            *(f"- {issue}" for issue in issues),
        ]
    return "\n".join(parts)


# --- Step 2: the model call ------------------------------------------------


class GeminiSongWriter:
    """Calls Gemini with the retrieved context and returns a raw song dict."""

    def __init__(self, api_key=None, model=MODEL, max_retries=3):
        # Imported here so tests run without the SDK loaded.
        import httpx
        from google import genai
        from google.genai import errors, types

        self._errors = errors
        self._httpx = httpx
        self._types = types
        key = api_key or os.environ.get("GEMINI_API_KEY")
        if not key:
            raise GenerationError(
                "No API key. Set GEMINI_API_KEY, or paste a key in the app "
                "sidebar. See the README setup steps."
            )
        # The SDK retries connection errors, 429 and 5xx with backoff itself.
        self.client = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=max_retries)
            ),
        )
        self.model = model

    def __call__(self, prefs, retrieved, issues=None) -> dict:
        errors, types = self._errors, self._types
        prompt = build_prompt(prefs, retrieved, issues)
        logger.info("calling %s (prompt chars=%d, repair=%s)",
                    self.model, len(prompt), bool(issues))
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    max_output_tokens=MAX_TOKENS,
                    response_mime_type="application/json",
                    response_schema=RESPONSE_SCHEMA,
                    thinking_config=types.ThinkingConfig(
                        thinking_budget=THINKING_BUDGET
                    ),
                ),
            )
        except errors.ClientError as exc:
            if exc.code in (401, 403):
                raise GenerationError(f"API key rejected: {exc}") from exc
            if exc.code == 404:
                raise GenerationError(f"Unknown model '{self.model}': {exc}") from exc
            if exc.code == 429:
                raise GenerationError(f"Rate limited, try again shortly: {exc}") from exc
            raise GenerationError(f"API error {exc.code}: {exc}") from exc
        except errors.ServerError as exc:
            raise GenerationError(f"API error {exc.code}: {exc}") from exc
        except self._httpx.RequestError as exc:
            raise GenerationError(f"Could not reach the API: {exc}") from exc

        # Guardrail: never read the text before checking why it stopped.
        if not response.candidates:
            blocked = getattr(response.prompt_feedback, "block_reason", None)
            raise GenerationError(f"The model returned nothing (blocked: {blocked}).")
        candidate = response.candidates[0]
        finish = getattr(candidate.finish_reason, "name", str(candidate.finish_reason))
        if finish in REFUSAL_REASONS:
            raise GenerationError(f"The model declined this request ({finish}).")
        if finish == "MAX_TOKENS":
            raise GenerationError("Response hit the token cap before finishing.")

        usage = response.usage_metadata
        logger.info("usage in=%s out=%s finish=%s",
                    usage.prompt_token_count, usage.candidates_token_count, finish)
        try:
            return json.loads(response.text or "")
        except json.JSONDecodeError as exc:
            raise GenerationError(f"Model returned unparseable JSON: {exc}") from exc


class StubSongWriter:
    """Offline writer: deterministic, no API key. Used by tests and --offline.

    `flaws` injects specific validation failures so the repair loop can be
    tested without the network. It honours the issue list on a repair attempt,
    which is what makes the loop observable.
    """

    def __init__(self, flaws=()):
        self.flaws = set(flaws)
        self.calls = 0

    def __call__(self, prefs, retrieved, issues=None) -> dict:
        self.calls += 1
        titles = [song["title"] for song, _score, _why in retrieved]
        acoustic = 0.80 if prefs["likes_acoustic"] else 0.20
        song = {
            "title": f"Offline Draft {self.calls}",
            "artist": "Stub Ensemble",
            "genre": prefs["genre"],
            "mood": prefs["mood"],
            "energy": round(float(prefs["energy"]), 2),
            "tempo_bpm": int(60 + prefs["energy"] * 100),
            "valence": 0.55,
            "danceability": 0.60,
            "acousticness": acoustic,
            "lyrics": "\n".join(f"stub line {n}" for n in range(1, 5)),
            "influences": titles[:2],
            "reasoning": "Deterministic offline stand-in for the model.",
        }
        # First call only: inject the requested flaws so repair has work to do.
        if issues is None:
            if "bad_energy" in self.flaws:
                song["energy"] = 0.01 if prefs["energy"] > 0.5 else 0.99
            if "hallucinated_influence" in self.flaws:
                song["influences"] = ["A Song That Does Not Exist"]
            if "bad_genre" in self.flaws:
                song["genre"] = "polka-metal-fusion"
        return song


# --- Step 3: the evaluator ------------------------------------------------

# (name, weight, is_hard). Hard checks must pass for a song to be accepted.
CHECKS = [
    ("types", 3, True),
    ("ranges", 2, True),
    ("grounded_influences", 3, True),
    ("original_title", 1, False),
    ("genre_match", 2, False),
    ("mood_match", 2, False),
    ("energy_match", 2, False),
    ("acoustic_match", 1, False),
    ("lyrics_shape", 1, False),
]

NUMERIC_01 = ("energy", "valence", "danceability", "acousticness")


def evaluate_song(song, prefs, retrieved):
    """Score a generated song. Returns (confidence, issues, failed_hard).

    confidence is the fraction of check weight that passed, 0.0-1.0.
    """
    retrieved_titles = {s["title"] for s, _score, _why in retrieved}
    passed, issues = set(), []

    def fail(check, message):
        issues.append(message)

    # types
    missing = [f for f in SONG_SCHEMA["required"] if f not in song]
    if missing:
        fail("types", f"missing fields: {', '.join(missing)}")
    else:
        passed.add("types")

    # ranges
    bad = [f"{f}={song.get(f)}" for f in NUMERIC_01
           if not isinstance(song.get(f), (int, float))
           or not 0.0 <= float(song[f]) <= 1.0]
    tempo = song.get("tempo_bpm")
    if not isinstance(tempo, int) or not 40 <= tempo <= 220:
        bad.append(f"tempo_bpm={tempo}")
    if bad:
        fail("ranges", f"values out of range: {', '.join(bad)}")
    else:
        passed.add("ranges")

    # grounded_influences -- the anti-hallucination check
    influences = song.get("influences") or []
    invented = [t for t in influences if t not in retrieved_titles]
    if not influences:
        fail("grounded_influences", "influences is empty; cite retrieved songs")
    elif invented:
        fail("grounded_influences",
             f"these influences are not in the retrieved songs: "
             f"{', '.join(invented)}")
    else:
        passed.add("grounded_influences")

    # original_title
    if song.get("title") in retrieved_titles:
        fail("original_title", f"title '{song['title']}' copies a catalog song")
    else:
        passed.add("original_title")

    # genre / mood
    if song.get("genre") != prefs["genre"]:
        fail("genre_match",
             f"genre '{song.get('genre')}' != requested '{prefs['genre']}'")
    else:
        passed.add("genre_match")
    if song.get("mood") != prefs["mood"]:
        fail("mood_match",
             f"mood '{song.get('mood')}' != requested '{prefs['mood']}'")
    else:
        passed.add("mood_match")

    # energy
    if "energy" in passed or isinstance(song.get("energy"), (int, float)):
        gap = abs(float(song.get("energy", 0)) - float(prefs["energy"]))
        if gap > ENERGY_TOLERANCE:
            fail("energy_match",
                 f"energy {song.get('energy')} is {gap:.2f} from target "
                 f"{prefs['energy']:.2f} (max {ENERGY_TOLERANCE})")
        else:
            passed.add("energy_match")

    # acousticness agrees with the stated preference
    acousticness = song.get("acousticness")
    if isinstance(acousticness, (int, float)):
        is_acoustic = float(acousticness) > 0.5
        if is_acoustic == bool(prefs["likes_acoustic"]):
            passed.add("acoustic_match")
        else:
            fail("acoustic_match",
                 f"acousticness {acousticness} contradicts likes_acoustic="
                 f"{prefs['likes_acoustic']}")

    # lyrics shape
    line_count = len([ln for ln in str(song.get("lyrics", "")).splitlines()
                      if ln.strip()])
    if 4 <= line_count <= 8:
        passed.add("lyrics_shape")
    else:
        fail("lyrics_shape", f"lyrics have {line_count} lines, need 4-8")

    total = sum(weight for _name, weight, _hard in CHECKS)
    earned = sum(weight for name, weight, _hard in CHECKS if name in passed)
    failed_hard = [name for name, _w, hard in CHECKS
                   if hard and name not in passed]
    return earned / total, issues, failed_hard


# --- Step 4: the loop ------------------------------------------------------


def generate_song(prefs, songs, writer, k=5, max_attempts=MAX_ATTEMPTS):
    """Run retrieve -> generate -> validate -> repair.

    Returns a dict with the song, the retrieved context, every attempt's
    confidence and issues, and the generated song's own recommender score.
    """
    try:
        from recommender import recommend_songs
    except ModuleNotFoundError:
        from src.recommender import recommend_songs

    retrieved = recommend_songs(prefs, songs, k=k)
    logger.info("retrieved %d songs for %s/%s/%.2f", len(retrieved),
                prefs["genre"], prefs["mood"], prefs["energy"])

    attempts, issues, song, confidence, failed_hard = [], None, None, 0.0, []
    for attempt in range(1, max_attempts + 1):
        song = writer(prefs, retrieved, issues)
        confidence, issues, failed_hard = evaluate_song(song, prefs, retrieved)
        accepted = confidence >= ACCEPT_THRESHOLD and not failed_hard
        attempts.append({
            "attempt": attempt,
            "confidence": round(confidence, 3),
            "issues": list(issues),
            "accepted": accepted,
        })
        logger.info("attempt %d confidence=%.2f accepted=%s issues=%d",
                    attempt, confidence, accepted, len(issues))
        for issue in issues:
            logger.warning("attempt %d issue: %s", attempt, issue)
        if accepted:
            break

    # Score the generated song with the same scorer used for retrieval, so it
    # can be ranked against the real catalog.
    generated_score, _reasons = score_song(prefs, song)
    best_retrieved = retrieved[0][1] if retrieved else 0.0
    logger.info("generated song scores %.2f vs best retrieved %.2f",
                generated_score, best_retrieved)

    return {
        "song": song,
        "retrieved": retrieved,
        "attempts": attempts,
        "confidence": round(confidence, 3),
        "issues": list(issues),
        "accepted": bool(confidence >= ACCEPT_THRESHOLD and not failed_hard),
        "generated_score": generated_score,
        "best_retrieved_score": best_retrieved,
    }
