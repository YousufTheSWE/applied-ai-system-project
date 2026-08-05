"""
Music Recommender Simulation — Streamlit app.

Run it with:

    streamlit run src/main.py

Pick a taste profile (including the deliberately "adversarial" ones) and see
the ranked songs along with the reason behind each score.
"""

from pathlib import Path

import streamlit as st

# Under `streamlit run src/main.py` this script is `__main__` and `src/` is on
# sys.path, so the plain import works. The package import is the fallback.
try:
    from recommender import (
        ACOUSTIC_WEIGHT,
        ENERGY_WEIGHT,
        GENRE_WEIGHT,
        MOOD_WEIGHT,
        load_songs,
        recommend_songs,
    )
    from generator import (
        ClaudeSongWriter,
        GenerationError,
        StubSongWriter,
        configure_logging,
        generate_song,
    )
except ModuleNotFoundError:
    from src.recommender import (
        ACOUSTIC_WEIGHT,
        ENERGY_WEIGHT,
        GENRE_WEIGHT,
        MOOD_WEIGHT,
        load_songs,
        recommend_songs,
    )
    from src.generator import (
        ClaudeSongWriter,
        GenerationError,
        StubSongWriter,
        configure_logging,
        generate_song,
    )

# Resolve the catalog relative to this file so the app works from any cwd.
DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "songs.csv"

# The best a song can possibly score under the current weights.
MAX_SCORE = GENRE_WEIGHT + MOOD_WEIGHT + ENERGY_WEIGHT + ACOUSTIC_WEIGHT


# Three distinct "normal" profiles + two adversarial edge cases.
PROFILES = {
    "High-Energy Pop": {
        "genre": "pop", "mood": "happy", "energy": 0.9, "likes_acoustic": False,
    },
    "Chill Lofi": {
        "genre": "lofi", "mood": "chill", "energy": 0.35, "likes_acoustic": True,
    },
    "Deep Intense Rock": {
        "genre": "rock", "mood": "intense", "energy": 0.9, "likes_acoustic": False,
    },
    # Adversarial: contradictory preferences — a metal fan who wants calm,
    # low-energy, acoustic music. Genre and vibe pull in opposite directions.
    "Conflicting (calm metalhead)": {
        "genre": "metal", "mood": "peaceful", "energy": 0.2, "likes_acoustic": True,
    },
    # Adversarial: a genre that does not exist in the catalog, so the +2.0
    # genre bonus can never fire and ranking falls back to mood + energy.
    "Unknown genre (k-pop fan)": {
        "genre": "k-pop", "mood": "energetic", "energy": 0.8, "likes_acoustic": False,
    },
}

# Shown under the profile picker to explain why a profile is worth trying.
PROFILE_NOTES = {
    "Conflicting (calm metalhead)": (
        "Adversarial: genre and vibe disagree. The one metal track in the "
        "catalog is loud and non-acoustic, so calm folk songs beat it."
    ),
    "Unknown genre (k-pop fan)": (
        "Adversarial: `k-pop` is not in the catalog, so the genre bonus can "
        "never fire and ranking falls back to mood + energy."
    ),
}


@st.cache_data
def get_songs(csv_path: str):
    """Load and cache the catalog so we don't re-read the CSV on every rerun."""
    return load_songs(csv_path)


def choose_profile(songs) -> dict:
    """Render the sidebar controls and return the prefs dict to score with."""
    genres = sorted({song["genre"] for song in songs})
    moods = sorted({song["mood"] for song in songs})

    st.sidebar.header("Taste profile")
    choice = st.sidebar.selectbox("Start from a profile", list(PROFILES) + ["Custom…"])

    if choice == "Custom…":
        # Custom mode only offers values that exist in the catalog. To try an
        # unknown genre, pick the "Unknown genre (k-pop fan)" profile.
        base = {
            "genre": genres[0], "mood": moods[0],
            "energy": 0.5, "likes_acoustic": False,
        }
    else:
        base = PROFILES[choice]
        if choice in PROFILE_NOTES:
            st.sidebar.info(PROFILE_NOTES[choice])

    # A profile's genre/mood may be missing from the catalog (that is the point
    # of the adversarial cases), so fall back to a text input when it has no
    # matching option in the dropdown.
    if base["genre"] in genres:
        genre = st.sidebar.selectbox(
            "Favorite genre", genres, index=genres.index(base["genre"])
        )
    else:
        genre = st.sidebar.text_input("Favorite genre (not in catalog)", base["genre"])

    if base["mood"] in moods:
        mood = st.sidebar.selectbox(
            "Favorite mood", moods, index=moods.index(base["mood"])
        )
    else:
        mood = st.sidebar.text_input("Favorite mood (not in catalog)", base["mood"])

    energy = st.sidebar.slider("Target energy", 0.0, 1.0, float(base["energy"]), 0.01)
    likes_acoustic = st.sidebar.checkbox(
        "Prefers acoustic", value=bool(base["likes_acoustic"])
    )

    return {
        "genre": genre,
        "mood": mood,
        "energy": energy,
        "likes_acoustic": likes_acoustic,
    }


