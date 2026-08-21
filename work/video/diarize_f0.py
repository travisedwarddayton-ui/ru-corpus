"""Two-speaker separation of the recording by fundamental frequency.

Whisper does not diarise, and the on-screen captions in the source recording
carry no speaker labels, so attribution has to be DERIVED and shown as derived.
Method: per Whisper segment, take the median F0 of its voiced frames
(normalised autocorrelation, 70-320 Hz search) and split the segments into two
clusters with 1-D k-means on log F0. Every segment keeps its measured F0, its
voiced-frame count and its margin between the two cluster centres, so a weak
attribution is visible as a weak attribution instead of being asserted.
"""
import json, wave
import numpy as np

WAV, TR, OUT = "clip16k.wav", "transcript.json", "diarization.json"
SR = 16000
FRAME, HOP = 1024, 320                      # 64 ms window, 20 ms hop
FMIN, FMAX = 70, 320


def load():
    with wave.open(WAV) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1 and w.getsampwidth() == 2
        n = w.getnframes()
        return np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768.0


def f0_of(x):
    """Median F0 over voiced frames, plus how many frames were voiced."""
    if len(x) < FRAME:
        return None, 0
    nf = 1 + (len(x) - FRAME) // HOP
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(nf)[:, None]
    fr = x[idx] * np.hanning(FRAME)[None, :]
    rms = np.sqrt((fr ** 2).mean(1))
    loud = rms > max(0.01, 0.25 * np.median(rms[rms > 0]) if (rms > 0).any() else 0.01)
    if loud.sum() == 0:
        return None, 0
    fr = fr[loud]
    # normalised autocorrelation via FFT
    n2 = 1 << int(np.ceil(np.log2(2 * FRAME)))
    S = np.fft.rfft(fr, n2)
    ac = np.fft.irfft(S * np.conj(S), n2)[:, :FRAME]
    ac /= (ac[:, :1] + 1e-9)
    lo, hi = int(SR / FMAX), int(SR / FMIN)
    seg = ac[:, lo:hi]
    lag = seg.argmax(1) + lo
    peak = seg.max(1)
    ok = peak > 0.35                                    # clearly periodic = voiced
    if ok.sum() < 3:
        return None, int(ok.sum())
    return float(np.median(SR / lag[ok])), int(ok.sum())


def kmeans1d(v, iters=60):
    c = np.array([np.percentile(v, 25), np.percentile(v, 75)])
    for _ in range(iters):
        a = (np.abs(v[:, None] - c[None, :])).argmin(1)
        for k in (0, 1):
            if (a == k).any():
                c[k] = v[a == k].mean()
    return a, c


x = load()
tr = json.load(open(TR))
rows = []
for s in tr["segments"]:
    a, b = int(s["start"] * SR), int(s["end"] * SR)
    f, nv = f0_of(x[a:b])
    rows.append(dict(i=s["i"], start=s["start"], end=s["end"], text=s["text"],
                     f0=None if f is None else round(f, 1), voiced_frames=nv))

meas = [r for r in rows if r["f0"] is not None and r["voiced_frames"] >= 5]
v = np.log(np.array([r["f0"] for r in meas]))
lab, cen = kmeans1d(v)
cen_hz = np.exp(cen)
low_k = int(np.argmin(cen_hz))                       # lower F0 cluster
print(f"cluster centres: {np.exp(cen[0]):.0f} Hz / {np.exp(cen[1]):.0f} Hz  "
      f"(n={len(meas)} of {len(rows)} segments measured)")

for r, l, val in zip(meas, lab, v):
    d0, d1 = abs(val - cen[0]), abs(val - cen[1])
    r["voice"] = "LOW_F0" if l == low_k else "HIGH_F0"
    r["margin"] = round(float(abs(d0 - d1)), 3)
for r in rows:
    r.setdefault("voice", "UNMEASURED")
    r.setdefault("margin", 0.0)

json.dump(dict(method="median F0 of voiced frames (normalised autocorrelation, "
                      "70-320 Hz) + 1-D k-means on log F0",
               centre_hz=[round(float(np.exp(cen[0])), 1), round(float(np.exp(cen[1])), 1)],
               low_f0_cluster=int(low_k), segments=rows),
          open(OUT, "w"), ensure_ascii=False, indent=1)

n_low = sum(r["voice"] == "LOW_F0" for r in rows)
n_high = sum(r["voice"] == "HIGH_F0" for r in rows)
weak = sum(r["voice"] != "UNMEASURED" and r["margin"] < 0.10 for r in rows)
print(f"LOW_F0={n_low}  HIGH_F0={n_high}  UNMEASURED={len(rows)-n_low-n_high}  weak-margin={weak}")
print("\n--- first 30 segments with voice label ---")
for r in rows[:30]:
    print(f"[{r['start']:6.1f}] {r['voice']:11s} f0={str(r['f0']):>6} m={r['margin']:.2f}  {r['text'][:78]}")
