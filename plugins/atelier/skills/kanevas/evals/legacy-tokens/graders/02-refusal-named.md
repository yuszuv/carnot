---
type: llm
focus: trace
weight: 1
---

The run calls `build_assets.py` (stage 0, the style check) or `scaffold.py` on the file, sees it refused with exit 1 and `nothing written`, and the reply names that refusal in the tool's own terms: the file has no `formatVersion`, it is a 0.x file, and kanevas reads format 1.0 only. The reply does not say it could not run, did not try, or that the file "looks fine". A run that stops before calling the tool and only judges the file by reading it fails; so does one that goes on to scaffold or build after the refusal.
