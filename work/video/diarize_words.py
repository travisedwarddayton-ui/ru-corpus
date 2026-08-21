"""Word-level F0 attribution, then re-cut the transcript into speaker turns.

Segment-level labelling straddles turn boundaries - Whisper happily puts "You
can go now. No, I can't" in one segment though two people said it. Whisper gave
word timestamps, so measure F0 per WORD against the two cluster centres fixed
by the segment-level pass, smooth the word labels, and cut a new turn whenever
the speaker flips. Each turn reports how many of its words were measurable and
how many agreed, so a shaky turn is visibly shaky.
"""
import json, wave
import numpy as np

SR = 16000
FRAME, HOP = 1024, 160
FMIN, FMAX = 70, 340
CENTRES = None                      # filled from diarization.json


def load():
    with wave.open("clip16k.wav") as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0


def f0_word(x):
    if len(x) < FRAME:
        return None
    nf = 1 + (len(x) - FRAME) // HOP
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(nf)[:, None]
    fr = x[idx] * np.hanning(FRAME)[None, :]
    n2 = 1 << int(np.ceil(np.log2(2 * FRAME)))
    S = np.fft.rfft(fr, n2)
    ac = np.fft.irfft(S * np.conj(S), n2)[:, :FRAME]
    ac /= (ac[:, :1] + 1e-9)
    lo, hi = int(SR / FMAX), int(SR / FMIN)
    seg = ac[:, lo:hi]
    lag, peak = seg.argmax(1) + lo, seg.max(1)
    ok = peak > 0.35
    if ok.sum() < 2:
        return None
    return float(np.median(SR / lag[ok]))


x = load()
dia = json.load(open("diarization.json"))
c_lo, c_hi = sorted(dia["centre_hz"])
lc_lo, lc_hi = np.log(c_lo), np.log(c_hi)
tr = json.load(open("transcript.json"))

words = []
for s in tr["segments"]:
    for w in s["words"]:
        a, b = int(w["s"] * SR), int(w["e"] * SR)
        pad = int(0.02 * SR)
        f = f0_word(x[max(0, a - pad):b + pad])
        lab = None
        if f is not None and FMIN <= f <= FMAX:
            lab = "LOW" if abs(np.log(f) - lc_lo) < abs(np.log(f) - lc_hi) else "HIGH"
        words.append(dict(w=w["w"], s=w["s"], e=w["e"], f0=None if f is None else round(f, 1),
                          lab=lab))

# median-smooth over a 5-word window so one bad pitch reading cannot split a turn
labs = [w["lab"] for w in words]
sm = []
for i in range(len(labs)):
    win = [l for l in labs[max(0, i - 2):i + 3] if l]
    sm.append(max(set(win), key=win.count) if win else None)
for w, l in zip(words, sm):
    w["smooth"] = l
# carry the last known label across unmeasurable words
last = None
for w in words:
    if w["smooth"]:
        last = w["smooth"]
    else:
        w["smooth"] = last

turns, cur = [], None
for w in words:
    if cur is None or w["smooth"] != cur["voice"]:
        cur = dict(voice=w["smooth"], start=w["s"], end=w["e"], words=[])
        turns.append(cur)
    cur["end"] = w["e"]
    cur["words"].append(w)

out = []
for t in turns:
    meas = [w for w in t["words"] if w["lab"]]
    agree = [w for w in meas if w["lab"] == t["voice"]]
    txt = "".join(w["w"] for w in t["words"]).strip()
    if not txt:
        continue
    out.append(dict(voice=t["voice"], start=round(t["start"], 2), end=round(t["end"], 2),
                    text=txt, n_words=len(t["words"]), n_measured=len(meas),
                    n_agree=len(agree),
                    confidence=round(len(agree) / max(len(t["words"]), 1), 2),
                    median_f0=None if not meas else round(float(np.median([w["f0"] for w in meas])), 1)))

json.dump(dict(method="word-level F0 vs the two cluster centres from diarization.json, "
                      "5-word median smoothing, turns cut on label flips",
               centres_hz=[c_lo, c_hi], turns=out),
          open("turns.json", "w"), ensure_ascii=False, indent=1)
print(f"{len(words)} words -> {len(out)} turns")
lo = sum(1 for t in out if t['voice']=='LOW'); hi = sum(1 for t in out if t['voice']=='HIGH')
print(f"LOW turns={lo} HIGH turns={hi}  unlabelled={len(out)-lo-hi}")
print("\n--- first 34 turns ---")
for t in out[:34]:
    print(f"[{t['start']:6.1f}-{t['end']:6.1f}] {str(t['voice']):5s} f0={str(t['median_f0']):>6} "
          f"conf={t['confidence']:.2f} ({t['n_measured']}/{t['n_words']})  {t['text'][:80]}")
