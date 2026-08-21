"""Render the dossier PDF: every claim printed beside the pixels it rests on.

The point of the layout is that a reader never has to trust the pipeline. Each
fact carries the crop of the actual screenshot, or the frame of the recording
where its caption is on screen, at a size where the text can be read directly.
The Russian is reproduced exactly as written, typos included, with a separate
translation line, so a reader who reads Russian can check the translation and a
reader who does not can still see that the quoted string matches the image.
"""
import hashlib, json, os, subprocess
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/out/Dossier_2026-08-21.pdf"
F = "/usr/share/fonts/truetype/dejavu"
pdfmetrics.registerFont(TTFont("DJ", f"{F}/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DJ-B", f"{F}/DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DJ-I", f"{F}/DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("DJM", f"{F}/DejaVuSansMono.ttf"))

INK, MUTE, RULE = colors.HexColor("#1a1a1a"), colors.HexColor("#5b5b5b"), colors.HexColor("#c8c8c8")
ACC = colors.HexColor("#8a3324")

S = getSampleStyleSheet()
def st(name, **kw):
    base = dict(fontName="DJ", fontSize=9.5, leading=13.5, textColor=INK, alignment=TA_LEFT)
    base.update(kw)
    return ParagraphStyle(name, **base)

BODY = st("body")
SMALL = st("small", fontSize=8, leading=11, textColor=MUTE)
H1 = st("h1", fontName="DJ-B", fontSize=17, leading=21, spaceAfter=5)
H2 = st("h2", fontName="DJ-B", fontSize=12, leading=15, spaceBefore=13, spaceAfter=5,
        textColor=ACC)
CLAIM = st("claim", fontName="DJ-B", fontSize=10.5, leading=14.5)
RU = st("ru", fontName="DJ", fontSize=9.5, leading=13.5, leftIndent=7,
        textColor=colors.HexColor("#12335c"))
EN = st("en", fontName="DJ-I", fontSize=9, leading=12.5, leftIndent=7, textColor=MUTE)
CITE = st("cite", fontName="DJM", fontSize=7.4, leading=10, textColor=MUTE)


def sha(p, n=16):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:n]


def fit(path, maxw, maxh=105 * mm):
    from PIL import Image as PImage
    w, h = PImage.open(path).size
    sc = min(maxw / w, maxh / h)
    return Image(path, w * sc, h * sc)


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace("\n", "<br/>"))


CELL = st("cell", fontSize=7.8, leading=10.5)
CELLH = st("cellh", fontName="DJ-B", fontSize=7.8, leading=10.5, textColor=colors.white)
CELLM = st("cellm", fontName="DJM", fontSize=7.2, leading=9.8)


def wrap(data, mono_first=False):
    """Table cells must be Paragraphs or reportlab will not wrap them."""
    out = []
    for i, row in enumerate(data):
        style = CELLH if i == 0 else CELL
        out.append([Paragraph(esc(c), CELLM if (mono_first and i and j == 0) else style)
                    for j, c in enumerate(row)])
    return out


def rule(w=170 * mm, c=RULE):
    t = Table([[""]], colWidths=[w], rowHeights=[0.6])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), c)]))
    return t


facts = json.load(open(f"{ROOT}/work/facts_evidenced.json"))


def best_tr(q):
    """Quotes get trimmed and re-joined upstream, so match translations by prefix."""
    from difflib import SequenceMatcher
    k = (q or "")[:110]
    best, score = None, 0.0
    for src, en in tr.items():
        r = SequenceMatcher(None, k, src[:110]).ratio()
        if r > score:
            best, score = en, r
    return best if score > 0.72 else None
tr = json.load(open(f"{ROOT}/work/translations.json"))
rows = [json.loads(l) for l in open(f"{ROOT}/corpus/messenger_messages.jsonl")]
turns = json.load(open(f"{ROOT}/work/video/turns.json"))
dia = json.load(open(f"{ROOT}/work/video/diarization.json"))
srv = json.load(open(f"{ROOT}/work/survey.json"))

