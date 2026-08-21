"""Render the case summary for counsel.

Deliberately text forward: the images live in the dossier, and counsel needs the
structure, the corroboration map and the open questions, with a pointer to the
exhibit rather than the exhibit itself. The one rule the document keeps
throughout is that the client's own account, what the material independently
shows, and what is only inferred are never allowed to blur into each other.
"""
import hashlib, json, os
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/out/Case_Summary_for_Counsel.pdf"
F = "/usr/share/fonts/truetype/dejavu"
for n, f in [("DJ", "DejaVuSans.ttf"), ("DJ-B", "DejaVuSans-Bold.ttf"),
             ("DJ-I", "DejaVuSans-Oblique.ttf"), ("DJM", "DejaVuSansMono.ttf")]:
    pdfmetrics.registerFont(TTFont(n, f"{F}/{f}"))

INK = colors.HexColor("#161616")
MUTE = colors.HexColor("#5b5b5b")
RULE = colors.HexColor("#c9c9c9")
ACC = colors.HexColor("#1f3f66")
WARN = colors.HexColor("#8a3324")


def st(name, **kw):
    b = dict(fontName="DJ", fontSize=9.4, leading=13.4, textColor=INK, alignment=TA_LEFT)
    b.update(kw)
    return ParagraphStyle(name, **b)


BODY = st("b")
SMALL = st("s", fontSize=8, leading=11, textColor=MUTE)
H1 = st("h1", fontName="DJ-B", fontSize=17, leading=21, spaceAfter=4)
H2 = st("h2", fontName="DJ-B", fontSize=11.5, leading=15, spaceBefore=12, spaceAfter=5,
        textColor=ACC)
H3 = st("h3", fontName="DJ-B", fontSize=9.8, leading=13, spaceBefore=7, spaceAfter=3)
QUOTE = st("q", fontSize=9.2, leading=13, leftIndent=9, textColor=colors.HexColor("#12335c"))
CELL = st("c", fontSize=7.9, leading=10.6)
CELLH = st("ch", fontName="DJ-B", fontSize=7.9, leading=10.6, textColor=colors.white)
CELLM = st("cm", fontName="DJM", fontSize=7.3, leading=10)


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace("\n", "<br/>"))


def P(t, s=BODY):
    return Paragraph(esc(t) if "<" not in t else t, s)


def bullets(items, s=BODY):
    return [Paragraph("• " + (esc(i) if "<" not in i else i), s) for i in items]


def table(data, widths, mono=(), header_colour=ACC):
    rows = []
    for i, row in enumerate(data):
        rows.append([Paragraph(esc(c), CELLH if i == 0 else (CELLM if j in mono else CELL))
                     for j, c in enumerate(row)])
    t = Table(rows, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), header_colour),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, RULE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f6f8")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    return t


def box(title, lines, colour=WARN):
    """A callout that can break across pages.

    An earlier version nested the bullets inside a single table cell, which
    reportlab cannot split, so a callout near the foot of a page pushed itself
    whole onto the next one and left half a page blank. Flowing paragraphs with
    a rule above and below give the same emphasis and break where they need to.
    """
    out = [Spacer(1, 2 * mm), hrule(colour, 1.1),
           Paragraph(esc(title), st("bt", fontName="DJ-B", fontSize=9.6, leading=13.4,
                                    textColor=colour, spaceBefore=3, spaceAfter=2))]
    out += bullets(lines, st("bx", fontSize=9.2, leading=13, leftIndent=4))
    out += [Spacer(1, 1.5 * mm), hrule(colour, 0.5), Spacer(1, 2 * mm)]
    return out


def hrule(c=RULE, h=0.6, w=170 * mm):
    t = Table([[""]], colWidths=[w], rowHeights=[h])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), c)]))
    return t


S = []
A = S.append

A(P("Case summary for counsel", H1))
A(P("Spain / Catalonia dissolution file. Prepared 21 August 2026 from the client's own "
    "material.", st("sub", fontSize=10.6, leading=14, textColor=MUTE)))
