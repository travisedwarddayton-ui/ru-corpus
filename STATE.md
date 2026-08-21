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
