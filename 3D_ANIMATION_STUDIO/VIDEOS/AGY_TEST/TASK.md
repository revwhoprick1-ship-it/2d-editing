# Antigravity task: 2dEDIT TEST RENDER

You are the studio worker. Make a SHORT TEST render (about 10-12 s) in the "2dEDIT" style. It only checks that
the pipeline works on this machine. It is not a full episode.

## Read first
- /home/user/2d-editing/CLAUDE.md (studio rules: follow them)
- 3D_ANIMATION_STUDIO/VIDEOS/RETENTION_LESSONS.md
- 3D_ANIMATION_STUDIO/PIPELINE/twod/flat.py, kit.py, style_test.py (Skia flat 2D renderer)
- 3D_ANIMATION_STUDIO/PIPELINE/editing (edl_engine: captions style '2dedit', watermark overlay)
- VIDEO_026 as the latest worked example of the 2D pipeline

## Setup (this machine is fresh, 4 CPU, no GPU)
- `pip install skia-python` (plus anything else the pipeline imports). ffmpeg is already there.
- Voice: free local Qwen3-TTS only (never ElevenLabs or another paid TTS). If it cannot be installed
  and run within ~15 min, render the test WITHOUT voice (music/SFX + captions only) and write down why.

## Test content
- 1080x1920, 30 fps, about 10-12 s.
- Frame 0: one cut-out puppet character in danger (flat fill + one cel-shadow + rim light), dark muted set,
  painted light (glow/cone/vignette). The character keeps moving.
- Small top HUD row. Condensed bold white captions with one red keyword, mid-screen (y ~1150-1300).
- Watermark @insidethemindlessvault (slightly transparent).
- Render FAST: Pool(4), only the frames the edit uses, edl `--preset fast`.

## Output
- Final file: 3D_ANIMATION_STUDIO/EXPORTS/AGY_TEST.mp4
- Delete intermediate frames after export.
- Write 3D_ANIMATION_STUDIO/VIDEOS/AGY_TEST/STATE.md: what you did, what broke, timings.
- When done, print the line: AGY_TEST DONE
