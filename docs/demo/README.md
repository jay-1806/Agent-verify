# Product demo (2 minutes 56 seconds)

`agent_verify_product_demo.mp4` is a walkthrough of the live Agent Verify UI, not a slide deck. The screen is the real app. The voice is a spoken version of `voiceover.txt`.

## What it shows

1. **Problem** — empty Overview while the narrator explains why agents taking actions is different from a chatbot being wrong.
2. **Sandbox** — duplicate payment blocked; large invoice held for a person (reason typed, then rejected); hidden-text PDF blocked and reported, then the Incidents page.
3. **Connect** — MCP, Python, and REST. A test request that tries the already-paid invoice and lands in Activity.
4. **Operating picture** — Overview counts, Activity, Policies, chained Audit log.
5. **Evaluation** — 65 scenarios, 34 of 34 bad actions stopped.

No extra clips or screenshots are required. Custom PDFs or a live-key run can be swapped in later if you want.

## Voice

This recording uses OpenAI TTS (`gpt-4o-mini-tts`, voice `nova`) because the build environment had no `XAI_API_KEY`. To swap in Grok voice, generate a new `voiceover.mp3` from `voiceover.txt` with `POST https://api.x.ai/v1/tts` (voices `ara`, `eve`, `leo`, or `rex`) and remux:

```bash
ffmpeg -y -i screen.webm -i voiceover.mp3 \
  -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest \
  -movflags +faststart agent_verify_product_demo.mp4
```

## Re-record

Start the app in replay mode so sandbox answers are instant and offline, then:

```bash
AV_REPLAY_MODE=replay python3 -m uvicorn app.api.main:app --app-dir backend --host 127.0.0.1 --port 8000
curl -s -X POST http://127.0.0.1:8000/api/demo/reset
python3 docs/demo/record_demo.py
```

`record_demo.py` is timed to the existing `voiceover.txt` (about 176 seconds).
