"""Reply rules, the time-before-booking check and automatic hang-up. Each case below happened, or must never happen, on a call."""

import asyncio
from types import SimpleNamespace as NS

import pytest
from pipecat.frames.frames import BotStartedSpeakingFrame, BotStoppedSpeakingFrame, FunctionCallsStartedFrame, UserStartedSpeakingFrame, VADUserStartedSpeakingFrame
from pipecat.processors.frame_processor import FrameDirection

from app.config import load_tenants
from app.gate import ConfirmGate
from app.hangup import AutoHangup, is_closing, says_bye
from app.lang import CallLanguage
from app.reply_guard import guard, honest, one_question, spoken_clock
from app.tools import BookingTools

CLOSING = "આભાર, આપનો દિવસ શુભ રહે."


def _loop(coro):
    loop = asyncio.new_event_loop()  # not asyncio's own runner: it clears the global loop other tests rely on
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _chunk(content=None, tool=None):
    calls = [NS(function=NS(name=tool))] if tool else None
    return NS(choices=[NS(delta=NS(content=content, tool_calls=calls))])


def _say(*chunks):
    async def run():
        async def stream():
            for c in chunks:
                yield c

        return [c async for c in guard(stream())]

    out = _loop(run())
    return "".join(c.choices[0].delta.content or "" for c in out), out


def test_one_question_per_reply():
    runaway = ["આપનું પૂરું નામ શું છે? ", "પૂરું નામ કહી શકશો?......... ", "કયા દિવસે?..."]
    assert _say(*map(_chunk, runaway))[0] == "આપનું પૂરું નામ શું છે?"
    assert one_question("ઠીક છે... જોઉં છું.") == "ઠીક છે. જોઉં છું."


def test_words_beside_a_booking_call_are_not_spoken():
    text, out = _say(_chunk("તો આદિત્ય, કાલે રાખું?"), _chunk(tool="propose_booking"))
    assert text == "" and out[1].choices[0].delta.tool_calls  # the call itself still goes through
    assert _say(_chunk("એક મિનિટ."), _chunk(tool="get_free_slots"))[0] == "એક મિનિટ."


def test_no_booking_before_anyone_mentioned_a_time():
    tenant = next(iter(load_tenants().values()))
    tools = BookingTools(tenant, "c1", ConfirmGate())
    tools.hear("મારું નામ આદિત્ય છે")
    service = tenant.services[0]["name"]
    assert tools.propose("આદિત્ય", service, tenant.slots[-1], "2099-01-05")["error"] == "time_not_chosen"
    tools.hear("છ વાગે")
    assert tools.propose("આદિત્ય", service, tenant.slots[-1], "2099-01-05").get("error") != "time_not_chosen"


def test_bye_and_closing_words():
    for said in ["Bye.", "By.", "ok bye", "बाय", "આવજો.", "ના, બસ. આવજો", "Lend the call please.", "end the call", "Okay, by.", "Thank you, bye.", "No, by.", "No thank you by", "Not now, cut the call", "No, not needed. End the call"]:
        assert says_bye(said), said
    for said in ["ના, આભાર.", "No.", "yes", "મારું નામ આદિત્ય", "I will come by five in the evening", "what is the price",
                 "Can I stop by", "I'll come by", "Don\u2019t end the call", "do not cut the call", "બાય ધ વે"]:
        assert not says_bye(said), said
    assert is_closing(CLOSING) and not is_closing("બીજું કંઈ મદદ કરી શકું?")


def _run(steps, wait=0.15):
    """Feed the hang-up what it would get: frames, pauses in seconds, "arm" (a closing reply is complete) or "bye" (the
    caller said it). Counts the hang-ups."""

    async def run():
        ended = []

        async def on_hangup():
            ended.append(True)

        hangup = AutoHangup(on_hangup, grace=0.05, latest=0.4)

        async def swallow(frame, direction=FrameDirection.DOWNSTREAM):
            pass

        hangup.push_frame = swallow
        for step in steps:
            if step == "arm":
                hangup.arm(CLOSING)
            elif step == "bye":
                hangup.bye()
            elif isinstance(step, (int, float)):
                await asyncio.sleep(step)
            else:
                await hangup.process_frame(step(), FrameDirection.DOWNSTREAM)
        await asyncio.sleep(wait)
        return len(ended)

    return _loop(run())


def test_the_call_ends_once_the_closing_has_played():
    assert _run([BotStartedSpeakingFrame, "arm", BotStoppedSpeakingFrame]) == 1
    assert _run([BotStartedSpeakingFrame, BotStoppedSpeakingFrame, "arm"]) == 1
    assert _run([BotStartedSpeakingFrame, "arm"]) == 0  # still speaking