A(Spacer(1, 4 * mm))
S.extend(box("How to read this document", [
    "This is a factual summary, not legal advice. Nobody who prepared it is a lawyer, and "
    "no view is offered on the merits, on strategy or on any legal characterisation.",
    "Three kinds of statement are kept strictly apart and are labelled everywhere they appear: "
    "CLIENT STATEMENT is the client's own account and is untested; SHOWN BY THE MATERIAL is "
    "something visible in a screenshot or audible in the recording, with an exhibit reference; "
    "INFERRED is a reconstruction, with the reasoning given.",
    "Every SHOWN BY THE MATERIAL item has an exhibit reference of the form F.. into the "
    "companion document, Dossier_2026-08-21.pdf, where the same claim is printed beside the "
    "image it comes from.",
    "The section on material adverse to the client is not an oversight. It is there so counsel "
    "is not surprised by it.",
], colour=ACC))
A(Spacer(1, 4 * mm))

A(P("1. Parties, marriage and child", H2))
A(P("Taken from the client's existing dissolution file at ~/divorce-spain. Counsel should "
    "confirm every line against the originals; none of it is established by the new material.", SMALL))
A(Spacer(1, 2 * mm))
A(table([
    ["Item", "As recorded in the existing file"],
    ["Petitioner", "Travis Edward Dayton, born 9 November 1989, Oregon, United States citizen"],
    ["Respondent", "Irene Jessica Dayton, born 19 May 1978, Hungary. Maiden name Kryuchenko"],
    ["Marriage", "May 2020, Charleston County, South Carolina. Licence 2020ML0700406, apostilled"],
    ["Child", "Mila Elizabeth Dayton, born 27 September 2018, Hillsboro, Oregon. One minor child, "
              "aged 7"],
    ["Residence", "Castelldefels, Catalonia"],
    ["Forum already decided", "Spain / Catalonia. Florida abandoned for failing residency and UCCJEA"],
    ["Type already drafted", "Divorcio de mutuo acuerdo, judicial route mandatory because of the "
                             "minor child, with Ministerio Fiscal review"],
], [40 * mm, 130 * mm]))
A(Spacer(1, 2.5 * mm))
A(P("One identification is added by the new material. The respondent's maiden name is Kryuchenko, "
    "and the Oregon deed history in the existing file records the 2012 purchase by IRENE DAYTON "
    "and OLENA KRYUCHENKO. One of the two Messenger threads in the new material is with Olena "
    "Kryuchenko, and its content is a grandparent reporting on the child. On that basis Olena "
    "Kryuchenko appears to be the respondent's mother. INFERRED.", BODY))

A(P("2. Where the file stood before this material", H2))
A(P("Counsel should note the timing, because it is close.", BODY))
A(Spacer(1, 2 * mm))
A(table([
    ["Date", "Step"],
    ["18 June 2026", "Convenio regulador and plan de parentalidad drafted. Forum and mutuo acuerdo "
                     "route locked"],
    ["20 August 2026", "Property transfer agreement revised. Client releases his interest in both "
                       "United States properties to the respondent"],
    ["21 August 2026", "This material assembled: a 45 minute recording and 129 screenshots of the "
                       "respondent's Messenger threads"],
], [30 * mm, 140 * mm]))
A(Spacer(1, 3 * mm))
S.extend(box("Timing point for counsel to resolve", [
    "The file is drafted as an uncontested dissolution and, as of 20 August 2026, contemplates the "
    "client releasing his interest in both United States properties to the respondent.",
    "The material summarised here includes an allegation of assault by the respondent on the "
    "client, a police and medical intervention at the family home, and messages in which a third "
    "party coaches the respondent to stop communicating in writing.",
    "Whether the uncontested route and the property release remain the right posture is a "
    "decision for counsel. It is flagged here only because the two workstreams were running in "
    "the same week and appear not to have been considered together.",
    "The existing file already carries its own warning of voidable transfer exposure on the "
    "property release, against Capital One arrears, WGU and ASB tuition.",
    "The respondent was being advised, in writing, in the same period, not to let the client "
    "communicate with the child until he pays the debts AND signs all the houses over to her. Exhibit F25. Counsel should read that alongside the 20 August release.",
]))

