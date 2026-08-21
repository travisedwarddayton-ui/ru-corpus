"""Render the pitch track of a passage as evidence for who was speaking.

Speaker attribution on the recording is a measurement, so it is shown as one:
each dot is the fundamental frequency of one 64 ms voiced frame, and the two
horizontal bands are the cluster centres the whole recording was split on. Where
the dots sit tells the reader which voice produced which line, and where the
dots are absent it shows the measurement had nothing to work with.
"""
import json, sys, wave
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SR, FRAME, HOP = 16000, 1024, 160


def track(t0, t1):
    with wave.open("work/video/clip16k.wav") as w:
        w.setpos(int(t0 * SR))
        x = np.frombuffer(w.readframes(int((t1 - t0) * SR)), np.int16).astype(np.float32) / 32768
    nf = 1 + (len(x) - FRAME) // HOP
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(nf)[:, None]
    fr = x[idx] * np.hanning(FRAME)[None, :]
    rms = np.sqrt((fr ** 2).mean(1))
    n2 = 1 << int(np.ceil(np.log2(2 * FRAME)))
    S = np.fft.rfft(fr, n2)
    ac = np.fft.irfft(S * np.conj(S), n2)[:, :FRAME]
    ac /= (ac[:, :1] + 1e-9)
    lo, hi = int(SR / 340), int(SR / 70)
    seg = ac[:, lo:hi]
    lag, peak = seg.argmax(1) + lo, seg.max(1)
    t = t0 + np.arange(nf) * HOP / SR
    ok = (peak > 0.35) & (rms > 0.01)
    return t[ok], (SR / lag)[ok]


def plot(t0, t1, labels, out, title):
    c_lo, c_hi = json.load(open("work/video/turns.json"))["centres_hz"]
    t, f = track(t0, t1)
    fig, ax = plt.subplots(figsize=(11, 3.6), dpi=150)
    ax.axhspan(c_lo * 0.72, c_lo * 1.35, color="#2e6fb7", alpha=.13)
    ax.axhspan(c_hi * 0.78, c_hi * 1.45, color="#b7452e", alpha=.13)
    ax.axhline(c_lo, color="#2e6fb7", lw=1.1, ls="--")
    ax.axhline(c_hi, color="#b7452e", lw=1.1, ls="--")
    col = np.where(np.abs(np.log(f) - np.log(c_lo)) < np.abs(np.log(f) - np.log(c_hi)),
                   "#2e6fb7", "#b7452e")
    ax.scatter(t, f, c=col, s=11, zorder=3)
    ax.text(t0 + .1, c_lo, f" speaker A  ~{c_lo:.0f} Hz", color="#2e6fb7",
            va="bottom", fontsize=8, weight="bold")
    ax.text(t0 + .1, c_hi, f" speaker B  ~{c_hi:.0f} Hz", color="#b7452e",
            va="bottom", fontsize=8, weight="bold")
    for a, b, txt in labels:
        ax.axvspan(a, b, color="#000", alpha=.05)
        ax.annotate(txt, xy=((a + b) / 2, 322), ha="center", va="top", fontsize=7.4,
                    wrap=True, color="#222")
        ax.axvline(a, color="#999", lw=.6)
    ax.set_xlim(t0, t1); ax.set_ylim(60, 340)
    ax.set_xlabel("seconds into the recording"); ax.set_ylabel("F0 (Hz)")
    ax.set_title(title, fontsize=10, loc="left")
    ax.grid(alpha=.25, lw=.5)
    fig.tight_layout(); fig.savefig(out); plt.close(fig)
    print("wrote", out, f"({len(t)} voiced frames)")


if __name__ == "__main__":
    plot(29, 46, [
        (31.4, 38.3, '"…how many times you hit me\ntoday… three times or 35 times?"'),
        (38.4, 38.7, '"I wish it\nwas more."'),
        (41.5, 42.9, '"You deserve more,\nwhatever it was."'),
        (43.2, 45.5, '"How about spitting\nin my face?"'),
    ], "out/evidence/F04_pitch.png",
        "Recording 29–46 s — measured pitch of every voiced frame")