def test_nothing_the_caller_does_keeps_a_finished_call_open():
    """The calls of 29 Dec: a last "yes", line noise, or speech after the closing left the line open."""
    assert _run(["arm", UserStartedSpeakingFrame]) == 1
    assert _run([VADUserStartedSpeakingFrame, "arm"]) == 1  # a voice detector that never reports the end


def test_after_bye_the_agent_gets_to_say_goodbye_first():
    assert _run(["bye"]) == 0  # the closing has not been spoken yet
    assert _run(["bye", BotStartedSpeakingFrame, BotStoppedSpeakingFrame]) == 1
    assert _run(["bye"], wait=0.5) == 1  # the model never answered


def test_the_call_ends_by_the_deadline_and_only_once():
    assert _run(["arm", BotStartedSpeakingFrame], wait=0.5) == 1
    assert _run(["bye", "arm", "bye", BotStartedSpeakingFrame, BotStoppedSpeakingFrame], wait=0.5) == 1


def test_a_question_or_a_greeting_does_not_end_the_call():
    async def run(reply):
        ended = []

        async def on_hangup():
            ended.append(True)

        hangup = AutoHangup(on_hangup, grace=0.02, latest=0.05)
        hangup.arm(reply)
        await asyncio.sleep(0.1)
        return ended

    for reply in ["કયા સમયે આવશો?", "Good day, how can I help?"]:
        assert not _loop(run(reply)), reply


def test_gives_up_when_no_model_answers(monkeypatch):
    from app import hedged_llm
    from pipecat.services.openai.llm import OpenAILLMService

    async def never(self, context):
        await asyncio.sleep(10)

    monkeypatch.setattr(OpenAILLMService, "get_chat_completions", never)
    monkeypatch.setattr(hedged_llm, "GIVE_UP_SECONDS", 0.05)
    llm = hedged_llm.HedgedLLMService(backup=None, hedge_after=0, api_key="x")
    with pytest.raises(TimeoutError):
        _loop(llm.get_chat_completions(None))


def _tools(tmp_path):
    tenant = load_tenants()["dr_shah_dental"]
    tools = BookingTools(tenant, "c2", ConfirmGate(), str(tmp_path / "t.db"))

    def hear(text):
        tools.gate.note_user_turn()
        tools.hear(text)

    def propose(slot):
        return tools.propose("આદિત્ય", "Check-up and cleaning", slot, "2099-01-05", "gu")

    hear("મારું નામ આદિત્ય છે")  # a booking needs a name from the caller
    return tools, hear, propose


def test_the_agent_never_picks_the_time_for_the_caller(tmp_path):
    """The call of 22 Dec 13:50: the model proposed 10:00, then 11:00, to a caller who had only asked what was free."""
    tools, hear, propose = _tools(tmp_path)
    hear("તો કાલની જોઈતી હતી અને ટાઈમ તમે કહો")
    tools.said("તમને કયા દિવસે અને કેટલા વાગ્યે ફાવશે?")  # asking "what time" is not choosing one
    refused = propose("10:00")
    assert refused["error"] == "time_not_chosen" and "દસ" in refused["say"] and "અગિયાર" in refused["say"]  # the free times are read out
    hear("બીજા કોઈ time નહીં?")
    assert propose("11:00")["error"] == "time_not_chosen"
    hear("અગિયાર વાગે")
    assert propose("11:00")["ok"]


def test_a_single_offered_time_can_be_accepted_with_yes(tmp_path):
    tools, hear, propose = _tools(tmp_path)
    tools.said("કાલે સવારે અગિયાર વાગ્યે ફાવશે?")
    hear("હા")
    assert propose("11:00")["ok"]


def test_confirm_needs_a_yes_not_just_any_reply(tmp_path):
    tools, hear, propose = _tools(tmp_path)
    hear("કાલે 11 વાગે")
    token = propose("11:00")["token"]
    for said in ["તમે ટોટલ જેટલા ટાઈમ છે ત્યાં ટાઈમ ફ્રી છે", "ના, રહેવા દો", "બીજો સમય?"]:
        hear(said)
        assert tools.confirm(token)["error"] == "caller_did_not_say_yes", said
    hear("હા, કરી દો.")
    assert tools.confirm(token)["ok"]


def test_by_is_bye_and_the_closing_stays_in_the_call_language():
    for said in ["By.", "Lend the call please.", "end the call"]:
        assert says_bye(said), said
    lang = CallLanguage("gu")
    assert [lang.hear("By."), lang.hear("By.")] == ["gu", "gu"]

    assert honest("Thank you, have a good day.", "gu", booked=False) == CLOSING