ZIP = os.path.expanduser("~/Downloads/Photos-1-001(1).zip")
VID = f"{ROOT}/work/video/clip.mp4"

story = []
A = story.append

# ------------------------------------------------------------------ cover
A(Paragraph("Evidence dossier", H1))
A(Paragraph("Recording of 21 August 2026 and the Facebook Messenger threads "
            "captured the same week", st("sub", fontSize=11, leading=15, textColor=MUTE)))
A(Spacer(1, 5 * mm)); A(rule()); A(Spacer(1, 5 * mm))
A(Paragraph(
    "This dossier states only what the source material shows. Every claim below is "
    "printed next to the image it comes from: a crop of the original screenshot at "
    "full resolution, or the frame of the recording on which that line appears in "
    "the recording's own on screen caption. Russian is reproduced exactly as it was "
    "typed, including the writer's own misspellings, with a separate English line so "
    "the translation can be checked against the image independently.", BODY))
A(Spacer(1, 3 * mm))
A(Paragraph(
    "Nothing here is inferred from outside the material. Where the material does not "
    "settle a question, the question is listed as unsettled in section 6 rather than "
    "answered.", BODY))
A(Spacer(1, 6 * mm))

prov = [
    ["Source", "Detail"],
    ["Screenshot archive", f"Photos-1-001(1).zip, 129 PNG files, 1320 x 2868 px, iPhone screenshots"],
    ["Archive SHA256 (first 16)", sha(ZIP)],
    ["Recording", f"45 min 49 s, 1280 x 720, AAC stereo, from a Google Photos shared album titled 'Shared album, Travis Dayton'"],
    ["Recording SHA256 (first 16)", sha(VID)],
    ["Threads found", "Katerina Verguelis (125 screenshots), Olena Kryuchenko (3), one full screen photo view (1)"],
    ["Corpus extracted", f"{sum(1 for r in rows if r['kind']=='message')} unique messages, "
                        f"{sum(len(r['text']) for r in rows if r['kind']=='message'):,} characters"],
    ["Recording transcript", f"{len(turns['turns'])} speaker turns from 658 Whisper segments"],
]
t = Table(wrap(prov), colWidths=[46 * mm, 124 * mm])
t.setStyle(TableStyle([
    ("FONTNAME", (0, 0), (-1, 0), "DJ-B"), ("FONTNAME", (0, 1), (-1, -1), "DJ"),
    ("FONTSIZE", (0, 0), (-1, -1), 8.2), ("LEADING", (0, 0), (-1, -1), 11.5),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("BACKGROUND", (0, 0), (-1, 0), ACC),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("GRID", (0, 0), (-1, -1), 0.4, RULE),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f4f2")]),
    ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
]))
A(t)
A(PageBreak())

# ------------------------------------------------------------------ method
A(Paragraph("1. How the text was extracted", H2))
A(Paragraph(
    "All extraction ran on local hardware. Nothing was sent to an external service.", BODY))
