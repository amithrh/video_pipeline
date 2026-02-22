# Viral 1-Minute Pipeline Plan

## Goal
Generate consistent, high-retention 60s Shorts/Reels with measurable quality gates from script to final assembly.

## Current State
- Strong script-stage gating exists (overall score + criterion floors).
- Full multimodal review exists for audio, visuals, and assembly.
- Veo clips are short; long scenes must be chunked and stitched.

## Gaps To Close
1. Determinism and identity lock:
   - No seed strategy.
   - No reference-image lock for recurring characters/objects.
2. Viral optimization loop:
   - No automated hook A/B generation + scoring.
   - No retention proxy metric per scene (drop-risk score).
3. Platform adaptation:
   - No channel/platform-specific hook variants (YT vs Reels intros).
4. Cost control:
   - No automatic downgrade path when budget threshold is exceeded.

## Phase Plan

### Phase 1 (now)
- Enforce hard gates at all critical stages:
  - Script, audio, visuals, assembly.
- Split long visual scenes into multiple provider-safe clips, then stitch.
- Block publish when assembly hook/sync/overall quality miss floors.

### Phase 2
- Add `viral_score` model:
  - Hook strength, curiosity gap density, reveal cadence, CTA quality, visual novelty.
- Add hook A/B generator (3 options) and auto-select top scorer before final script lock.
- Add scene-level retention risk check:
  - Flag scenes with low motion/novelty or weak narration transitions.

### Phase 3
- Introduce identity reference workflow:
  - Create canonical character/object references from the visual bible.
  - Inject references into each generation call where provider supports it.
- Add deterministic controls:
  - Seed propagation per run.
  - Reproducible rerender mode for failed scenes.

### Phase 4
- Add budget-aware routing:
  - Best-quality path (premium model) vs optimal-cost path (fast model).
  - Auto-switch models when monthly budget burn exceeds threshold.
- Add post-publish learning loop:
  - Import watch-time/CTR/share stats and tune rubric floors from outcomes.

## Required API Keys
- Current:
  - `GEMINI_API_KEY`
  - `ELEVENLABS_API_KEY`
  - `HUME_API_KEY` (optional backup)
- Optional for expanded routing:
  - `RUNWAY_API_KEY`
  - `LUMA_API_KEY`
  - `MINIMAX_API_KEY`

## Production Quality Checklist
1. Hook lands in first 2 seconds.
2. Average visual beat change <= 3.5 seconds.
3. Every 6-10 seconds includes a reveal/escalation.
4. Character/style consistency score clears floor.
5. Final assembly passes sync/hook/ending gates.
6. CTA is explicit and platform-native.