A(P("3. The client's statement", H2))
A(P("CLIENT STATEMENT, given 21 August 2026, untested:", SMALL))
A(Spacer(1, 2 * mm))
A(Paragraph("&ldquo;On the night of the recording Irene punched me several times and spat in my "
            "face. The audio recording followed.&rdquo;", QUOTE))
A(Spacer(1, 3 * mm))
A(P("Counsel will want this expanded into a proper declaration. The material does not fix the "
    "date, so the client should be asked to state it, together with where in the home it "
    "happened, whether the child was present or awake, whether he sustained any visible injury, "
    "whether he sought or declined medical attention, whether anyone else was in the property, "
    "and what prompted him to begin recording.", BODY))

A(P("4. What the material shows about that night", H2))
A(P("Nothing below is the client's later account. It is what the recording and the screenshots "
    "contain.", SMALL))
A(Spacer(1, 2 * mm))
A(table([
    ["What", "Detail", "Exhibit"],
    ["The client says it, on the night",
     "31 s into the recording: \"I still want to get down to the number of how many times you hit "
     "me today. It's like, was it just three times or 35 times?\" At 43 s: \"How about spitting in "
     "my face?\" His voice is measured at 96 to 110 Hz throughout the passage. This is a prior "
     "consistent statement by the client, not independent support.", "F04"],
    ["The respondent does not deny it",
     "At 41.5 s she answers \"You deserve more, whatever it was.\" Voiced at 210 to 270 Hz, her "
     "range. This line is in the audio only. The captioning application running on the screen "
     "recorded nothing for that window, so it needs confirming by listening.", "F05"],
    ["Independent written support, two days later",
     "In the respondent's own Messenger thread, Katerina Verguelis writes to her: \"Somehow I do "
     "not see any bruises on him. What did you smack him with?\" The question treats a strike as "
     "already established between them. This is the strongest single item, because it is a third "
     "party writing to the respondent, in the respondent's own account, unprompted by the client.",
     "F06"],
    ["And in the same exchange",
     "\"He is afraid of you, by the way.\" Then: \"Well, or he is afraid of the camera.\"", "F07"],
], [38 * mm, 116 * mm, 16 * mm]))

A(P("5. The second incident: police and medical attendance", H2))
A(P("This emerged from the material and appears not to be in the existing file. It is later than "
    "the assault allegation. All of it is the respondent's own writing, or her friend's, in her "
    "own thread.", BODY))
A(Spacer(1, 2 * mm))
A(table([
    ["Source", "What is written", "Exhibit"],
    ["Respondent, to the client, pasted into her friend's thread",
     "\"The police and the doctors frightened us so much. I did not believe that it was you who "
     "called the police and the doctors. Why, Travis? I am your wife and you call the police on "
     "me? And doctors who for some reason want to take me to hospital for an hour to check "
     "something?\"", "F21"],
    ["Respondent, later",
     "\"I do not remember anything, but the police, who themselves forced the doors of our house "
     "and came in with doctors, were at our house for 2.5 hours.\"", "F21"],
    ["Respondent, again",
     "\"He wanted peace, he even called the police on his wife.\"", "F21"],
    ["Respondent, message headed 16 August",
     "\"Everything is not as I wanted. I am not answerable for myself. Cops in the house and "
     "doctors. A frightened Mila. The pills fog my brain. I almost do not understand who I am or "
     "where I am.\"", "F23"],
    ["Katerina Verguelis, same night",
     "\"Ira, do not write or say anything to him, he will record everything, distort it and use it "
     "against you. He already tried to put you in the madhouse forever today. He has no brakes.\"",
     "F22"],
], [34 * mm, 120 * mm, 16 * mm]))
A(Spacer(1, 3 * mm))
S.extend(box("What follows from section 5", [
    "There is very likely a police record. In Catalonia that means a Mossos d'Esquadra atestado, "
    "and if health services attended there will be a SEM record and possibly a parte de lesiones. "
    "None of it is in the file. Counsel should decide whether and how to obtain it.",
    "The child was present and is described by the respondent herself as frightened.",
    "The respondent puts in writing that she was medicated to the point of not knowing who or "
    "where she was, and separately that she is not answerable for herself.",
    "The respondent's friend describes the client's conduct that night as an attempt to have the "
    "respondent committed. Counsel should expect that characterisation to be advanced.",
    "The client should be asked for his own account of this night as well, since the material only "
    "carries the other side's version of it.",
]))