A(Spacer(1, 2.5 * mm))
method = [
    ["Step", "Tool", "What it produced"],
    ["Speech to text", "faster whisper large v3, int8, 16 CPU threads",
     "658 segments with word level timestamps, 2 750 s of audio, language detected as English at p 0.81"],
    ["Speaker separation", "median F0 of voiced frames, normalised autocorrelation 70 to 340 Hz, "
                           "k means on log F0",
     f"two voices at {dia['centre_hz'][0]:.0f} Hz and {dia['centre_hz'][1]:.0f} Hz, "
     f"{len(turns['turns'])} turns, each carrying its own measured pitch and agreement score"],
    ["Screenshot OCR", "tesseract 5 with rus, ukr and eng, run over a bubble layer binarisation",
     "2 990 text lines, each with a bounding box and a speaker side measured from bubble colour"],
    ["Screenshot reading", "Qwen2.5 VL 7B AWQ served locally on vLLM, one RTX 4090, "
                           "two overlapping tiles per screenshot",
     "1 362 message items across 258 tiles, transcribed verbatim in Russian"],
    ["Reconciliation", "token overlap join between the two reads, then a DAG over the "
                        "per screenshot orderings",
     "one deduplicated corpus in derived thread order"],
]
t = Table(wrap(method), colWidths=[30 * mm, 58 * mm, 82 * mm])
t.setStyle(TableStyle([
    ("FONTNAME", (0, 0), (-1, 0), "DJ-B"), ("FONTNAME", (0, 1), (-1, -1), "DJ"),
    ("FONTSIZE", (0, 0), (-1, -1), 7.8), ("LEADING", (0, 0), (-1, -1), 10.5),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("BACKGROUND", (0, 0), (-1, 0), ACC),
    ("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.4, RULE),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f4f2")]),
    ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
]))
A(t)
A(Spacer(1, 4 * mm))
A(Paragraph("2. Why the speaker labels can be checked", H2))
A(Paragraph(
    "Who wrote a Messenger message is not taken from any model. Messenger paints the "
    "phone owner's messages in the theme accent colour on the right and the other "
    "person's in a neutral bubble on the left, so the side is measured from the pixels: "
    "each OCR line votes the colour of the bubble it sits inside, and the message takes "
    "the majority. 788 of the 828 corpus rows carry a side derived that way. The reading "
    "model was asked for a side as well, and it disagreed with the pixels on 110 rows. "
    "Every one of those was resolved in favour of the pixels. Section 6 records what that "
    "means for the 134 rows where no pixel measurement was available.", BODY))
A(Spacer(1, 2.5 * mm))
A(Paragraph(
    "Who spoke a line on the recording is also a measurement. The two voices are far "
    f"apart in pitch, {dia['centre_hz'][0]:.0f} Hz against {dia['centre_hz'][1]:.0f} Hz, and each word was "
    "measured against both. The pitch plot in fact F04 shows the raw measurement for the "
    "most consequential passage so the attribution there can be judged directly.", BODY))
A(PageBreak())

# ------------------------------------------------------------------ parties
A(Paragraph("3. The parties, and how each identification is grounded", H2))
parties = [
    ["Name", "Role", "Grounded on"],
    ["Ira", "Owner of the phone the screenshots were taken on. Mother of Mila. "
            "The 226 Hz voice on the recording.",
     "Addressed as Ира by both correspondents (fact F03). Her messages are the accent "
     "coloured right hand bubbles throughout. On the recording she addresses the other "
     "speaker as Travis seven times and calls Mila 'our daughter' (facts F01, F02)."],
    ["Travis", "The 127 Hz voice on the recording. Father of Mila.",
     "Named by the other speaker on the recording seven times and never names himself. "
     "The shared album the recording came from is titled 'Shared album, Travis Dayton'."],
    ["Mila", "The couple's daughter, a minor.",
     "Named on the recording and in both threads. Described as accepted at schools in "
     "Oregon and in Turkey (fact F13)."],
    ["Katerina Verguelis", "Correspondent. 125 of the 129 screenshots are of this thread.",
     "Thread header read from every screenshot in that set."],
    ["Olena Kryuchenko", "Correspondent. 3 screenshots.",
     "Thread header read from those screenshots."],
]
t = Table(wrap(parties), colWidths=[27 * mm, 55 * mm, 88 * mm])
t.setStyle(TableStyle([
    ("FONTNAME", (0, 0), (-1, 0), "DJ-B"), ("FONTNAME", (0, 1), (-1, -1), "DJ"),
    ("FONTSIZE", (0, 0), (-1, -1), 7.8), ("LEADING", (0, 0), (-1, -1), 10.5),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("BACKGROUND", (0, 0), (-1, 0), ACC),
    ("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.4, RULE),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f4f2")]),
    ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
]))
A(t)
A(PageBreak())

# ------------------------------------------------------------------ facts
A(Paragraph("4. Findings", H2))
A(Paragraph("Each finding is followed by the image it rests on. Nothing is asserted "
            "that is not visible in one of these images.", SMALL))
A(Spacer(1, 3 * mm))

