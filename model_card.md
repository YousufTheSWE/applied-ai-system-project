# 🎧 Model Card: Music Recommender Simulation

## 1. Model Name

**VibeMatch 1.0**

It matches songs to a user's "vibe." The name says what it does.

---

## 2. Intended Use

**Goal.** VibeMatch suggests songs a user might like. It looks at a user's
taste. Then it ranks a small song list. It returns the top matches.

**Who it is for.** This is a classroom project. It is for learning. It is not
for real users or a real app.

**What it assumes.** It assumes the user has one favorite genre and one favorite
mood. It assumes the song data is correct.

**Intended use.** Learning how a recommender turns data into a score. Testing
how weights change the results.

**Not intended use.** Do not use it for real music apps. Do not use it to judge
songs or artists. The catalog is tiny. The scores are simple.

---

## 3. How the Model Works

Think of it like a judge. It gives each song points. The song with the most
points wins.

The user tells us four things. A favorite genre. A favorite mood. A target
energy level. And if they like acoustic songs.

Then the model checks every song. It adds points like this:

- Same genre as the user? Add 2 points.
- Same mood as the user? Add 1 point.
- Energy close to the user's target? Add up to 1.5 points. Closer is more.
- Acoustic taste matches? Add half a point.

It adds up the points for each song. Then it sorts the songs from high to low.
The top songs are the recommendations. It also lists the reasons for each score.

I built this scoring from the starter code, which just returned the first few
songs with no scoring at all.

---

## 4. Data

The data is one CSV file with 18 songs. The starter file had 10. I added 8 more.

Each song has these features:

- id, title, artist
- genre and mood (words)
- energy, valence, danceability, acousticness (numbers from 0 to 1)
- tempo_bpm (the speed)

The genres include pop, lofi, rock, jazz, ambient, synthwave, and indie pop. My
new songs added hip-hop, classical, EDM, country, reggae, metal, R&B, and folk.

The data has limits. It is very small. Some genres have only one song. It has no
lyrics and no language. So a lot of real musical taste is missing.

---

## 5. Strengths

It works well for clear, common tastes. A pop fan and a lofi fan both get good
lists. The songs feel like their vibe.

It captures energy well. Calm users get calm songs. Hyped users get loud songs.
This matched my intuition every time.

Every result comes with reasons. The user can see why a song was picked. This
makes it easy to trust and easy to debug.

It also fails safely. When the genre is unknown, it still returns a sane list
from mood and energy. It bends instead of breaking.

---

## 6. Limitations and Bias

The biggest weakness is a **filter bubble for niche genres**. The catalog has 3
lofi songs. But it has only one metal song, one jazz song, and one classical
song. A genre match is worth a flat +2.0. So a lofi or pop fan gets many real
matches and good variety. A metal fan gets just one. The rest of their list is
random songs with a similar energy. I saw this in the "calm metalhead" test. A
folk song beat the only metal song. Three weak signals outvoted the one strong
genre bonus.

There is a second, smaller bias in the **energy score**. The formula is
`1.5 × (1 − gap)`. This is unfair to a mid-energy user. Every song is within 0.5
of a 0.5 target. So energy barely separates their results. A user at 0.1 or 0.9
gets much sharper results.

The system also ignores lyrics, language, tempo, and valence. And it only
rewards similarity. So it never gives a real surprise.

---

## 7. Evaluation

I tested five profiles. Three were normal. Two were adversarial.

The normal ones: High-Energy Pop, Chill Lofi, Deep Intense Rock.
The adversarial ones: a "calm metalhead" with clashing tastes, and a "k-pop fan"
whose genre is not in the catalog. Here is the top-5 for each.

**High-Energy Pop** — `pop / happy / 0.9 / non-acoustic`
```
1. Sunrise City - Neon Echo        (4.88)  genre+mood+energy+acoustic
2. Gym Hero - Max Pulse            (3.96)  genre+energy+acoustic
3. Rooftop Lights - Indigo Parade  (2.79)  mood+energy+acoustic
4. Storm Runner - Voltline         (1.98)  energy+acoustic
5. Concrete Kingdom - Vertex Flow  (1.92)  energy+acoustic
```

