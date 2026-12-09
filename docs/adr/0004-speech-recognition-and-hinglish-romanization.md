# ADR 0004: Speech recognition and Hinglish romanization

* Status: accepted
* Date: 2026-12-09

## Context

The spec asks for ASR with word timestamps, "faster-whisper with a Hinglish-friendly setup; Sarvam as an optional adapter". Hook Lab needs three things from speech: when the first word starts, which 0.5 s windows have speech, and a transcript the rewriting layer (M10) can turn into Roman Hinglish. Two problems shaped the decision:

* Whisper's language detector often splits spoken Hindi between `hi` and `ur` (the spoken languages are close), and transcribing in the wrong one changes the output script.
* Whisper writes Hindi in Devanagari. Creators write captions in casual Roman Hinglish ("bahut achha"), not scholarly transliteration. The planned `indic-transliteration` library targets scholarly schemes such as ITRANS (capital letters for long vowels) and IAST (diacritics), and keeps the inherent "a" that casual spelling drops, so its output is not what a creator would post.
* Whisper invents words on audio that is not speech. On the `hindi_text` fixture (a pure 440 Hz tone, no voice) Whisper small wrote "You" at 0.59 s with `no_speech_prob` 0.699 and `avg_logprob` -0.969. faster-whisper's own silence rule drops a segment only when `avg_logprob` is below -1.0 as well, so this one survived and marked two hook windows as speech.
* Whisper starts first words early. On `slow_start` the voice begins at 3.0 s after digital silence, but Whisper put the first word at 2.67 s.

## Decision

* **Default engine: faster-whisper 1.2.1** with the CTranslate2 Whisper conversions from Systran at pinned commits (`small` by default, `tiny` in CI and on slow machines, set by `HOOKLAB_ASR_MODEL`), int8 on CPU, word timestamps, Silero VAD, `condition_on_previous_text=False` (fewer repetition loops on short clips).
* **Language choice:** detection probabilities from the VAD filtered audio; Hindi and Urdu are merged and compared with English; any other language wins only above 0.5. For Hindi a short code mixed initial prompt keeps English words in Latin script.
* **Optional engine: Sarvam `saaras:v4`** over REST in `codemix` mode with word timestamps, used only when `HOOKLAB_ASR_ENGINE=sarvam` and `HOOKLAB_SARVAM_API_KEY` are set. Audio goes in 29 s chunks (the REST limit is 30 s) and word times are shifted by the chunk offset. The key is a `SecretStr` and never appears in reprs or logs. The request format is unit tested against the documented contract; it has not been run against the live API because no key exists yet (`TODO(blocked)`: key from Nikhil).
* **No speech filter:** a segment is dropped when `no_speech_prob >= 0.6` and `avg_logprob < -0.5`. Confident text survives a high no speech probability, and a low probability segment the model still calls speech survives too; only the "probably not speech and not sure of the words" corner goes. Unit tests pin both fixture cases.
* **Alignment to the waveform** (`align_to_audio`, applied to every engine's output, Sarvam included): a word that starts in silence (below the leading silence threshold) starts at the first sound inside it, and a word lying wholly in digital silence (below -60 dBFS) is dropped. The ASR cache version carries `align-1`, so cached transcripts are recomputed when the rule changes.
* **Romanization:** our own rule based Devanagari to casual Hinglish romanizer (`perception/romanize.py`): schwa deletion, nasal handling, final long vowel shortening, nukta letters (ज़ to z). It is tested on 17 everyday words and phrases plus a property test (no Devanagari survives, idempotent). `indic-transliteration` is dropped.

## Consequences

* DEMO_MODE transcribes on a CPU with no key; Sarvam is a drop in upgrade behind one setting.
* Romanization is deterministic and cheap, but it is a heuristic: unusual words will get unusual spellings. M10 lets the LLM rewriter adjust spelling, and the creator dictionary (stretch S5) fixes names.
* The filter and the alignment are heuristics tuned on synthetic fixtures. Real uploads with music beds will test them; the golden set (M8) must include clips with music and no voice.
* Stage wall times on a CPU laptop are in `evals/results/perception_timings.md` (`uv run python scripts/perception_timings.py`).
* Hinglish word error rate is not measured yet: there is no permissively licensed Hindi TTS voice for synthetic fixtures, and no labelled Hinglish speech set. Until one exists, ASR quality on Hinglish is `TBD (run make eval)`; the English fixtures check transcript similarity and the first word onset.