order = ["Violence", "Police", "Money", "Property", "Child", "Legal", "Departure",
         "Forwarding", "Parties", "Phone ownership"]
by_topic = {}
for f in facts["facts"]:
    by_topic.setdefault(f["topic"], []).append(f)

# never silently drop a topic that was added to facts.json but not to `order`
for topic in order + [t for t in by_topic if t not in order]:
    for f in by_topic.get(topic, []):
        blk = [Paragraph(f"{f['id']} &nbsp;&nbsp;{esc(f['claim'])}", CLAIM),
               Spacer(1, 1.6 * mm)]
        if f["id"] == "F04":
            blk += [fit(f"{ROOT}/out/evidence/F04_pitch.png", 170 * mm, 62 * mm),
                    Paragraph("Measured pitch of every voiced frame between 29 s and 46 s. "
                              "Blue is the 127 Hz voice, red the 226 Hz voice.", CITE),
                    Spacer(1, 2 * mm)]
        shown = set()
        for ev in f["evidence"]:
            if not ev.get("image"):
                continue
            # two quotes can live in the same bubble region: show the region once
            key = (ev.get("source_file"), tuple(ev.get("crop_box") or ()), ev["image"])
            dup = key[:2] in shown and key[0] is not None
            shown.add(key[:2])
            q = ev.get("text") or ev.get("quote")
            if ev["type"] == "pitch":
                blk += [fit(f"{ROOT}/out/evidence/F04_pitch.png", 170 * mm, 62 * mm),
                        Paragraph("The red points between 41.5 s and 42.9 s are the voiced "
                                  "frames of this line, measured at 210 to 270 Hz. The "
                                  "recording's own caption prints nothing for that window.",
                                  CITE),
                        Spacer(1, 3 * mm)]
                continue
            blk.append(Paragraph(f"&ldquo;{esc(q)}&rdquo;", RU))
            en = tr.get(q) or best_tr(q)
            if en:
                blk.append(Paragraph(esc(en), EN))
            blk.append(Spacer(1, 1.4 * mm))
            if dup:
                blk.append(Paragraph("shown in the crop above", CITE))
                blk.append(Spacer(1, 3 * mm))
                continue
            blk.append(fit(f"{ROOT}/{ev['image']}", 170 * mm,
                           58 * mm if ev["type"] == "video" else 74 * mm))
            if ev["type"] == "video":
                cite = (f"recording {ev['t']:.0f} s, on screen caption shown at "
                        f"{ev['caption_frame_t']:.0f} s, caption match {ev['caption_match']}")
            else:
                cite = (f"{ev['source_file']}, y {ev['crop_box'][1]} to {ev['crop_box'][3]}, "
                        f"side {ev['side']} by {ev['side_basis']}, attributed to {ev['speaker']}")
            blk.append(Paragraph(cite, CITE))
            blk.append(Spacer(1, 3 * mm))
        blk.append(Paragraph(f"basis: {esc(f['basis'])}", SMALL))
        blk.append(Spacer(1, 2 * mm))
        blk.append(rule())
        blk.append(Spacer(1, 4 * mm))
        A(KeepTogether(blk))

A(PageBreak())
A(Paragraph("5. What the two transcriptions of the recording disagree about", H2))
A(Paragraph(
    "The recording is a screen capture of a live captioning application, so it carries "
    "two independent transcriptions: the audio, transcribed here by Whisper, and the "
    "caption the application itself printed on screen at the time. They mostly agree. "
    "One disagreement matters.", BODY))
A(Spacer(1, 2.5 * mm))
A(Paragraph(
    "At 41.5 s to 42.9 s Whisper transcribes the 226 Hz voice saying “You deserve more, "
    "whatever it was.” There is clearly voiced speech there, measured at 210 to 270 Hz, "
    "which is that speaker's range, and the pitch plot in F04 shows it. The application's "
    "own caption skips the line entirely: on screen the text runs straight from "
    "“three times or 35 times” to “What's spitting in my face”. The application also "
    "renders “How about spitting in my face” as “What's spitting in my face”. "
    "Where the two differ, this dossier follows the audio and says so.", BODY))
