"""Fixed Gujarati sentences for the moments that must be exact (read-back and confirmation); the LLM speaks them word for word.

An LLM that composes these itself gets the date, the time or the grammar wrong now and then, and a wrong read-back is a wrong booking.
"""

from datetime import date, datetime

_MONTH = ["", "જાન્યુઆરી", "ફેબ્રુઆરી", "માર્ચ", "એપ્રિલ", "મે", "જૂન", "જુલાઈ", "ઑગસ્ટ", "સપ્ટેમ્બર", "ઑક્ટોબર", "નવેમ્બર", "ડિસેમ્બર"]
_HOUR = ["બાર", "એક", "બે", "ત્રણ", "ચાર", "પાંચ", "છ", "સાત", "આઠ", "નવ", "દસ", "અગિયાર"]  # index = hour % 12

CONFIRMED = "બરાબર, તમારી અપોઇન્ટમેન્ટ પાક્કી થઈ ગઈ છે. બીજું કંઈ મદદ કરી શકું?"


def _when(day: str, slot: str, today: str) -> str:
    d = date.fromisoformat(day)
    delta = (d - date.fromisoformat(today)).days
    when = "આજે" if delta == 0 else "કાલે" if delta == 1 else f"{d.day} {_MONTH[d.month]}ના રોજ"
    h, m = (int(x) for x in slot.split(":"))
    part = "સવારે" if h < 12 else "બપોરે" if h < 16 else "સાંજે" if h < 20 else "રાત્રે"
    clock = f"સાડા {_HOUR[h % 12]}" if m == 30 else _HOUR[h % 12]  # shortcut: slots are on the hour or half hour
    return f"{when} {part} {clock} વાગ્યે"


def read_back(name: str, service: str, day: str, slot: str, today: str) -> str:
    return f"તો {name}, {service} માટે {_when(day, slot, today)} અપોઇન્ટમેન્ટ રાખું? હા કહેશો તો પાક્કું કરી દઉં."
