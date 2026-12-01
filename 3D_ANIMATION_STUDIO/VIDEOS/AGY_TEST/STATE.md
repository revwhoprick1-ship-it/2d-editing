# AGY_TEST — 2dEDIT Pipeline Test Render — STATE

- **Output**: `3D_ANIMATION_STUDIO/EXPORTS/AGY_TEST.mp4` (`1080x1920`, `30 fps`, `12.0 s`, `8.94 MB`, H.264 High / `yuv420p` / `bt709` + AAC 48 kHz stereo 319 kbps)
- **Style**: `2dEDIT` (flat vector 2D cut-out puppets via Skia `PIPELINE/twod/flat.py` + `kit.py`, dark muted elevator cab, painted light cones/glows/vignette, top `hud3` row, condensed bold mid-screen captions at `y=1240` with one red keyword per chunk and red `YOU` speaker label for quoted dialogue, `@insidethemindlessvault` transparent watermark).
- **Voice**: Local CPU **Qwen3-TTS** (`Qwen/Qwen3-TTS-12Hz-0.6B-Base`, Apache-2.0, 4 CPU threads, zero paid TTS) cloning from existing studio raw voice clips (`VIDEO_026/audio/narration/raw_lines/N01.wav` and `M01.wav`), verified & word-aligned with `faster-whisper` (`base.en`, int8 CPU).
- **Audio mix**: Procedural 55 Hz dread drone + 18 studio SFX cues (`AUDIO/sound_effects/LIBRARY.json`) mixed through `PIPELINE/audio/mix.py` (`-14.0 LUFS`, `-2.2 dBTP`, `0` clipped samples, seamless loop).

## What I Did
1. **Environment setup** (fresh 4-CPU Linux machine, Python 3.13.18, no GPU, no `/opt/tools`):
   - Installed `skia-python`, `scipy`, `soundfile`, `pyloudnorm`.
   - Installed system packages `libegl1` (required by `skia-python`) and `sox`.
   - Installed CPU-only `torch` + `torchaudio` (`download.pytorch.org/whl/cpu`) + `qwen-tts` + `faster-whisper`.
   - Verified `PIPELINE/twod/style_test.py` renders cleanly.
2. **Script & Storyboard** (`VIDEOS/AGY_TEST/script.json`):
   - 12.0 s (360 frames @ 30 fps) standalone horror micro-loop: *"The Elevator Stopped On Floor 13... From Inside"*.
   - 4 shots (`0.0-3.2s`, `3.2-6.2s`, `6.2-9.2s`, `9.2-12.0s`), constant character movement, Frame 0 opens on puppet in danger with monster prying elevator doors open + slam hit, zero tension resets.
3. **Voice + Audio** (`studio/make_voice.py`, `studio/make_audio.py`):
   - Generated all 4 lines (`N01`, `M01`, `N02`, `N03`) locally on CPU with `Qwen/Qwen3-TTS-12Hz-0.6B-Base`, applied soft fade-in/fade-out (`15 ms` / `90 ms`), aligned word timestamps via `faster-whisper`, and mixed with procedural music bed + SFX via `PIPELINE/audio/mix.py`.
4. **2D Rendering** (`studio/renderer.py`):
   - Rendered key preview stills, visually inspected & polished framing, then rendered all 360 frames at `1080x1920` JPEG Q92 using `multiprocessing.Pool(4)`.
5. **Editing & Export** (`studio/edit_edl.py` -> `PIPELINE/editing/edl_engine.py --preset fast`):
   - Composited `hud3` top telemetry (`REC` / `FLOOR` / `DOORS`), `2dedit` mid-screen captions (`y=1240`, `RobotoCondensed-Bold.ttf`, one red keyword per chunk), `@insidethemindlessvault` watermark, and glitch/redflash beat accents into `EXPORTS/AGY_TEST.mp4`.
6. **QC & Cleanup**:
   - Ran `PIPELINE/quality_control/qc_video.py` — all 8 automated checks **PASS** (`qc/qc_report.json`), visually verified `qc/edit_*.jpg` and `qc/contact_start_mid_end.png`.
   - Deleted intermediate frames (`frames2d/`, `stills/`), `/tmp/style_test.png`, and temporary HuggingFace cache inside the repo.

## What Broke (and Fixes)
1. **`skia-python` failed to import (`ImportError: libEGL.so.1`)**: Fresh container lacked EGL shared libs even though `libGL.so.1` was present. Fixed by installing `libegl1` via `apt-get`.
2. **`/opt/tools/qwen` did not exist & `/` had only 7.9 GB free**: Installed CPU-only PyTorch (`209 MB`) + `qwen-tts` + `faster-whisper` into system Python 3.13, pointed `HF_HOME` to workspace disk during model download, and used `Qwen/Qwen3-TTS-12Hz-0.6B-Base` (`1.83 GB`) with existing `VIDEO_026` narrator/protagonist raw clips as voice-clone references so total setup + TTS ran well under 5 minutes instead of downloading two 3.5 GB 1.7B models.
3. **`TypeError: 'skia.Point' object is not subscriptable`**: `flat.mascot()` returns `skia.Point` for `hand_r`; changed indexing `hr[0], hr[1]` to `hr.x(), hr.y()`.
4. **Initial preview framing issues caught on stills**:
   - Shot 1 mascot blocked the monster behind the door gap and `_claw_on_door` forearms extended onto the front of the steel door -> shifted mascot right (`x=695..745`) and flipped claw orientation to emerge from the shaft gap.
   - Shot 2 mascot face clipped right edge and raised arm crossed his mouth -> pulled zoom back (`1.06..1.18`), centered framing, lowered arm angle to reach the CLOSE button cleanly.
   - Shot 4 monster head rose above the top of the frame and claw covered the `1` in `13` -> lowered monster `y` so glowing eyes and unhinged jaw dominate upper-center and stopped claw at the left edge of the `13` button.
5. **Line `N03` slightly hit the 12.0 s boundary on first placement (`end: 12.099s`)**: Moved `N03` start to `8.85 s` (J-cut into Shot 4) and re-placed from cached wavs so the line and fade-out finish cleanly before `11.8 s`.

## Timings
| Step | Duration |
|---|---:|
| `pip install skia-python scipy soundfile pyloudnorm` | ~35 s |
| `apt-get install libegl1` | ~13 s |
| `apt-get install sox` + CPU `torch`/`torchaudio` | ~40 s |
| `pip install qwen-tts faster-whisper` | ~65 s |
| Qwen3-TTS 0.6B-Base download + 4 voice lines + Whisper align | 147.5 s |
| Voice re-placement (cached) + audio mix (`mix.py`) | 5.7 s |
| Skia 2D render (360 frames, `1080x1920`, `Pool(4)`) | **12.01 s** (~30 fps) |
| `edl_engine.py` composite + encode (`--preset fast`, 360 frames) | **27.44 s** |
| `qc_video.py` verification | ~5 s |
| **Total wall time (setup -> verified export)** | **~12.5 min** |
