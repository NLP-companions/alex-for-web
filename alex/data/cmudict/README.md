# The CMU Pronouncing Dictionary

`cmudict.dict` is the Carnegie Mellon University Pronouncing Dictionary (CMUdict), used by aLex's sound and rhythm figures
(`alex/core/sound.py`). It is © 1993–2015 Carnegie Mellon University and is distributed here under its own licence, the BSD-style
licence in [LICENSE](LICENSE) beside it, not the MIT licence of the rest of aLex web. That licence allows redistribution with or without
changes as long as its copyright notice, conditions and disclaimer go with it; CMU also asks that its origin be acknowledged.

| | |
|---|---|
| Source | <https://github.com/cmusphinx/cmudict> |
| Commit | `74790861f652b15e4ac49015a90074ad62a27690` (2025-10-24) |
| Files | `cmudict.dict` and `LICENSE`, as they are in that commit, unchanged |
| sha256 of `cmudict.dict` | `81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22` |
| sha256 of `LICENSE` | `bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a` |

The desktop analyser reads the same file through the `cmudict` Python package, whose own code is GPL-3.0; aLex web reads the file
itself and doesn't use that package (docs/PLAN.md, step 6). `tests/test_sound.py` checks the two checksums above, so a changed file is
noticed. On the website the build serves the file gzipped as `web/cmudict/cmudict.dict.gz`, with `LICENSE` and this README beside it, and
the browser fetches it the first time a sound figure is asked for.
