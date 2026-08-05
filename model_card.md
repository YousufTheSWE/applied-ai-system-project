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

---

# Part 2 — VibeMatch 2.0: The RAG Song Generator

Everything above describes VibeMatch 1.0, the rule-based recommender. VibeMatch
2.0 keeps that scorer as its **retriever** and adds a generative feature: Claude
Opus 5 writes a brand new song grounded in the retrieved catalog songs, and a
deterministic validator scores and repairs the result. The sections below are the
responsible-AI reflection for that feature.

## 10. Limitations and Biases in the AI System

**The retriever's bias is now the generator's bias, amplified.** In 1.0 a thin
catalog meant a metal fan got a mediocre *list*. In 2.0 that same list becomes
the model's entire creative context. My catalog has 3 lofi songs and 1 metal
song, so a lofi fan's generated song is grounded in three genuine matches while a
metal fan's is grounded in one real match plus four near-misses that happen to
share an energy level. The lofi fan gets a better *invented* song than the metal
fan, and nothing in the output signals that difference. The bias didn't just
carry forward — retrieval made it compound, because a weak retrieved set produces
a weakly-grounded generation.

**Validation measures fit, not quality.** All 9 checks can pass on a song with
clichéd lyrics and a generic title. My confidence score says "this matches the
requested profile and cites real influences." It does not say "this is good." I
think this is the most honest thing I can say about the number, and it's the
easiest thing about the project to over-claim.

**The model brings its own biases about genre.** When I ask for a "metal" song
the model draws on whatever metal it learned from its training data, which skews
toward the popular and Anglophone. My catalog can't correct that, because my
catalog is 18 songs written by me. So the generated song reflects the model's
idea of a genre far more than my data does — and my grounding check can't detect
that, since it only verifies *which songs* were cited, not whether the output
actually resembles them.

**Contradictory profiles resolve arbitrarily.** For the "calm metalhead"
(metal + peaceful + low energy) the model has to pick which signal wins. In my
testing it usually honored mood over genre, but nothing in my design *decides*
that, so the behavior is inconsistent between runs.

**English-only, text-only, no audio.** The system produces text describing a
song. `tempo_bpm` and `valence` are plausible-sounding numbers the model made
up, not measurements of anything.

## 11. Could This Be Misused, and How Would I Prevent It?

**Passing generated songs off as real music.** The clearest misuse is someone
taking the output — a title, an artist name, a lyric excerpt — and presenting it
as a real song or a real artist. The invented artist names are the risky part:
"Stub Ensemble" is obviously fake, but a model-generated name could collide with
a real band. *Prevention:* the app labels the output as generated, and I'd add a
persistent "AI-generated, not a real recording" tag on the song card and in any
export, plus a check against the catalog's artist names.

**Style-copying a specific artist.** Right now influences are limited to my own
18 fictional songs. If I loaded a real catalog, the same prompt would become "write
a song in the style of [real artist]," which is a genuine rights problem.
*Prevention:* keep influences at the genre and audio-feature level rather than
naming artists in the prompt, and never let a real artist's name into the
influence list.

**Lyrics content.** Users control genre and mood, so someone could try to steer
the lyrics somewhere harmful. *Prevention:* the profile inputs are dropdowns
constrained to the catalog's own values, not free text, which is a real
limitation on what can be requested. I also handle `stop_reason == "refusal"`
explicitly, so if Claude's own safety classifiers decline a request the app
reports it plainly instead of crashing or retrying around it.

**Cost abuse.** Each generation is a paid API call. An unbounded repair loop, or
a public deployment with my key in it, is a money leak. *Prevention:* attempts
are hard-capped at 3, and the key is read from the environment or entered per
session and never logged or committed.

## 12. What Surprised Me While Testing Reliability

**I built fake RAG without noticing.** My first version retrieved the top-5 and
then also included the whole catalog in the prompt "for context." Every check
passed. The grounding test could never fail, because every title the model could
cite was in the prompt. I only caught it when I tried to write a test that
*should* fail — a song citing a song outside the retrieved set — and couldn't
make it fail. That was the most useful hour of the project: the feature looked
finished and was doing nothing. Now I think a feature I can't write a failing
test for is a feature I haven't built.

**A boolean validator made the repair loop useless.** My first evaluator returned
pass/fail. The retry did nothing, because "you failed" gives the model nothing to
act on. Switching to specific messages — `energy 0.99 is 0.64 from target 0.35
(max 0.15)` — made the second attempt succeed almost every time. I expected the
repair loop's value to come from *retrying*; it actually comes from the quality
of the error message.

**Structured outputs removed a bug class I assumed I'd have to fight.** I had
planned regex extraction and a retry-on-bad-JSON loop. With a JSON schema
enforced by the API I never wrote either. But the schema can't express numeric
bounds, so `energy: 1.7` is schema-valid — the API guarantees *shape* and my code
still has to check *meaning*. That split was not obvious to me beforehand.

**The generated song beats the real catalog, and that's not impressive.** It
scores 5.00 while the best real song scores 4.88 — because the model is choosing
the exact feature values the scorer rewards. It's optimizing the metric, not
writing a better song. Seeing a system trivially max out my own evaluation metric
taught me more about metric design than the metric taught me about the songs.

## 13. My Collaboration With AI on This Project

I used Claude Code as a pair programmer for the whole extension: designing the
pipeline, writing `src/generator.py`, and setting up the tests.

**A helpful suggestion.** I was going to validate the generated song by checking
the fields matched the profile. Claude suggested adding a *grounding* check —
requiring the model to name which retrieved songs influenced it, then verifying
every cited title actually exists in the retrieved set. This turned out to be the
most valuable check in the system: it's a fully automated hallucination test,
it's cheap, and it tests the one property that makes RAG different from plain
generation. It also directly caused me to find my fake-RAG bug, because writing
the test for it is what exposed that the check could never fire. I would not have
thought of tying validation back to the retrieval step.

**A flawed suggestion.** Early on, an AI suggestion had me set `temperature=1.0`
on the API call to make the songs more creative. That's wrong for two separate
reasons, and I only caught the first one by reading the current API docs:
`temperature` was **removed** on Claude Opus 5 and sending it returns a 400
error, so the call would have failed outright. The deeper problem is that it was
the wrong instinct anyway — variety in this system should come from the retrieved
context changing with the profile, not from a sampling knob. Reaching for a
temperature dial would have hidden the fact that my retrieval wasn't influencing
the output. It's a good reminder that AI suggestions reflect how an API used to
work, and that a plausible-sounding parameter is still worth verifying against
current documentation.

I also verified rather than trusted throughout: I ran the validator by hand
against a deliberately broken song to confirm the confidence math, checked that
the retrieved titles really do appear in the built prompt, and confirmed all 12
tests pass with no API key so nothing silently depended on the network.