def test_the_caller_cannot_cancel_a_booking_while_it_is_being_saved():
    """The call of 22 Dec 14:22: a second "yes" cancelled confirm_booking mid-write, and the model announced success unprompted by any result."""
    from app.bot import mute_strategies

    async def run():
        frame = FunctionCallsStartedFrame(function_calls=[NS(tool_call_id="1", function_name="confirm_booking")])
        return [await s.process_frame(frame) for s in mute_strategies()]

    assert any(_loop(run()))


@pytest.mark.parametrize("said", [
    "ડૉક્ટરની ડિગ્રી માટે હું ક્લિનિક પર મેસેજ પહોંચાડી દઈશ, તમને સામેથી ફોન આવશે.",  # said in the eval of 22 Dec
    "અમે તમને પાછો ફોન કરીશું.",
    "હું તમને SMS મોકલીશ.",
    "मैं आपका संदेश पहुँचा दूँगी।",
    "हम आपको वापस कॉल करेंगे।",
    "The clinic will call you back.",
    "I will pass on your message.",
])
def test_no_promise_that_nothing_keeps(said):
    heard = honest(said, "gu", booked=False)
    assert heard != said and "સંપર્ક" in heard


@pytest.mark.parametrize("said", [
    "બરાબર, તમારી અપોઇન્ટમેન્ટ પાક્કી થઈ ગઈ છે.",  # said on 22 Dec with no tool result behind it
    "તમારું બુકિંગ કન્ફર્મ થઈ ગયું છે.",
    "आपकी अपॉइंटमेंट पक्की हो गई है।",
    "Your appointment is confirmed.",
    "I've booked it for you.",
])
def test_booked_is_only_said_when_a_booking_was_saved(said):
    assert honest(said, "gu", booked=False) == "માફ કરશો, અપોઇન્ટમેન્ટ હજી પાક્કી થઈ નથી. પાક્કી કરું?"
    assert honest(said, "gu", booked=True) == said


@pytest.mark.parametrize("said", [
    "હા કહેશો તો પાક્કું કરી દઉં.",
    "શું હું અપોઇન્ટમેન્ટ પાક્કી કરું?",
    "અપોઇન્ટમેન્ટ હજી બુક થઈ નથી.",
    "એ સમય બુક થઈ ગયો છે.",
    "That time is already booked.",
    "Shall I confirm it?",
    "અહીંથી મેસેજ મોકલી શકાતો નથી.",
    "તમે ક્લિનિક પર ફોન કરી શકો છો.",
    "आप क्लिनिक में संपर्क करें।",
])
def test_ordinary_sentences_are_left_alone(said):
    assert honest(said, "gu", booked=False) == said


def test_only_the_false_sentence_is_replaced(tmp_path):
    tools, hear, propose = _tools(tmp_path)
    said = tools.check_reply("ફી ડૉક્ટર કહેશે. અમે તમને પાછો ફોન કરીશું.")
    assert said.startswith("ફી ડૉક્ટર કહેશે. ") and "પાછો ફોન" not in said
    hear("કાલે 11 વાગે")
    token = propose("11:00")["token"]
    hear("હા")
    assert tools.confirm(token)["ok"]
    assert tools.check_reply("અપોઇન્ટમેન્ટ પાક્કી થઈ ગઈ છે.") == "અપોઇન્ટમેન્ટ પાક્કી થઈ ગઈ છે."


@pytest.mark.parametrize("said,heard", [
    ("માફ કરશો, 14 વાગ્યો ફ્રી નથી.", "માફ કરશો, બપોરે બે વાગ્યે ફ્રી નથી."),  # heard on a real call
    ("કાલે સાંજે 17:00 વાગ્યે ફાવશે?", "કાલે સાંજે પાંચ વાગ્યે ફાવશે?"),
    ("10:00 અથવા 15:30 ફાવશે?", "સવારે દસ વાગ્યે અથવા બપોરે સાડા ત્રણ વાગ્યે ફાવશે?"),
    ("સાંજે પાંચ વાગ્યે, ₹1500.", "સાંજે પાંચ વાગ્યે, ₹1500."),
    ("We have 10:00 AM, 12:00 PM and 8:30 p.m. free.", "We have 10:00 AM, 12:00 PM and 8:30 p.m. free."),  # an English test call heard "10:00 AM AM"
])
def test_times_are_never_spoken_on_the_24_hour_clock(said, heard):
    assert spoken_clock(said, "gu") == heard
