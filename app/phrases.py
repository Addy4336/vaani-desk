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


def _date(day: str, today: str, lang: str) -> str:
    d = date.fromisoformat(day)
    delta = (d - date.fromisoformat(today)).days
    if lang == "en":
        return "today" if delta == 0 else "tomorrow" if delta == 1 else f"on {_MONTH['en'][d.month]} {d.day}"
    if lang == "hi":
        return "आज" if delta == 0 else "कल" if delta == 1 else f"{d.day} {_MONTH['hi'][d.month]} को"
    return "આજે" if delta == 0 else "કાલે" if delta == 1 else f"{d.day} {_MONTH['gu'][d.month]}ના રોજ"


def spoken_time(slot: str, lang: str) -> str:
    h, m = (int(x) for x in slot.split(":"))
    if lang == "en":
        return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"
    if lang == "hi":
        return f"{('सुबह', 'दोपहर', 'शाम', 'रात')[_part(h)]} {_clock(h, m, 'hi')}"
    return f"{('સવારે', 'બપોરે', 'સાંજે', 'રાત્રે')[_part(h)]} {_clock(h, m, 'gu')}"


def _when(day: str, slot: str, today: str, lang: str = "gu") -> str:
    return f"{_date(day, today, lang)}{' at' if lang == 'en' else ''} {spoken_time(slot, lang)}"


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


def free_times(free: list[str], day: str, today: str, lang: str = "gu", taken: bool = False) -> str:
    """The free times, each as it is spoken, ending in the question of which one."""
    if not free:
        return {"hi": "उस दिन कोई समय खाली नहीं है। कोई और दिन बताऊँ?", "en": "There is no free time that day. Would another day suit you?"}.get(
            lang, "એ દિવસે કોઈ સમય ખાલી નથી. બીજો કોઈ દિવસ ફાવશે?")
    listed = f"{_date(day, today, lang)} {', '.join(spoken_time(slot, lang) for slot in free)}"
    if taken:
        listed = {"hi": "वह समय खाली नहीं है। ", "en": "That time is not free. "}.get(lang, "એ સમય ખાલી નથી. ") + listed
    if lang == "hi":
        return f"{listed} खाली है। आपको कौन सा समय ठीक रहेगा?"
    if lang == "en":
        return f"Free {listed}. Which time would you like?"
    return f"{listed} ખાલી છે. તમને કયો સમય ફાવશે?"


def closing(lang: str = "gu") -> str:
    return {"hi": "धन्यवाद, आपका दिन शुभ हो।", "en": "Thank you, have a good day."}.get(lang, "આભાર, આપનો દિવસ શુભ રહે.")


def no_callback(lang: str = "gu") -> str:
    """Said instead of a promised call back or message: nothing would deliver it."""
    return {"hi": "माफ़ कीजिए, यहाँ से संदेश या कॉल बैक का इंतज़ाम नहीं हो सकता। कृपया सीधे संपर्क करें।",
            "en": "Sorry, I cannot arrange a message or a call back from here. Please contact us directly."}.get(
        lang, "માફ કરશો, અહીંથી મેસેજ કે કૉલબૅક ગોઠવી શકાતો નથી. કૃપા કરીને સીધો સંપર્ક કરો.")


def not_booked(lang: str = "gu") -> str:
    """Said instead of "booked" when no booking was saved on this call."""
    return {"hi": "माफ़ कीजिए, अपॉइंटमेंट अभी पक्की नहीं हुई है। पक्की करूँ?", "en": "Sorry, the appointment is not booked yet. Shall I book it?"}.get(
        lang, "માફ કરશો, અપોઇન્ટમેન્ટ હજી પાક્કી થઈ નથી. પાક્કી કરું?")


def ask_name(lang: str = "gu") -> str:
    """Said when the model tried to book before the caller had given a name."""
    return {"hi": "आपका नाम क्या है?", "en": "May I have your name, please?"}.get(lang, "આપનું નામ શું છે?")


def say_again(lang: str = "gu") -> str:
    """Spoken when no model answered, so the caller is never left in silence."""
    return {"hi": "माफ़ कीजिए, आवाज़ ठीक से नहीं पहुँची। एक बार फिर कहेंगे?", "en": "Sorry, I missed that. Could you say it again?"}.get(lang, "માફ કરશો, બરાબર સંભળાયું નહીં. ફરી એક વાર કહેશો?")
