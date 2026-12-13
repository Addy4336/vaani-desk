"""Fixed sentences (Gujarati, Hindi, English) for the moments that must be exact (read-back and confirmation); the LLM speaks them word for word.

An LLM that composes these itself gets the date, the time or the grammar wrong now and then, and a wrong read-back is a wrong booking.
Hindi avoids verbs that carry the speaker's gender ("कर सकती/सकता हूँ"), because the voice can be male or female.
"""

from datetime import date

_MONTH = {
    "gu": ["", "જાન્યુઆરી", "ફેબ્રુઆરી", "માર્ચ", "એપ્રિલ", "મે", "જૂન", "જુલાઈ", "ઑગસ્ટ", "સપ્ટેમ્બર", "ઑક્ટોબર", "નવેમ્બર", "ડિસેમ્બર"],
    "hi": ["", "जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "en": ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
}
_HOUR = {  # index = hour % 12
    "gu": ["બાર", "એક", "બે", "ત્રણ", "ચાર", "પાંચ", "છ", "સાત", "આઠ", "નવ", "દસ", "અગિયાર"],
    "hi": ["बारह", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस", "ग्यारह"],
}

def _part(h: int) -> int:
    return 0 if h < 12 else 1 if h < 16 else 2 if h < 20 else 3  # morning, afternoon, evening, night


def _clock(h: int, m: int, lang: str) -> str:
    """Spoken time without the particle: on the hour, quarter and half hour in the usual words; any other minute as 'N minutes past'."""
    cur, nxt = _HOUR[lang][h % 12], _HOUR[lang][(h + 1) % 12]
    if lang == "hi":
        return {0: f"{cur} बजे", 15: f"सवा {cur} बजे", 45: f"पौने {nxt} बजे", 30: f"{ {1: 'डेढ़', 2: 'ढाई'}.get(h % 12) or 'साढ़े ' + cur } बजे"}.get(m, f"{cur} बजकर {m} मिनट")
    return {0: f"{cur} વાગ્યે", 15: f"સવા {cur} વાગ્યે", 45: f"પોણા {nxt} વાગ્યે", 30: f"{ {1: 'દોઢ', 2: 'અઢી'}.get(h % 12) or 'સાડા ' + cur } વાગ્યે"}.get(m, f"{cur} વાગીને {m} મિનિટે")


def _when(day: str, slot: str, today: str, lang: str = "gu") -> str:
    d = date.fromisoformat(day)
    delta = (d - date.fromisoformat(today)).days
    h, m = (int(x) for x in slot.split(":"))
    if lang == "en":
        when = "today" if delta == 0 else "tomorrow" if delta == 1 else f"on {_MONTH['en'][d.month]} {d.day}"
        return f"{when} at {h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"
    if lang == "hi":
        when = "आज" if delta == 0 else "कल" if delta == 1 else f"{d.day} {_MONTH['hi'][d.month]} को"
        part = ("सुबह", "दोपहर", "शाम", "रात")[_part(h)]
        return f"{when} {part} {_clock(h, m, 'hi')}"
    when = "આજે" if delta == 0 else "કાલે" if delta == 1 else f"{d.day} {_MONTH['gu'][d.month]}ના રોજ"
    part = ("સવારે", "બપોરે", "સાંજે", "રાત્રે")[_part(h)]
    return f"{when} {part} {_clock(h, m, 'gu')}"


def read_back(name: str, service: str, day: str, slot: str, today: str, lang: str = "gu") -> str:
    when = _when(day, slot, today, lang)
    if lang == "hi":
        return f"तो {name}, {service} के लिए {when} बुकिंग रखूँ? हाँ कहेंगे तो पक्का कर दूँ।"
    if lang == "en":
        return f"So {name}, a booking for {service} {when}. Shall I confirm it? Say yes and I will."
    return f"તો {name}, {service} માટે {when} અપોઇન્ટમેન્ટ રાખું? હા કહેશો તો પાક્કું કરી દઉં."


def confirmed(name: str, service: str, day: str, slot: str, today: str, lang: str = "gu") -> str:
    """The confirmation repeats what was booked, so a mis-heard detail is caught by the caller."""
    when = _when(day, slot, today, lang)
    if lang == "hi":
        return f"ठीक है {name}, {service} के लिए {when} बुकिंग पक्की हो गई है। और कुछ मदद चाहिए?"
    if lang == "en":
        return f"Done, {name}: {service} {when} is booked. Anything else I can help with?"
    return f"બરાબર {name}, {service} માટે {when} અપોઇન્ટમેન્ટ પાક્કી થઈ ગઈ છે. બીજું કંઈ મદદ કરી શકું?"


def slot_passed(lang: str = "gu") -> str:
    if lang == "hi":
        return "माफ़ कीजिए, वह समय अब निकल चुका है, इसलिए बुकिंग नहीं हुई। कोई और समय बताऊँ?"
    if lang == "en":
        return "Sorry, that time has just passed, so the booking was not made. Shall I find another time?"
    return "માફ કરશો, એ સમય હવે વીતી ગયો છે, એટલે અપોઇન્ટમેન્ટ થઈ નથી. બીજો સમય જોઈએ?"