A(P("5b. The child appears to have been taken to Oregon, and it looks planned", H2))
A(P("This is the most consequential thing in the material and it is not in the existing file "
    "at all. The sequence below is in the respondent's own thread, in her friend's words, and "
    "then in the client's own forwarded message.", BODY))
A(Spacer(1, 2 * mm))
A(table([
    ["Order", "What is written", "Exhibit"],
    ["Before departure", "Katerina: \"Irochka, think of something so that he cannot take you or "
                         "Mila by force from the airport!!!!\"", "F28"],
    ["Before departure", "Katerina: \"No contact with him, no letters, do you hear??\" and "
                         "\"Do not buy internet so there is no temptation to write to him!\"", "F22"],
    ["On the move", "Katerina: \"**Not a sound to him until you arrive in Oregon**, and there too "
                    "wait at least two or three days.\"", "F27"],
    ["Standing advice", "Katerina: \"In your place I would not let him communicate with Mila "
                        "either, until he pays off the debts and signs all the houses over to you.\"",
     "F25"],
    ["After", "The client's own message, reproduced in her thread: \"I need some information. The "
              "best source is you and the police. **Because I do not know where my daughter is, "
              "it makes it a legal matter.**\"", "F29"],
    ["Her own view", "Irene to Katerina: \"Katya, with a case like this he really will take Mila "
                     "from me.\"", "F30"],
], [30 * mm, 124 * mm, 16 * mm]))
S.extend(box("What follows from section 5b", [
    "Counsel should establish immediately where the child is, on what date she left Spain, on "
    "what document, and whether the client consented in writing to the removal.",
    "The child was habitually resident in Catalonia and the client holds parental responsibility. "
    "Whether the removal was lawful is counsel's question, not ours, but the timing matters and it "
    "is time sensitive.",
    "The advice to stay silent until arrival, and then for a further two or three days, and the "
    "concern about the airport, all pre-date the client's message saying he does not know where "
    "his daughter is.",
    "The same adviser links restoring contact to payment of debts and transfer of the houses. That "
    "is exhibit F25 and it sits four days from the 20 August property release.",
]))

A(P("5c. The recording is already in the other side's hands and already under attack", H2))
A(P("Counsel should not assume the recording is a surprise the client is holding. The respondent "
    "and her friend have it, have listened to it, and have prepared a line of attack on it in "
    "writing.", BODY))
A(Spacer(1, 2 * mm))
A(table([
    ["What is written", "Exhibit"],
    ["Katerina: \"I managed to dig through the ChatGPT chat and I found how to download this file "
     "he recorded you on. The file downloaded with its original name, as it was.\"", "F26"],
    ["Katerina: \"By the way about the audio, it was edited 6 times, and there is no proof on it "
     "that you knew you were being recorded.\"", "F26"],
    ["Katerina: \"Yes, it is about 40 minutes, with 6 cut out pieces, obviously where he speaks, "
     "or something that would show him in a bad light.\"", "F25"],
    ["Irene: \"He was recording all of this on his phone.\"", "F26"],
    ["Katerina suggests a third party check both phones for tracking software, saying he could "
     "find them by geolocation even switched off.", "F34"],
], [154 * mm, 16 * mm], header_colour=WARN))
S.extend(box("Integrity point the client must deal with now", [
    "Two allegations are on the table: that the audio was edited, and that the respondent did not "
    "know she was being recorded.",
    "The file analysed for this summary is 45 minutes 49 seconds and its container carries a "
    "re-encode stamp, not an original capture stamp. It was retrieved from a Google Photos shared "
    "album. That is not the same thing as the original file off the device.",
    "The client should locate and preserve the ORIGINAL file on the original device, untouched, "
    "along with its file dates, and give counsel the whole thing rather than any export of it. If "
    "any portion was ever trimmed or shared in trimmed form, counsel needs to know before the "
    "other side says so.",
    "On the second allegation, the respondent's own friend writes \"he will record everything\", "
    "which goes to what the respondent knew and when. Exhibit F22.",
]))

