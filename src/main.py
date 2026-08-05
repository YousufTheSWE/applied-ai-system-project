"""
Command line runner for the Music Recommender Simulation.

Runs the recommender against several user profiles so we can stress-test the
scoring logic, including deliberately "adversarial" profiles with conflicting
or unknown preferences.
"""

# Works both as `python -m src.main` (package import) and `python src/main.py`.
try:
    from src.recommender import load_songs, recommend_songs
except ModuleNotFoundError:
    from recommender import load_songs, recommend_songs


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


def print_recommendations(name, prefs, songs, k=5):
    """Score and print the top-k recommendations for one named profile."""
    recommendations = recommend_songs(prefs, songs, k=k)
    print("=" * 64)
    print(f"Profile: {name}")
    print(f"  prefs: {prefs}")
    print("-" * 64)
    for rank, (song, score, explanation) in enumerate(recommendations, start=1):
        print(f"{rank}. {song['title']} - {song['artist']}  (Score: {score:.2f})")
        print(f"   Because: {explanation}")
    print()


def main() -> None:
    songs = load_songs("data/songs.csv")
    for name, prefs in PROFILES.items():
        print_recommendations(name, prefs, songs, k=5)


if __name__ == "__main__":
    main()
