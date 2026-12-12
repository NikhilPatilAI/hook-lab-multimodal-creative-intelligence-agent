# Creator Voice: rewrites with and without the voice (M10)

Measured 2026-12-12 on 4 synthetic personas and 20 draft hooks (20 usable), live rewrites from `azure/gpt-6-sol` (cost Rs 21.40). Ranked by the served text scorer: yes. Rewrite sources seen: llm, template.

Difference is voice minus no voice, paired by hook, with a bootstrap 95% CI. Signature rate should go up; the two gaps should go down.

| Rewrites | Measure | No voice | With voice | Difference [95% CI] |
|---|---|---|---|---|
| Top ranked | Uses a signature phrase | 0.0% | 25.0% | +25.0 pts [+10.0, +45.0] |
| Top ranked | Hindi mix gap | 28.1% | 9.6% | -18.5 pts [-27.5, -10.3] |
| Top ranked | Length gap (words) | 5.0 | 2.6 | -2.4 [-3.5, -1.3] |
| All five | Uses a signature phrase | 0.0% | 34.0% | +34.0 pts [+27.0, +41.0] |
| All five | Hindi mix gap | 28.1% | 7.5% | -20.6 pts [-30.2, -11.7] |
| All five | Length gap (words) | 4.6 | 2.8 | -1.8 [-2.6, -0.9] |

Style distance is a proxy for sounding like the creator. The real test is the blind test in the app: the creator picks between the best rewrite with and without their voice, unlabelled; picks are tallied per voice.

## Examples (top-ranked rewrite)

| Persona | Hook | No voice | With voice |
|---|---|---|---|
| Budget travel (Hinglish) | Today I will tell you how to find cheap flights | Don’t book that flight until you’ve looked for a cheaper option. | Main bataunga sasti flights dhoondhne ka tareeka. |
| Home cooking (Hinglish, warm) | In this video I am making paneer butter masala | Let’s get straight to the paneer butter masala. | Aaj paneer butter masala, ek dum simple tareeke se. |
| Personal finance (English, some Hindi) | Today we will talk about how to start investing | You don’t need to know everything about investing to take a first step. | You can start investing without having it all figured out. |
| Fitness (punchy English) | In this video I will show you a home workout without equipment | Can you get a solid workout at home without equipment? | Don't let missing equipment stop your workout. |
