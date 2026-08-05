import csv
from typing import List, Dict, Tuple
from dataclasses import dataclass, asdict

# --- Algorithm Recipe weights (see README > How The System Works) ---
GENRE_WEIGHT = 2.0     # points for an exact genre match
MOOD_WEIGHT = 1.0      # points for an exact mood match
ENERGY_WEIGHT = 1.5    # max points for a perfect energy match, scaled by closeness
ACOUSTIC_WEIGHT = 0.5  # points when acoustic-ness agrees with the user's preference

# Columns in songs.csv that must become numbers so we can do math on them.
NUMERIC_FIELDS = {
    "energy": float,
    "valence": float,
    "danceability": float,
    "acousticness": float,
    "tempo_bpm": int,
}


@dataclass
class Song:
    """A single song and its audio/metadata attributes."""
    id: int
    title: str
    artist: str
    genre: str
    mood: str
    energy: float
    tempo_bpm: float
    valence: float
    danceability: float
    acousticness: float


@dataclass
class UserProfile:
    """A user's taste preferences used to score songs."""
    favorite_genre: str
    favorite_mood: str
    target_energy: float
    likes_acoustic: bool


class Recommender:
    """Ranks Song objects for a UserProfile using the shared scoring recipe."""

    def __init__(self, songs: List[Song]):
        self.songs = songs

    def _prefs(self, user: UserProfile) -> Dict:
        """Translate a UserProfile into the prefs dict score_song expects."""
        return {
            "genre": user.favorite_genre,
            "mood": user.favorite_mood,
            "energy": user.target_energy,
            "likes_acoustic": user.likes_acoustic,
        }

    def recommend(self, user: UserProfile, k: int = 5) -> List[Song]:
        """Return the top-k Songs, highest score first."""
        prefs = self._prefs(user)
        ranked = sorted(
            self.songs,
            key=lambda song: score_song(prefs, asdict(song))[0],
            reverse=True,
        )
        return ranked[:k]

    def explain_recommendation(self, user: UserProfile, song: Song) -> str:
        """Return a human-readable reason string for why a song was scored."""
        score, reasons = score_song(self._prefs(user), asdict(song))
        detail = "; ".join(reasons) if reasons else "no strong matches"
        return f"{song.title}: {detail} (score {score:.2f})"


def load_songs(csv_path: str) -> List[Dict]:
    """Load songs.csv into a list of dicts, converting numeric columns to numbers."""
    songs: List[Dict] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["id"] = int(row["id"])
            for field, cast in NUMERIC_FIELDS.items():
                row[field] = cast(row[field])
            songs.append(row)
    print(f"Loaded songs: {len(songs)}")
    return songs


def score_song(user_prefs: Dict, song: Dict) -> Tuple[float, List[str]]:
    """Score one song against user_prefs, returning (score, list-of-reasons)."""
    score = 0.0
    reasons: List[str] = []

    # +2.0 for a genre match
    if user_prefs.get("genre") and user_prefs["genre"] == song.get("genre"):
        score += GENRE_WEIGHT
        reasons.append(f"genre match ({song['genre']}) +{GENRE_WEIGHT:.1f}")

    # +1.0 for a mood match
    if user_prefs.get("mood") and user_prefs["mood"] == song.get("mood"):
        score += MOOD_WEIGHT
        reasons.append(f"mood match ({song['mood']}) +{MOOD_WEIGHT:.1f}")

    # up to +1.5 based on how close energy is to the target
    if user_prefs.get("energy") is not None and song.get("energy") is not None:
        closeness = 1.0 - abs(float(song["energy"]) - float(user_prefs["energy"]))
        points = ENERGY_WEIGHT * closeness
        score += points
        reasons.append(
            f"energy {float(song['energy']):.2f} near target "
            f"{float(user_prefs['energy']):.2f} +{points:.2f}"
        )

    # +0.5 when acoustic-ness agrees with the user's stated preference
    if "likes_acoustic" in user_prefs and song.get("acousticness") is not None:
        is_acoustic = float(song["acousticness"]) > 0.5
        if is_acoustic == bool(user_prefs["likes_acoustic"]):
            score += ACOUSTIC_WEIGHT
            label = "acoustic" if is_acoustic else "non-acoustic"
            reasons.append(f"{label} preference +{ACOUSTIC_WEIGHT:.1f}")

    return score, reasons


def recommend_songs(
    user_prefs: Dict, songs: List[Dict], k: int = 5
) -> List[Tuple[Dict, float, str]]:
    """Score every song, then return the top-k as (song, score, explanation) tuples."""
    scored: List[Tuple[Dict, float, str]] = []
    for song in songs:
        score, reasons = score_song(user_prefs, song)
        explanation = "; ".join(reasons) if reasons else "no strong matches"
        scored.append((song, score, explanation))
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:k]
