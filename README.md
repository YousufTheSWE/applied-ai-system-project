# 🎵 Music Recommender Simulation

## Project Summary

In this project you will build and explain a small music recommender system.

Your goal is to:

- Represent songs and a user "taste profile" as data
- Design a scoring rule that turns that data into recommendations
- Evaluate what your system gets right and wrong
- Reflect on how this mirrors real world AI recommenders

Replace this paragraph with your own summary of what your version does.

---

## How The System Works

Explain your design in plain language.

Some prompts to answer:

- What features does each `Song` use in your system
  - Each Song stores genre, mood, energy, tempo_bpm, valence, danceability, and acousticness (plus id/title/artist for identity). The recommender leans on genre, mood, energy, and acousticness.
- What information does your `UserProfile` store
  - It stores favorite_genre, favorite_mood, target_energy (the energy level they're after), and likes_acoustic (a boolean preference for acoustic vs. produced sound).
- How does your `Recommender` compute a score for each song
  - It compares each song to the user profile and adds up weighted points: a bonus for matching favorite_genre, a bonus for matching favorite_mood, points for how close the song's energy is to target_energy (closer = higher), and a bonus when acousticness agrees with likes_acoustic. The total is the song's score, and explain_recommendation reports which of these matched.
- How do you choose which songs to recommend
  - Every song is scored, the list is sorted by score (highest first), and the top k are returned (default 5).

You can include a simple diagram or bullet list if helpful.

---

## Getting Started

### Setup

1. Create a virtual environment (optional but recommended):

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Mac or Linux
   .venv\Scripts\activate         # Windows

2. Install dependencies

```bash
pip install -r requirements.txt
```

3. Run the app:

```bash
streamlit run src/main.py
```

Then open the Local URL it prints (usually http://localhost:8501). Pick a taste
profile in the sidebar, or choose **Custom…** and set genre, mood, energy, and
the acoustic preference yourself.

### Running Tests

Run the starter tests with:

```bash
pytest
```

You can add more tests in `tests/test_recommender.py`.

---

## Sample Recommendation Output

Output from `python -m src.main` using the default `pop / happy / 0.8` profile:

```
Loaded songs: 18

User profile: genre=pop, mood=happy, energy=0.8

Top recommendations:

1. Sunrise City - Neon Echo  (Score: 4.47)
   Because: genre match (pop) +2.0; mood match (happy) +1.0; energy 0.82 near target 0.80 +1.47

2. Gym Hero - Max Pulse  (Score: 3.30)
   Because: genre match (pop) +2.0; energy 0.93 near target 0.80 +1.30

3. Rooftop Lights - Indigo Parade  (Score: 2.44)
   Because: mood match (happy) +1.0; energy 0.76 near target 0.80 +1.44

4. Concrete Kingdom - Vertex Flow  (Score: 1.43)
   Because: energy 0.85 near target 0.80 +1.43

5. Night Drive Loop - Neon Echo  (Score: 1.42)
   Because: energy 0.75 near target 0.80 +1.42
```

**Screenshot or video** *(optional)*: <!-- Insert a screenshot or demo video link here -->

---

## Experiments You Tried

**Weight shift: doubled energy (1.5 → 3.0), halved genre (2.0 → 1.0).**

I ran this on the Deep Intense Rock profile. The results changed a lot.

- Before: genre kept rock songs on top. Storm Runner won by a clear gap.
- After: energy took over. High-energy songs from other genres crowded the top.
  Hip-hop, EDM, and metal tracks (Concrete Kingdom, Neon Overdrive, Iron
  Verdict) all beat the genre feel.
- Storm Runner still ranked first. But the gap to the fillers shrank a lot.

The change made the list more *diverse*, not more *accurate*. Genre is what
keeps recommendations feeling like the user's taste. I reverted the weights.

I also tested five different user profiles (see the model card Evaluation
section). Opposite profiles like Pop and Lofi shared almost no songs. Profiles
with the same energy shared many.

---

## Limitations and Risks

Summarize some limitations of your recommender.

Based on a small dataset + it assumes classification of songs is correct.

---

## Reflection

Read and complete `model_card.md`:

[**Model Card**](model_card.md)

**What I learned.** A recommender turns data into a prediction with simple math.
It gives each song points for matching the user. Then it sorts by points. There
is no magic. But the top songs still feel like a real recommendation. That
surprised me.

**Where bias shows up.** Bias comes from the data and the weights. My catalog
has three lofi songs but only one metal song. So a lofi fan gets great picks and
a metal fan does not. The weights also matter. A high genre weight can trap a
user in one style. This is a filter bubble. Real apps have the same problem, but
much bigger.



