# Creator Voice: rewrites with and without the voice (M10)

Measured 2026-12-12 on 4 synthetic personas and 20 draft hooks (20 usable), template rewrites (no language model: this checks the plumbing, not writing). Ranked by the served text scorer: yes. Rewrite sources seen: template.

Difference is voice minus no voice, paired by hook, with a bootstrap 95% CI. Signature rate should go up; the two gaps should go down.

| Rewrites | Measure | No voice | With voice | Difference [95% CI] |
|---|---|---|---|---|
| Top ranked | Uses a signature phrase | 0.0% | 0.0% | +0.0 pts [+0.0, +0.0] |
| Top ranked | Hindi mix gap | 28.1% | 16.7% | -11.4 pts [-16.5, -6.5] |
| Top ranked | Length gap (words) | 7.4 | 7.1 | -0.3 [-0.7, -0.0] |
| All five | Uses a signature phrase | 0.0% | 20.0% | +20.0 pts [+20.0, +20.0] |
| All five | Hindi mix gap | 28.1% | 16.5% | -11.6 pts [-16.5, -6.9] |
| All five | Length gap (words) | 5.5 | 6.2 | +0.7 [+0.5, +1.0] |

Style distance is a proxy for sounding like the creator. The real test is the blind test in the app: the creator picks between the best rewrite with and without their voice, unlabelled; picks are tallied per voice.

## Examples (top-ranked rewrite)

| Persona | Hook | No voice | With voice |
|---|---|---|---|
| Budget travel (Hinglish) | Today I will tell you how to find cheap flights | Most people get this wrong: Today I will tell you how to find cheap flights | Kya aapko pata hai? Today I will tell you how to find cheap flights |
| Home cooking (Hinglish, warm) | In this video I am making paneer butter masala | Most people get this wrong: In this video I am making paneer butter masala | Kya aapko pata hai? In this video I am making paneer butter masala |
| Personal finance (English, some Hindi) | Today we will talk about how to start investing | Most people get this wrong: Today we will talk about how to start investing | Most people get this wrong: Today we will talk about how to start investing |
| Fitness (punchy English) | In this video I will show you a home workout without equipment | Most people get this wrong: In this video I will show you a home workout without equipment | Most people get this wrong: In this video I will show you a home workout without equipment |
