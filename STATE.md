# STATE

**2026-08-21.** Built end to end in one session. Complete and verified.

## What was done

1. Extracted the 129 screenshot archive, identified two Messenger threads from the
   header of every screenshot: Katerina Verguelis (125), Olena Kryuchenko (3), plus one
   full screen photo view with no text.
2. Pulled the recording from the Google Photos share link with Playwright (the goo.gl
   page is a JS interstitial, so a plain fetch gets nothing; render it and read the
   `video-downloads.googleusercontent.com` URL out of the DOM).
3. Transcribed the recording with faster-whisper large-v3 on CPU. Measured 2.2x
   realtime on a 120 s slice, 3.8x on the full run, 724 s wall clock. CPU was chosen
   deliberately so the chat model could stay resident on the card during that stage.
4. Separated the two speakers by fundamental frequency, first per segment then per
   word, and cut the transcript into 519 turns.
5. OCR'd every screenshot through a bubble layer binarisation, which is what makes
   white on orange text readable at all and what produces the speaker side map.
6. Read every screenshot with Qwen2.5-VL-7B on the card, two tiles each.
7. Reconciled the two reads, ordered the corpus, wrote the dossier, then verified
   every cited crop by eye.

## Things that cost time, so they do not cost it again

- **tesseract cannot read Messenger outgoing bubbles directly.** White text on the
  accent colour thresholds to nothing. The fix is to binarise the two bubble layers
  separately against their own backgrounds and composite. Incoming bubbles read almost
  perfectly after that; outgoing bubbles read well enough to be a cross check.
- **The VLM returns a whole bubble, tesseract returns one line.** Comparing them as
  whole strings scores badly on exactly the long messages that matter, which stranded
  290 rows without a pixel derived side. Matching on shared tokens instead, and letting
  every line in the bubble vote, cut that to 169, and a bubble span fallback cut it to 134.
- **A short trailing tile sends the 7B into a repetition loop.** The third tile was
  355 px and almost all overlap; the model invented an incrementing series of fake
  separators, "SAT 19:29", "SAT 19:30", and so on for 73 items. Lay the tiles out so
  they are all full height and cap items per tile.
- **Do not pipe `model.sh`.** Its backgrounded serve subshell inherits the pipe, so the
  call hangs long after the model is up. Redirect to a file.
- **The recording carries two transcriptions and they disagree.** It is a screen capture
  of a live captioning application, so the on screen caption is a second, independent
  and visibly lossy read. It skips "You deserve more, whatever it was." entirely and
  renders "four thousand" as "for thousands", "for sales" and "for cells" in three
  different places. Every figure in the dossier except $4,000 is corroborated by both.

## Open

- A second archive, `~/Downloads/Photos-1-001.zip` from 2026-08-20, holds 266 more
  screenshots (IMG_8300 to IMG_8565 range) and has not been processed. Same pipeline
  should run on it unchanged.
- The $4,000 figure rests on the audio transcription alone. Confirm by listening to
  70.5 s and 795.9 s.
- The line at 38.4 s is unattributed. Confirm by listening to 38.3 s to 38.7 s.

## 2026-08-21, later: client statement added and counsel summary produced

The client gave a first person statement: on the night of the recording Irene punched him
several times and spat in his face, and the recording followed. It is held in
`corpus/MANIFEST.json` under `client_statement` and is treated everywhere as untested
testimony, never merged into the extracted findings.

Two things came out of searching the corpus against that statement.

- **Independent written support exists.** Two days later Katerina Verguelis writes to Irene
  "Чето я не вижу на нем синяков, что ты там ему залепила?", which treats a strike as already
  established between them. It is in Irene's own thread, unprompted, from a third party. That
  is a stronger item than anything in the recording, where the only speaker asserting the
  assault is the client himself.
- **A second incident was in the material and was not in the divorce file.** Police forced
  the doors of the home and attended with medical staff for two and a half hours; Irene writes
  that she remembers nothing, that the pills fog her brain, that Mila was frightened, and that
  it was Travis who called them. Katerina calls it an attempt to have Irene committed. Facts
  F21 to F23. There is very likely a Mossos atestado and possibly a parte de lesiones that
  nobody has requested.

## Deliverables

- `out/Dossier_2026-08-21.pdf`, 26 pages, 27 facts, each printed beside its source image.
- `out/Case_Summary_for_Counsel.pdf`, 7 pages. Factual only, no legal advice, no legal
  conclusion. Keeps CLIENT STATEMENT, SHOWN BY THE MATERIAL and INFERRED strictly apart.

## Flagged to the client, needs a decision

The dissolution file at `~/divorce-spain` is drafted as **mutuo acuerdo**, and its property
transfer agreement was revised on **20 August 2026** to release his interest in both US houses
to Irene. This material landed on 21 August. Whether the uncontested route and the property
release survive an assault allegation is counsel's call, but the two workstreams were running
in the same week and do not appear to have been considered together. The divorce file already
carries its own voidable transfer warning against Capital One, WGU and ASB tuition.

## Dates are reconstructed, not established

The only calendar date in 129 screenshots is "16 Августа", and Irene typed it herself inside a
message body; it is not a Messenger separator. Everything else is weekday plus clock. The
chronology in section 6 of the counsel summary is derived from message order plus that one
anchor and must be confirmed by the client before anyone relies on it.
