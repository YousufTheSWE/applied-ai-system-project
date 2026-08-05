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
except ModuleNotFoundError:
    from src.recommender import (
        ACOUSTIC_WEIGHT,
        ENERGY_WEIGHT,
        GENRE_WEIGHT,
        MOOD_WEIGHT,
        load_songs,
        recommend_songs,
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


if __name__ == "__main__":
    main()