A(P("5d. A prior court proceeding is referred to and is not in the file", H2))
for b in bullets([
    "Irene: \"Once I was a witness in a court case defending your reputation.\" F33.",
    "Katerina: \"When I think that you stood in court and gave testimony so that he would be "
    "granted amnesty, and he drove you to the point where you began having delirium and you hit "
    "your head against...\" F33.",
    "Neither the proceeding nor its outcome appears anywhere in the existing dissolution file. "
    "Counsel should ask the client what this refers to before the other side raises it.",
]):
    A(b)
A(Spacer(1, 3 * mm))

A(P("6. Chronology", H2))
A(P("The material carries no calendar dates except one the respondent typed herself. Everything "
    "else is weekday and clock separators. The reconstruction below is INFERRED from the order of "
    "the messages and that single anchor, and the client should confirm the dates.", SMALL))
A(Spacer(1, 2 * mm))
A(table([
    ["When", "What", "Basis"],
    ["On or about Mon 10 / Tue 11 Aug 2026, night",
     "The alleged assault, then the 45 minute recording", "INFERRED. The recording precedes the "
     "respondent's Tue 00:18 report of its outcome to Katerina"],
    ["Tue 11 Aug 2026, 00:18 onwards",
     "The respondent tells Katerina she forced the credit card paid so she can buy a ticket for "
     "\"this Saturday\". Katerina asks what she hit him with", "SHOWN, F18 and F06"],
    ["Tue 11 to Wed 12 Aug 2026",
     "Extended discussion of leaving, the child, support and the properties", "SHOWN, F14 to F17"],
    ["Sat 15 / Sun 16 Aug 2026",
     "Police and medical attendance at the home. Respondent medicated. Katerina tells her to stop "
     "writing to the client", "SHOWN, F21 to F23. Date from the respondent's own \"16 August\" heading"],
    ["Later, undated",
     "The respondent screenshots the client's private WhatsApp messages and forwards them to "
     "Katerina, who reacts and mocks them", "SHOWN, F20"],
    ["20 Aug 2026", "Property transfer agreement revised in the client's file", "File record"],
    ["21 Aug 2026", "Material assembled and this summary prepared", "File record"],
], [34 * mm, 84 * mm, 52 * mm]))