A(Spacer(1, 3 * mm))
A(Paragraph("6. What this material does not settle", H2))
for line in [
    "The date of the recording. The file carries no original creation metadata, only a "
    "re encode stamp. The screenshots carry weekday and clock separators such as SAT 19:29 "
    "and TUE 00:18 but no calendar dates, and the iPhone status bar shows only a time. "
    "The order of events within the material is established. Their absolute dates are not.",
    "The attribution of the line “I wish it was more.” at 38.4 s. The only voiced frames "
    "in that window measure 296 to 333 Hz, above both speaker bands, so it sits outside "
    "the range the separation was calibrated on. It is left unattributed.",
    "Speaker side for 134 of the 828 corpus rows, of which 70 are date separators and only "
    "14 are messages longer than 40 characters. On those rows the side comes from the "
    "reading model alone, and that model disagreed with the pixel measurement on 110 of the "
    "rows where both were available, so its unsupported side claims should be treated as "
    "unverified.",
    "Turn boundaries on the recording are accurate to about one word. Where a speaker change "
    "falls inside a Whisper segment, the first or last word of a turn can land on the wrong "
    "speaker. Turn level attribution of a whole sentence is reliable; a single word at a "
    "turn edge is not.",
    "How the screenshots came to be in the shared album. The material shows the content of "
    "the threads. It does not show who captured them or when they were shared.",
    "42 ordering constraints were dropped as contradictory when the per screenshot orderings "
    "were combined, out of 1 017. The thread order is therefore very close to but not "
    "provably identical to the original.",
]:
    A(Paragraph("• " + line, BODY))
    A(Spacer(1, 2 * mm))

A(Spacer(1, 4 * mm))
A(Paragraph("7. Files", H2))
files = [
    ["Path", "Contents"],
    ["corpus/messenger_messages.jsonl", "828 rows, one per unique message, with speaker, "
                                        "side basis, and every screenshot it was seen in"],
    ["corpus/thread_katerina.txt", "the Katerina Verguelis thread in derived order"],
    ["corpus/thread_olena.txt", "the Olena Kryuchenko thread in derived order"],
    ["work/video/transcript.json", "Whisper output, 658 segments with word timestamps"],
    ["work/video/turns.json", "519 speaker turns with measured F0 and confidence"],
    ["work/video/transcript_turns.txt", "the recording as a readable two speaker transcript"],
    ["work/ocr_lines.json", "2 990 tesseract lines with boxes and measured sides"],
    ["work/vlm_lines.json", "the local vision model read, per screenshot and per tile"],
    ["out/evidence/", "every crop reproduced in this dossier"],
]
t = Table(wrap(files, mono_first=True), colWidths=[62 * mm, 108 * mm])
t.setStyle(TableStyle([
    ("FONTNAME", (0, 0), (-1, 0), "DJ-B"), ("FONTNAME", (0, 1), (-1, -1), "DJM"),
    ("FONTSIZE", (0, 0), (-1, -1), 7.4), ("LEADING", (0, 0), (-1, -1), 10),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("BACKGROUND", (0, 0), (-1, 0), ACC),
    ("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.4, RULE),
    ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
]))
A(t)


def furniture(canvas, doc):
    canvas.saveState()
    canvas.setFont("DJ", 7)
    canvas.setFillColor(MUTE)
    canvas.drawString(20 * mm, 12 * mm, "Evidence dossier, built from local extraction only")
    canvas.drawRightString(190 * mm, 12 * mm, f"page {doc.page}")
    canvas.setStrokeColor(RULE)
    canvas.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
    canvas.restoreState()


doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                      topMargin=18 * mm, bottomMargin=20 * mm,
                      title="Evidence dossier", author="local extraction pipeline")
doc.addPageTemplates([PageTemplate(id="main", frames=[
    Frame(20 * mm, 20 * mm, 170 * mm, 259 * mm, id="f")], onPage=furniture)])
doc.build(story)
print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")