def main() -> None:
    """Render the whole page."""
    st.set_page_config(page_title="Music Recommender Simulation", page_icon="🎵")
    st.title("🎵 Music Recommender Simulation")
    st.caption(
        "Every song earns points for matching your profile, then the list is "
        "sorted by score. No magic — just weighted arithmetic."
    )

    if not DATA_PATH.exists():
        st.error(f"Catalog not found at `{DATA_PATH}`.")
        st.stop()

    songs = get_songs(str(DATA_PATH))
    prefs = choose_profile(songs)
    k = st.sidebar.slider("How many recommendations", 1, len(songs), 5)

    st.sidebar.divider()
    st.sidebar.markdown(
        f"**Scoring recipe**\n\n"
        f"- genre match `+{GENRE_WEIGHT:.1f}`\n"
        f"- mood match `+{MOOD_WEIGHT:.1f}`\n"
        f"- energy closeness up to `+{ENERGY_WEIGHT:.1f}`\n"
        f"- acoustic agreement `+{ACOUSTIC_WEIGHT:.1f}`\n\n"
        f"Maximum possible score: `{MAX_SCORE:.2f}`"
    )

    st.subheader("Your profile")
    st.write(
        f"genre = **{prefs['genre']}** · mood = **{prefs['mood']}** · "
        f"energy = **{prefs['energy']:.2f}** · "
        f"acoustic = **{'yes' if prefs['likes_acoustic'] else 'no'}**"
    )
    if prefs["genre"] not in {song["genre"] for song in songs}:
        st.warning(
            f"No song in the catalog has genre `{prefs['genre']}`, so the "
            f"+{GENRE_WEIGHT:.1f} genre bonus never fires."
        )

    st.subheader(f"Top {k} recommendations")
    for rank, (song, score, explanation) in enumerate(
        recommend_songs(prefs, songs, k=k), start=1
    ):
        with st.container(border=True):
            st.markdown(
                f"**{rank}. {song['title']}** — {song['artist']}  \n"
                f"Score **{score:.2f}** / {MAX_SCORE:.2f} · "
                f"`{song['genre']}` · `{song['mood']}` · "
                f"energy {song['energy']:.2f}"
            )
            st.caption(f"Because: {explanation}")

    with st.expander("Full ranking (every song, every score)"):
        st.dataframe(
            [
                {
                    "rank": rank,
                    "title": song["title"],
                    "artist": song["artist"],
                    "genre": song["genre"],
                    "mood": song["mood"],
                    "energy": song["energy"],
                    "score": round(score, 2),
                    "because": explanation,
                }
                for rank, (song, score, explanation) in enumerate(
                    recommend_songs(prefs, songs, k=len(songs)), start=1
                )
            ],
            hide_index=True,
        )

    render_generator(prefs, songs, k)


def render_generator(prefs, songs, k) -> None:
    """The AI feature: write a new song grounded in the retrieved ones."""
    st.divider()
    st.subheader("✨ Write a new song for this profile")
    st.caption(
        "The top-k songs above are retrieved and handed to Claude as its only "
        "musical context (RAG). The result is then validated against your "
        "profile and the catalog, and revised if it fails a check."
    )

    st.sidebar.divider()
    st.sidebar.subheader("Song generator")
    offline = st.sidebar.checkbox(
        "Offline mode (no API key)",
        value=False,
        help="Use the deterministic stub writer instead of calling Claude.",
    )
    api_key = st.sidebar.text_input(
        "ANTHROPIC_API_KEY", type="password",
        help="Leave blank to use the ANTHROPIC_API_KEY environment variable. "
             "The key is never logged.",
        disabled=offline,
    )

    if not st.button("Generate a song", type="primary"):
        return

    try:
        writer = StubSongWriter() if offline else ClaudeSongWriter(
            api_key=api_key or None
        )
        with st.spinner("Retrieving, writing, and validating…"):
            result = generate_song(prefs, songs, writer, k=k)
    except GenerationError as exc:
        st.error(str(exc))
        return

    song = result["song"]
    if result["accepted"]:
        st.success(f"Passed validation — confidence {result['confidence']:.0%}")
    else:
        st.warning(
            f"Best effort after {len(result['attempts'])} attempts — "
            f"confidence {result['confidence']:.0%}. Remaining issues below."
        )

    st.markdown(
        f"### {song['title']}\n"
        f"**{song['artist']}** · `{song['genre']}` · `{song['mood']}` · "
        f"energy {song['energy']:.2f} · {song['tempo_bpm']} bpm · "
        f"acousticness {song['acousticness']:.2f}"
    )
    st.text(song["lyrics"])
    st.caption(f"Why: {song['reasoning']}")
    st.caption(f"Grounded in: {', '.join(song['influences'])}")

    st.markdown(
        f"Scored by the same recommender that did the retrieval: "
        f"**{result['generated_score']:.2f} / {MAX_SCORE:.2f}** "
        f"(best real song for this profile: "
        f"{result['best_retrieved_score']:.2f})"
    )

    with st.expander("Validation trace (every attempt)"):
        for record in result["attempts"]:
            st.markdown(
                f"**Attempt {record['attempt']}** — confidence "
                f"{record['confidence']:.0%}, "
                f"{'accepted' if record['accepted'] else 'rejected'}"
            )
            for issue in record["issues"]:
                st.markdown(f"- {issue}")
            if not record["issues"]:
                st.markdown("- no issues")


if __name__ == "__main__":
    configure_logging()
    main()