A(P("7. The child", H2))
A(Spacer(1, 1 * mm))
for h, items in [
    ("Positions on the recording", [
        "The respondent: \"she's our daughter not mine\", and \"of course I will take Mila with me "
        "to secure her future\". SHOWN, F02.",
        "The respondent: \"I cannot leave her next to you, because what is she going to eat, where "
        "is she going to go\". SHOWN.",
        "The client, on schooling: \"my plan A is to communicate with the ASB, set up a payment "
        "plan and get her able to finish off the year ... and if all three fail then we have Turkey "
        "lined up\". SHOWN, F13.",
        "The respondent: \"she's accepted in school in Oregon, she's accepted in school in Turkey\". "
        "SHOWN, F13.",
        "A debt of thirty thousand dollars already incurred at the child's school is put to the "
        "client, against an offer of thirty dollars. SHOWN, F13a."]),
    ("Positions in the Messenger threads", [
        "The respondent: \"I am afraid to leave Mila with him.\" SHOWN, F24.",
        "Katerina: \"I am not a fan of the plan to leave Mila with him either ... I am plainly "
        "afraid that he will not give her back to you, out of revenge even.\" SHOWN, F24.",
        "Katerina, on support: \"So it is very simple: no child support, no Mila.\" SHOWN, F16.",
        "Katerina: \"Then both of you go to the States and formalise the divorce and the child "
        "support there.\" The respondent replies that from another country it is impossible to "
        "enforce collection, and that she does not count on it. SHOWN, F16 and F17.",
        "The respondent: \"I would take her, but I have neither money nor work\", and \"I do not "
        "even have a car to drive her to school.\" SHOWN, F14."]),
    ("What counsel may want to draw from this", [
        "Three competing jurisdictions for the child's schooling are live in the same fortnight: "
        "Catalonia, Oregon and Turkey. Relocation is being actively discussed by the respondent "
        "with a third party.",
        "The respondent's friend links contact with the child to payment. That link is stated "
        "twice.",
        "Both sides record concern about the child being left with the other."]),
]:
    A(P(h, H3))
    for b in bullets(items):
        A(b)
    A(Spacer(1, 1.5 * mm))

A(P("8. Financial matters raised on the recording", H2))
A(P("Figures are given with their corroboration status, because the recording carries two "
    "independent transcriptions and they do not agree everywhere. Where both the audio and the "
    "captioning application on screen show a figure it is marked corroborated.", SMALL))
A(Spacer(1, 2 * mm))
A(table([
    ["Figure", "Context", "Status"],
    ["$8,000", "Asserted by the respondent to be the client's balance. Disputed by him", "Corroborated"],
    ["$3,500", "Demanded by the respondent", "Corroborated"],
    ["$3,000", "Refused by the client: \"you're not getting $3,000\"", "Corroborated"],
    ["$1,600", "Price the respondent puts on her ticket, with a payment plan for the credit card",
     "Corroborated"],
    ["$30,000", "Debt already incurred at the child's school, put to the client", "Corroborated"],
    ["$1,000 and $500", "Sent by the client a couple of days before, and in cash on the day",
     "Corroborated"],
    ["$1,000 to Turkey, $1,200 to a credit card",
     "The client's itemisation of what was already sent", "Corroborated"],
    ["$4,000", "The headline sum demanded", "NOT corroborated. The audio transcription hears "
                                            "\"four thousand\" twice. The captioning application "
                                            "renders the same phrase as \"for thousands\", \"for "
                                            "sales\" and \"for cells\" in three places. Confirm by "
                                            "listening at 70.5 s and 795.9 s"],
], [26 * mm, 74 * mm, 70 * mm]))
A(Spacer(1, 3 * mm))
A(P("Other financial content, all SHOWN:", H3))
for b in bullets([
    "The client expects funds from a French company on the 15th. F11.",
    "The client refuses to transfer the sums demanded and points the respondent to legal remedies: "
    "\"you do have other tools that you could sue me\", \"you have all the legal means to freeze my "
    "account\". F10.",
    "Two properties in the United States are discussed. The respondent: \"none of these properties "
    "can be sold without you\". The client: \"I will sign a piece of paper right now saying that I "
    "hand over the properties.\" F12.",
    "The respondent states she has been buying groceries on her own credit card because the other "
    "card does not work.",
    "The respondent states the client owes money to her mother.",
    "In the Messenger thread the respondent writes that the client will file bankruptcy against the "
    "houses.",
]):
    A(b)

A(P("9. Material adverse to the client", H2))
A(P("All of the following is on the recording, in the client's own voice, at high attribution "
    "confidence. Counsel should assume the respondent has or can obtain the same recording, and "
    "in any event was present for it.", BODY))
