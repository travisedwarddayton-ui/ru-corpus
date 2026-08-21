#!/usr/bin/env python
"""Transcribe the 45m source recording on CPU (int8, 14 threads).

GPU is deliberately NOT used: the card is serving the chat model and this run
finishes in ~21 min on CPU (measured 2.2x realtime on a 120 s slice), inside
the <1h CPU budget. Word timestamps are kept so every dossier quote can be
grounded back to a second offset in clip.mp4.
"""
import json, os, sys, time
from faster_whisper import WhisperModel

HERE = os.path.dirname(os.path.abspath(__file__))
WAV = os.path.join(HERE, "clip16k.wav")
OUT = os.path.join(HERE, "transcript.json")
LOCK = "/tmp/ru-corpus-whisper.pid"

# guard: never double-launch a heavy job
if os.path.exists(LOCK):
    old = open(LOCK).read().strip()
    if old.isdigit() and os.path.exists(f"/proc/{old}"):
        sys.exit(f"already running as pid {old}")
open(LOCK, "w").write(str(os.getpid()))

t0 = time.time()
model = WhisperModel("large-v3", device="cpu", compute_type="int8", cpu_threads=14)
print(f"model loaded in {time.time()-t0:.1f}s", flush=True)

segments, info = model.transcribe(
    WAV, language=None, task="transcribe", beam_size=5,
    vad_filter=True, vad_parameters=dict(min_silence_duration_ms=500),
    word_timestamps=True, condition_on_previous_text=False,
)
print(f"detected lang={info.language} p={info.language_probability:.2f} "
      f"duration={info.duration:.0f}s", flush=True)

rows, t1 = [], time.time()
for i, s in enumerate(segments):
    rows.append(dict(i=i, start=round(s.start, 2), end=round(s.end, 2),
                     text=s.text.strip(), avg_logprob=round(s.avg_logprob, 3),
                     no_speech_prob=round(s.no_speech_prob, 3),
                     words=[dict(w=w.word, s=round(w.start, 2), e=round(w.end, 2),
                                 p=round(w.probability, 3)) for w in (s.words or [])]))
    if i % 25 == 0:
        el = time.time() - t1
        print(f"  seg {i:4d}  t={s.end:7.1f}s  elapsed={el:6.1f}s  "
              f"rt={s.end/max(el,1e-9):.2f}x", flush=True)

json.dump(dict(source="clip.mp4", detected_language=info.language,
               language_probability=round(info.language_probability, 3),
               duration_s=round(info.duration, 2), model="faster-whisper large-v3 int8 cpu",
               segments=rows), open(OUT, "w"), ensure_ascii=False, indent=1)
print(f"DONE {len(rows)} segments in {time.time()-t1:.0f}s -> {OUT}", flush=True)
os.remove(LOCK)