**Chill Lofi** — `lofi / chill / 0.35 / acoustic`
```
1. Library Rain - Paper Lanterns    (5.00)  genre+mood+energy+acoustic (perfect)
2. Midnight Coding - LoRoom         (4.89)  genre+mood+energy+acoustic
3. Focus Flow - LoRoom              (3.92)  genre+energy+acoustic
4. Spacewalk Thoughts - Orbit Bloom (2.90)  mood+energy+acoustic
5. Coffee Shop Stories - Slow Stereo(1.97)  energy+acoustic
```

**Deep Intense Rock** — `rock / intense / 0.9 / non-acoustic`
```
1. Storm Runner - Voltline          (4.98)  genre+mood+energy+acoustic
2. Gym Hero - Max Pulse             (2.96)  mood+energy+acoustic
3. Concrete Kingdom - Vertex Flow   (1.92)  energy+acoustic
4. Neon Overdrive - PulseGrid       (1.91)  energy+acoustic
5. Iron Verdict - Blacklight Siege  (1.88)  energy+acoustic
```

**Conflicting (calm metalhead)** — `metal / peaceful / 0.2 / acoustic`
```
1. Cabin Smoke - Willow & Pine      (2.85)  mood+energy+acoustic
2. Iron Verdict - Blacklight Siege  (2.33)  genre+energy   (the only metal song!)
3. Fading Portrait - Amara Lindqvist(1.94)  energy+acoustic
4. Spacewalk Thoughts - Orbit Bloom (1.88)  energy+acoustic
5. Library Rain - Paper Lanterns    (1.78)  energy+acoustic
```

**Unknown genre (k-pop fan)** — `k-pop / energetic / 0.8 / non-acoustic`
```
1. Concrete Kingdom - Vertex Flow   (2.92)  mood+energy+acoustic
2. Sunrise City - Neon Echo         (1.97)  energy+acoustic
3. Rooftop Lights - Indigo Parade   (1.94)  energy+acoustic
4. Night Drive Loop - Neon Echo     (1.92)  energy+acoustic
5. Storm Runner - Voltline          (1.83)  energy+acoustic
```

### What surprised me

The three normal profiles felt right. A full match scores near-perfect. Chill
Lofi's top song even hit 5.00. That matched my intuition.

The adversarial cases surprised me. For the calm metalhead, a folk song beat
the only metal song. Three weak signals overruled the one strong genre bonus.
The k-pop fan still got a sane list from mood and energy alone. The system bends
instead of breaking.

### Profile-pair comparisons

- **High-Energy Pop vs. Chill Lofi:** They are opposites. Pop picks loud,
  non-acoustic songs. Lofi picks quiet, acoustic songs. Almost nothing overlaps.
- **High-Energy Pop vs. Deep Intense Rock:** Both want high energy. So they
  share Gym Hero. But the +2.0 genre bonus swaps the #1 song. Energy sets the
  pool; genre picks the winner.
- **Deep Intense Rock vs. calm metalhead:** Both are heavy genres. But their
  lists barely overlap. The low energy target (0.2) flips the ranking. Energy
  matters more than genre.
- **Chill Lofi vs. calm metalhead:** Both want low energy and acoustic songs.
  So they share calm tracks. They asked for opposite genres, yet still overlap.
- **k-pop fan vs. High-Energy Pop:** Their top songs are almost the same. Both
  want high energy. But the k-pop scores are ~2 points lower. The genre bonus
  never fires.

---

## 8. Future Work

If I kept building this, I would try three things.

1. **Grow the data.** Add more songs so every genre has many options. This fixes
   the niche-genre filter bubble.
2. **Let users have mixed tastes.** Allow more than one favorite genre or mood.
   Real people like many styles.
3. **Add a little surprise.** Mix in one new or random song sometimes. This
   breaks the filter bubble and helps discovery.

I would also add more features to the score, like tempo and valence.

---

## 9. Personal Reflection

My biggest learning moment was the weight experiment. I doubled the energy
weight and halved the genre weight. The whole list changed. I saw that the
numbers *are* the taste. Small weight changes make big result changes.

AI tools helped me a lot. They helped me write the scoring code and the CSV
loader fast. But I had to double-check them. I checked the math on the energy
score by hand. I made sure the weights were reverted after the experiment. I
also confirmed the tests still passed.

The biggest surprise was how simple this is. There is no real "AI" here. It is
just points and sorting. But the output still *feels* like a real
recommendation. That changed how I see music apps. A lot of the "magic" is just
good features and smart weights.

If I extended this, I would add more songs and let users have mixed tastes. I
would also add a bit of randomness so it can surprise me.