A(Spacer(1, 2 * mm))
A(table([
    ["At", "Said by the client"],
    ["502 s", "\"It's not going to happen\", on paying the credit card. Repeated at 1395 s"],
    ["541 s", "\"you do have other tools that you could sue me\""],
    ["1104 s", "\"you have all the legal means to freeze my account\""],
    ["1372 s", "\"I will be very happy when you're gone\""],
    ["1878 s", "\"you have a diagnosis, the best thing for you to do is execute it according to the "
               "way you feel\""],
    ["1966 s", "\"We'll talk tomorrow at 4.30 is the next time that I have available for you\""],
    ["2218 s", "\"you're almost 50 years old, you cannot waste any more time\""],
    ["2599 s", "\"Figure it out\", repeatedly, on the respondent's request for help booking a ticket"],
], [16 * mm, 154 * mm], header_colour=WARN))
A(Spacer(1, 2.5 * mm))
A(P("And from the respondent's side, which counsel should expect to be put in evidence:", BODY))
for b in bullets([
    "The respondent's account that the client called police and doctors on her and, on her friend's "
    "characterisation, tried to have her committed. F21, F22.",
    "The respondent's allegations of unmet financial responsibility, a lost school backpack, "
    "unanswered calls and debts created during the marriage.",
    "The client's own conciliatory WhatsApp messages, which the respondent screenshotted and "
    "forwarded. They are affectionate in tone and were sent after the events above. Counsel should "
    "know they exist and are already circulating. F20.",
]):
    A(b)

A(P("10. Evidence inventory", H2))
A(table([
    ["Exhibit", "What it is", "Integrity"],
    ["Recording", "45 min 49 s, 1280 x 720, AAC stereo. A screen capture of a live captioning "
                  "application running during the conversation, so it carries both the room audio "
                  "and the application's own on screen transcript",
     "SHA256 7b31ce8acc6cee07... Retrieved from a Google Photos shared album titled Shared album, "
     "Travis Dayton"],
    ["Screenshots", "129 iPhone PNG files, 1320 x 2868, of two Facebook Messenger threads on the "
                    "respondent's phone: Katerina Verguelis (125) and Olena Kryuchenko (3)",
     "SHA256 per file in corpus/MANIFEST.json. Archive SHA256 f04b0eda309fde7c..."],
    ["Transcript", "658 segments with word level timestamps, produced locally by faster whisper "
                   "large v3", "corpus/MANIFEST.json"],
    ["Speaker turns", "519 turns, each with the measured fundamental frequency of its words and a "
                      "confidence score", "corpus/MANIFEST.json"],
    ["Message corpus", "828 unique messages, deduplicated across overlapping screenshots, each "
                       "carrying every screenshot it appeared in", "corpus/MANIFEST.json"],
    ["Dossier", "26 pages. Each claim printed beside the crop of the screenshot or the frame of the "
                "recording it rests on", "out/Dossier_2026-08-21.pdf"],
    ["Database", "LanceDB database IreneDivorce in the Deathstar-Lakehouse: the 129 screenshots with their bytes and hashes, 2 990 OCR lines with boxes and measured sides, 828 messages, 658 transcript segments, 519 speaker turns, 1 113 4096-dimensional embeddings and 1 170 derived tags",
     "lance/IreneDivorce, per table row counts in corpus/MANIFEST.json"],
], [24 * mm, 78 * mm, 68 * mm]))
A(Spacer(1, 3 * mm))
A(P("Method, in case authenticity is challenged", H3))
for b in bullets([
    "All extraction ran on the client's own hardware. No part of the material was sent to any "
    "external service.",
    "No image was altered. Crops in the dossier are cuts from the original PNG at full resolution, "
    "and the pixel coordinates of every crop are printed beneath it.",
    "Speaker attribution in the Messenger threads is measured, not assigned by judgement. The "
    "application paints the phone owner's messages in the theme accent colour on the right and the "
    "other person's in a neutral bubble on the left, so each line of recognised text votes the "
    "colour of the bubble it sits inside. 788 of 828 messages carry a side derived that way.",
    "Speaker attribution on the recording is also measured. The two voices sit at 127 Hz and 226 "
    "Hz and every word was measured against both. The dossier prints the raw pitch measurement for "
    "the passage that matters.",
    "The original zip archive, the original video file and the unmodified screenshots are all "
    "retained and should not be deleted, re-saved or re-exported.",
    "Findings were not gathered by reading for what supported a theory. Every message and every turn was passed once through a local model against a fixed list of categories, so a category with nothing in it means nothing was found, not that nobody looked. Those labels are an index only. Nothing in this summary rests on a label; every quoted line was read back off the screenshot.",
]):
    A(b)

