"""Code rules on what the model may say in one reply, because a prompt alone does not hold them.

* One question per reply: a small model sometimes asks for the name, asks again and then asks for the day in one breath,
  so the caller's answer to the first is talked over.
* A booking call speaks for itself (the tool returns the exact sentence), so the model's own words beside it are dropped:
  otherwise the caller hears the read-back twice.
* Nothing false is promised: no call back or message (nothing delivers one), and "booked" only after a booking was saved.
* The closing line is said in the call's language (another language also means another voice).
"""

from __future__ import annotations

import re

from app import phrases
from app.hangup import is_closing
from app.lang import dominant

BOOKING_CALLS = {"propose_booking", "confirm_booking"}

# shortcut: word patterns for the three call languages, not understanding. Extend them when a call log shows a new wording.
_PROMISE = re.compile(
    r"(પાછ\S*|સામેથી|પછી) *(ફોન|કોલ|કૉલ)|(ફોન|કોલ|કૉલ) *(પાછ|કરીશ|કરશે|આવશે)|(મેસેજ|સંદેશ\S*) *(પહોંચાડ|આપી|લખી|મોકલ)"
    r"|(SMS|એસએમએસ|વોટ્સએપ) *(પણ )?(મોકલ|કરીશ|આવશે)"
    r"|(वापस|बाद में) *(फ़?ोन|कॉल)|(फ़?ोन|कॉल) *(करेंगे|करेगा|करेगी|करूँग|आएगा)|(संदेश|मैसेज)\S* *(पहुँच|पहुंच|दे |भेज|लिख)"
    r"|call(ed)? +(you +)?back|\b(we|they|someone|the clinic|the doctor)( will|'ll) +call|get back to you"
    r"|pass +(on +)?(your|the|this|a) +message|(take|note) +(down +)?(your +|a +)message|send +(you +)?an? +(message|sms|whatsapp|confirmation)",
    re.IGNORECASE)
_BOOKED = re.compile(
    r"(પાક્ક\S*|બુક|કન્ફર્મ|નોંધ\S*) *(થઈ|થઇ|કરી) *(ગઈ|ગઇ|ગયું|ગયો|દીધ|છે)"
    r"|(पक्क\S*|बुक|कन्फ़?र्म|दर्ज) *(हो|कर) *(गई|गयी|गया|दी |दिया|चुक)"
    r"|\b(is|has been|have|i've|it's|you're|you are|all) +(now +)?(booked|confirmed)\b",
    re.IGNORECASE)
_TAKEN = re.compile(r"સમય|સ્લોટ|પહેલેથી|समय|स्लॉट|पहले से|\b(time|slot|already)\b", re.IGNORECASE)  # "that time is booked" is not a claim
_DENIAL = re.compile(r"નથી|નહીં|नहीं|\bnot\b|\bcannot\b|can't", re.IGNORECASE)


def one_question(text: str) -> str:
    """The reply up to and including its first question, without the runs of dots models sometimes pad with."""
    text = re.sub(r"\.{2,}|…", ".", text)
    cut = text.find("?")
    return text if cut < 0 else text[: cut + 1]


# A clock time written in digits on the 24-hour clock ("14 વાગ્યો", "17:00"), with any part-of-day word before it.
# 1:00 to 7:59 is left alone: it could be either half of the day. So is a time that already says AM or PM.
_CLOCK = re.compile(
    r"(?:(?:સવારે|બપોરે|સાંજે|રાત્રે|सुबह|दोपहर|शाम|रात) +)?"
    r"(?<![\d:])(?:(1[3-9]|2[0-3])(?::([0-5]\d))? *(?:વાગ[્ય]\S*?|बजे)(?=[\s.,?!।]|$)"
    r"|(0?[89]|1\d|2[0-3]):([0-5]\d)(?!\d)(?! *[AaPp]\.?[Mm]\b)(?: *(?:વાગ્\S*?|बजे)(?=[\s.,?!।]|$))?)")


def spoken_clock(text: str, lang: str) -> str:
    """Digit times as the words a person says, so no caller hears "14 o'clock"."""
    return _CLOCK.sub(lambda m: phrases.spoken_time(f"{int(m[1] or m[3])}:{int(m[2] or m[4] or 0):02d}", lang), text)


def honest(text: str, lang: str, booked: bool) -> str:
    """The reply with any false promise replaced, and the closing line in the call's language."""
    if is_closing(text) and "?" not in text and dominant(text, "") != dominant(phrases.closing(lang), ""):
        text = phrases.closing(lang)
    sentences = []
    for sentence in re.split(r"(?<=[.!?।]) +", text):
        if not sentence.endswith("?") and not _DENIAL.search(sentence):
            if _PROMISE.search(sentence):
                sentence = phrases.no_callback(lang)
            elif not booked and _BOOKED.search(sentence) and not _TAKEN.search(sentence):
                sentence = phrases.not_booked(lang)
        if sentence not in sentences:
            sentences.append(sentence)
    return " ".join(sentences)


async def guard(stream, check=None):
    """Hold a reply until the model finishes it (short replies: a fraction of a second), then apply the rules.
    Whether a tool call follows the words is only known at the end, and spoken words cannot be taken back.
    `check` is the call's own rule on the words (BookingTools.check_reply)."""
    chunks = [chunk async for chunk in stream]
    deltas = [c.choices[0].delta for c in chunks if c.choices and c.choices[0].delta]
    booking = any(t.function and t.function.name in BOOKING_CALLS for d in deltas for t in d.tool_calls or [])
    text = "" if booking else one_question("".join(d.content or "" for d in deltas))
    if check and text:
        text = check(text)
    for delta in deltas:
        if delta.content:
            delta.content, text = text or None, ""
    for chunk in chunks:
        yield chunk
