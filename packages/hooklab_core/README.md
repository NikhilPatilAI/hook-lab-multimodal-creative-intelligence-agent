# hooklab-core

The shared library behind every Hook Lab service: perception (probe, normalize, cuts, frames, ASR, OCR, faces, audio, motion), the `timeline.json` schema, features, the scoring client, retrieval, the agent, Hook Surgeon, security helpers and synthetic media for tests.

It also ships the `hooklab` command line:

```bash
uv run hooklab --help
uv run hooklab perceive path/to/video.mp4
```

mypy runs in strict mode on this package and its test coverage floor is 80%.
