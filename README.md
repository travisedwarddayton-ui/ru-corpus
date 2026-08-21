# ru-corpus

Corpus and evidence dossier built from a set of Russian language Facebook Messenger
screenshots and one 45 minute recording. Everything was extracted on this machine.
No part of the material was sent to an external service.

## Sources

| Source | Detail |
|---|---|
| `~/Downloads/Photos-1-001(1).zip` | 129 iPhone screenshots, 1320x2868 PNG |
| `work/video/clip.mp4` | 45 min 49 s screen recording, pulled from a Google Photos share link |

Per file SHA256 for every source and output is in `corpus/MANIFEST.json`.

## What came out

| Path | Contents |
|---|---|
| `out/Dossier_2026-08-21.pdf` | 21 page dossier, every claim printed beside the image it rests on |
| `corpus/messenger_messages.jsonl` | 828 rows, one per unique message, with speaker, side basis and every screenshot it appeared in |
| `corpus/thread_katerina.txt`, `corpus/thread_olena.txt` | the two threads in derived order, readable |
| `work/video/transcript.json` | Whisper output, 658 segments, word timestamps |
| `work/video/turns.json` | 519 speaker turns with measured F0 and a per turn confidence |
| `work/video/transcript_turns.txt` | the recording as a readable two speaker transcript |
| `work/ocr_lines.json` | 2 990 tesseract lines with boxes and a measured speaker side |
| `work/vlm_lines.json` | the local vision model read, per screenshot and per tile |
| `out/evidence/` | every crop reproduced in the dossier |

## Pipeline

Run in this order. Each stage is resumable; the vision stage caches per screenshot.

```
work/survey.py          thread header and clock per screenshot
work/binarize.py        bubble layer binarisation (the OCR input and the side map)
work/ocr_pass.py        tesseract rus+ukr+eng over the bubble layers   -> ocr_lines.json
work/bubbles.py         bubble inventory per screenshot                -> bubbles.json
work/vlm_pass.py        Qwen2.5-VL-7B on :8001, 2 tiles per screenshot -> vlm_lines.json
work/vlm_repair.py      retry and salvage the tiles that failed to parse
work/build_corpus.py    join the two reads, build the order DAG        -> corpus_raw.json
work/finalize_corpus.py resolve speakers, topological order            -> messenger_messages.jsonl
work/dedupe_pass.py     fold partial reads into their full message

work/video/transcribe_full.py  faster-whisper large-v3, CPU int8       -> transcript.json
work/video/diarize_f0.py       segment level F0 clustering             -> diarization.json
work/video/diarize_words.py    word level F0, cut into turns           -> turns.json

work/evidence.py        cut the evidence image for every fact
work/f0_plot.py         the pitch plot used as evidence for F04 and F05
work/make_dossier.py    render the PDF
```

The vision stage needs the card. Swap it with the as built script and swap it back
after, otherwise the chat model on :8000 stays down and Apostles, qwen-webui,
realtimedata-ask and the litellm proxy all lose their backend:

```
bash /mnt/projects/dev/framework-graph/model.sh vlmocr   # Qwen2.5-VL-7B on :8001
...
bash /mnt/projects/dev/framework-graph/model.sh coder    # chat model back on :8000
```

Redirect that to a file, never to a pipe. The backgrounded serve subshell inherits
the pipe and the call never returns.

## Why the speaker labels are checkable

Neither speaker label is a model's opinion.

**Messenger.** The phone owner's messages are painted in the theme accent colour on
the right and the other person's in a neutral bubble on the left. Every OCR line
votes the colour of the bubble it sits in, and the message takes the majority. 788 of
828 rows carry a side derived that way. The vision model was asked for a side too and
disagreed on 110 rows; all 110 were resolved in favour of the pixels, and a spot check
against the original PNG confirmed the pixels were right.

**Recording.** The two voices sit at 127 Hz and 226 Hz. Every word was measured
against both centres and turns were cut where the label flips, so each turn reports
how many of its words were measurable and how many agreed.

## Known limits

Recorded in section 6 of the dossier. The short version: no absolute dates are
recoverable from the material, one line at 38.4 s is left unattributed because it
measures outside both speaker bands, 134 rows have a side from the vision model
alone, turn edges are accurate to about one word, and 42 of 1 017 ordering
constraints were dropped as contradictory.
