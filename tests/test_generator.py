"""Tests for the RAG song generator. No API key or network needed."""

from src.generator import (
    ACCEPT_THRESHOLD,
    StubSongWriter,
    build_prompt,
    evaluate_song,
    generate_song,
)
from src.recommender import load_songs, recommend_songs

PREFS = {"genre": "lofi", "mood": "chill", "energy": 0.35, "likes_acoustic": True}


def catalog():
    return load_songs("data/songs.csv")


def retrieved_for(prefs, k=5):
    return recommend_songs(prefs, catalog(), k=k)


def test_prompt_contains_retrieved_songs_and_profile():
    """The retrieved songs must actually reach the prompt (RAG is wired up)."""
    retrieved = retrieved_for(PREFS)
    prompt = build_prompt(PREFS, retrieved)

    assert "lofi" in prompt and "chill" in prompt
    for song, _score, _why in retrieved:
        assert song["title"] in prompt
        assert song["artist"] in prompt
    # Feature values and the match reason are part of the grounding context.
    assert "acousticness=" in prompt and "matched because:" in prompt


def test_repair_prompt_includes_the_failed_checks():
    retrieved = retrieved_for(PREFS)
    prompt = build_prompt(PREFS, retrieved, issues=["energy is too high"])
    assert "energy is too high" in prompt
    assert "previous attempt failed" in prompt


def test_clean_song_scores_full_confidence():
    retrieved = retrieved_for(PREFS)
    song = StubSongWriter()(PREFS, retrieved)
    confidence, issues, failed_hard = evaluate_song(song, PREFS, retrieved)

    assert confidence == 1.0
    assert issues == []
    assert failed_hard == []


def test_hallucinated_influence_is_a_hard_failure():
    """A cited title that is not in the retrieved set must fail hard."""
    retrieved = retrieved_for(PREFS)
    song = StubSongWriter()(PREFS, retrieved)
    song["influences"] = ["Song That Never Existed"]

    confidence, issues, failed_hard = evaluate_song(song, PREFS, retrieved)

    assert "grounded_influences" in failed_hard
    assert confidence < ACCEPT_THRESHOLD
    assert any("not in the retrieved songs" in issue for issue in issues)


def test_out_of_range_values_are_caught():
    retrieved = retrieved_for(PREFS)
    song = StubSongWriter()(PREFS, retrieved)
    song["energy"] = 1.7
    song["tempo_bpm"] = 5

    _confidence, issues, failed_hard = evaluate_song(song, PREFS, retrieved)

    assert "ranges" in failed_hard
    assert any("out of range" in issue for issue in issues)


def test_profile_mismatches_are_caught():
    retrieved = retrieved_for(PREFS)
    song = StubSongWriter()(PREFS, retrieved)
    song["genre"] = "polka"
    song["energy"] = 0.95          # target is 0.35
    song["acousticness"] = 0.05    # profile prefers acoustic

    confidence, issues, _failed_hard = evaluate_song(song, PREFS, retrieved)

    assert confidence < ACCEPT_THRESHOLD
    joined = " ".join(issues)
    assert "genre" in joined and "energy" in joined and "acousticness" in joined


def test_pipeline_accepts_a_clean_first_attempt():
    result = generate_song(PREFS, catalog(), StubSongWriter(), k=5)

    assert result["accepted"] is True
    assert len(result["attempts"]) == 1
    assert result["confidence"] == 1.0
    # The generated song is scored by the same recommender used for retrieval.
    assert result["generated_score"] > 0


def test_pipeline_repairs_a_flawed_first_attempt():
    """A flawed first draft must be detected and retried, then accepted."""
    writer = StubSongWriter(flaws=["hallucinated_influence", "bad_energy"])
    result = generate_song(PREFS, catalog(), writer, k=5)

    assert writer.calls == 2, "should have called the writer again to repair"
    assert result["attempts"][0]["accepted"] is False
    assert result["attempts"][0]["confidence"] < ACCEPT_THRESHOLD
    assert result["accepted"] is True
    assert result["confidence"] == 1.0


def test_pipeline_gives_up_after_max_attempts():
    """An unfixable writer must stop, not loop, and report its issues."""

    class BrokenWriter(StubSongWriter):
        def __call__(self, prefs, retrieved, issues=None):
            song = super().__call__(prefs, retrieved, issues=None)
            song["influences"] = ["Still Not A Real Song"]
            return song

    writer = BrokenWriter()
    result = generate_song(PREFS, catalog(), writer, k=5, max_attempts=3)

    assert writer.calls == 3
    assert result["accepted"] is False
    assert result["issues"], "should surface why it failed"


def test_unknown_genre_profile_still_produces_a_song():
    """Adversarial profile: genre absent from the catalog."""
    prefs = {"genre": "k-pop", "mood": "energetic", "energy": 0.8,
             "likes_acoustic": False}
    result = generate_song(prefs, catalog(), StubSongWriter(), k=5)

    assert result["accepted"] is True
    assert len(result["retrieved"]) == 5
