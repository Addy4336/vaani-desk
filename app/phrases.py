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
        clock = f"साढ़े {_HOUR['hi'][h % 12]}" if m == 30 else _HOUR["hi"][h % 12]  # shortcut: slots are on the hour or half hour
        return f"{when} {part} {clock} बजे"
    when = "આજે" if delta == 0 else "કાલે" if delta == 1 else f"{d.day} {_MONTH['gu'][d.month]}ના રોજ"
    part = ("સવારે", "બપોરે", "સાંજે", "રાત્રે")[_part(h)]
    clock = f"સાડા {_HOUR['gu'][h % 12]}" if m == 30 else _HOUR["gu"][h % 12]  # shortcut: slots are on the hour or half hour
    return f"{when} {part} {clock} વાગ્યે"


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