A(P("11. Questions for counsel", H2))
A(P("Listed as questions because they are counsel's to answer, not ours.", SMALL))
A(Spacer(1, 2 * mm))
for b in bullets([
    "Does the uncontested route survive an allegation of assault by the respondent, and does the "
    "client wish it to?",
    "Should the 20 August property release proceed on its current terms, given both the allegation "
    "and the voidable transfer exposure the file already flags?",
    "Which track applies where the complainant is the husband? The client should be told plainly "
    "whether his complaint would run through the ordinary criminal courts rather than the "
    "specialised violence jurisdiction, and what that means for timing and for the family "
    "proceedings.",
    "Is a recording made by a participant in his own conversation admissible here, and does it "
    "change anything that the other party may not have known it was running? Note that the "
    "respondent's friend writes \"he will record everything\", which suggests the respondent was "
    "on notice at least by that date.",
    "Should the police and medical records from the night of 15 or 16 August be requested, and by "
    "whom? They are not currently in the file.",
    "What is the client's exposure from the messages in section 9?",
    "Does anything in the material bear on the relocation question, given three jurisdictions are "
    "in play for the child's schooling within one fortnight?",
    "A second archive of 266 further screenshots from 20 August 2026 has not been processed. "
    "Should it be?",
]):
    A(b)

A(P("12. What is needed from the client", H2))
for b in bullets([
    "A signed declaration on the night of the alleged assault: date, place, sequence, whether the "
    "child was present, injuries, whether medical attention was sought or declined, and what "
    "prompted the recording.",
    "A separate account of the night the police and doctors attended, from his side.",
    "Confirmation of the dates in section 6, which are reconstructed and not established.",
    "Confirmation of the $4,000 figure by listening to the recording at 70.5 s and 795.9 s.",
    "Whether he reported the assault to anyone at the time: police, a doctor, a friend, a message "
    "to a third party. Any such contemporaneous mention would be worth far more than the material "
    "assembled here.",
    "Whether he has photographs of any injury.",
    "Whether he consents to the WhatsApp messages in F20 being disclosed, since they are already "
    "circulating.",
    "An up to date asset and liability schedule, and the current status of the Capital One arrears, "
    "WGU and ASB tuition items already flagged in the file.",
]):
    A(b)

A(Spacer(1, 6 * mm))
A(P("Prepared from the client's own material by an automated extraction pipeline run entirely on "
    "the client's hardware. It contains no legal advice and no legal conclusion. Every factual "
    "claim marked SHOWN is reproduced beside its source image in Dossier_2026-08-21.pdf.", SMALL))


def furniture(canvas, doc):
    canvas.saveState()
    canvas.setFont("DJ", 7)
    canvas.setFillColor(MUTE)
    canvas.drawString(20 * mm, 12 * mm, "Case summary for counsel  ·  not legal advice  ·  "
                                        "prepared 21 August 2026")
    canvas.drawRightString(190 * mm, 12 * mm, f"page {doc.page}")
    canvas.setStrokeColor(RULE)
    canvas.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
    canvas.restoreState()


doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                      topMargin=18 * mm, bottomMargin=20 * mm,
                      title="Case summary for counsel", author="local extraction pipeline")
doc.addPageTemplates([PageTemplate(id="m", frames=[
    Frame(20 * mm, 20 * mm, 170 * mm, 259 * mm, id="f")], onPage=furniture)])
doc.build(S)
print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")
