# Creator Voice live run BEFORE the language fix (M10): the hook's language won over the voice

Measured 2026-12-12 on 4 synthetic personas and 20 draft hooks (20 usable), live rewrites from `azure/gpt-6-sol` (cost Rs 17.11). Ranked by the served text scorer: yes. Rewrite sources seen: llm.

Difference is voice minus no voice, paired by hook, with a bootstrap 95% CI. Signature rate should go up; the two gaps should go down.

| Rewrites | Measure | No voice | With voice | Difference [95% CI] |
|---|---|---|---|---|
| Top ranked | Uses a signature phrase | 0.0% | 20.0% | +20.0 pts [+5.0, +40.0] |
| Top ranked | Hindi mix gap | 28.1% | 24.5% | -3.6 pts [-8.9, +0.0] |
| Top ranked | Length gap (words) | 5.2 | 3.0 | -2.2 [-3.4, -1.2] |
| All five | Uses a signature phrase | 0.0% | 17.0% | +17.0 pts [+11.0, +24.0] |
| All five | Hindi mix gap | 28.1% | 23.4% | -4.8 pts [-12.1, +0.0] |
| All five | Length gap (words) | 4.1 | 2.2 | -1.9 [-2.6, -1.3] |

Style distance is a proxy for sounding like the creator. The real test is the blind test in the app: the creator picks between the best rewrite with and without their voice, unlabelled; picks are tallied per voice.

## Examples (top-ranked rewrite)

| Persona | Hook | No voice | With voice |
|---|---|---|---|
| Budget travel (Hinglish) | Today I will tell you how to find cheap flights | Don’t book your flight before checking for a cheaper option. | Planning a trip on a budget? Start with cheaper flights. |
| Home cooking (Hinglish, warm) | In this video I am making paneer butter masala | Straight to the paneer butter masala—let’s cook. | Don’t rush the masala when making paneer butter masala. |
| Personal finance (English, some Hindi) | Today we will talk about how to start investing | Here’s how to start investing without getting lost in the jargon. | Here's the thing about investing: start small and keep it boring. |
| Fitness (punchy English) | In this video I will show you a home workout without equipment | Don’t skip your workout just because you don’t have equipment. | Don't let missing equipment stop your home workout. |
