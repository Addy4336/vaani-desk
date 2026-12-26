"""The two causes of dead air found in real phone calls: noise cancelling a reply, and one slow LLM with no second try."""

import asyncio
from types import SimpleNamespace as NS

import pytest
from pipecat.frames.frames import (
    LLMContextFrame,
    TranscriptionFrame,
    UserStartedSpeakingFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.tests.utils import SleepFrame, run_test

from app.bot import turn_strategies
from app.hedged_llm import HedgedLLMService


def _run(coro):
    loop = asyncio.new_event_loop()  # not asyncio.run: that clears the global loop other tests rely on
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _turn(frames):
    user_agg, _ = LLMContextAggregatorPair(LLMContext(), user_params=LLMUserAggregatorParams(user_turn_strategies=turn_strategies()))
    down, _ = _run(run_test(user_agg, frames_to_send=frames))
    return [type(f) for f in down]


def test_noise_without_words_does_not_start_a_turn():
    seen = _turn([VADUserStartedSpeakingFrame(), SleepFrame(0.2), VADUserStoppedSpeakingFrame(stop_secs=0.2), SleepFrame(1.0)])
    assert UserStartedSpeakingFrame not in seen and LLMContextFrame not in seen  # nothing interrupted, nothing re-asked


def test_words_start_the_turn_and_it_ends_promptly_even_when_they_arrive_after_the_pause():
    seen = _turn([
        VADUserStartedSpeakingFrame(), SleepFrame(0.2), VADUserStoppedSpeakingFrame(stop_secs=0.2), SleepFrame(0.3),
        TranscriptionFrame("હા", "caller", "now", finalized=True), SleepFrame(1.5),  # well under the 5 s stall fallback
    ])
    assert UserStartedSpeakingFrame in seen and LLMContextFrame in seen


class _Stream:
    def __init__(self, text, delay=0.0, error=None):
        self.text, self.delay, self.error, self.closed = text, delay, error, False

    async def __aiter__(self):
        await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        yield NS(choices=[NS(delta=NS(content=None, tool_calls=None))])  # a role-only first chunk must not win
        yield NS(choices=[NS(delta=NS(content=self.text, tool_calls=None))])

    async def close(self):
        self.closed = True


def _hedged(monkeypatch, primary, backup, hedge_after=0.05):
    asked = []

    async def main_request(self, context):
        return primary

    class Backup:
        async def get_chat_completions(self, context):
            asked.append(True)
            return backup

    monkeypatch.setattr(OpenAILLMService, "get_chat_completions", main_request)
    llm = HedgedLLMService(backup=Backup(), hedge_after=hedge_after, api_key="x")

    async def go():
        stream = await llm.get_chat_completions(LLMContext())
        return [c.choices[0].delta.content async for c in stream if c.choices[0].delta.content]

    return _run(go()), bool(asked)


def test_fast_primary_answers_alone(monkeypatch):
    assert _hedged(monkeypatch, _Stream("primary"), _Stream("backup")) == (["primary"], False)


def test_slow_primary_loses_to_the_backup_and_is_closed(monkeypatch):
    primary = _Stream("primary", delay=2)
    assert _hedged(monkeypatch, primary, _Stream("backup")) == (["backup"], True)
    assert primary.closed


def test_failed_primary_uses_the_backup(monkeypatch):
    assert _hedged(monkeypatch, _Stream("", error=RuntimeError("503")), _Stream("backup"))[0] == ["backup"]


def test_backup_over_quota_still_waits_for_the_primary(monkeypatch):
    assert _hedged(monkeypatch, _Stream("primary", delay=0.2), _Stream("", error=RuntimeError("429")))[0] == ["primary"]


def test_both_failing_raises_the_primary_error(monkeypatch):
    with pytest.raises(RuntimeError, match="503"):
        _hedged(monkeypatch, _Stream("", error=RuntimeError("503")), _Stream("", error=RuntimeError("429")))


def test_missing_tool_call_index_is_filled():
    from app.hedged_llm import _indexed

    calls = [NS(index=None), NS(index=None)]
    _indexed(NS(choices=[NS(delta=NS(tool_calls=calls))]))
    assert [c.index for c in calls] == [0, 1]


def _tool_history(model):
    from app.hedged_llm import HedgedLLMService

    llm = HedgedLLMService(backup=None, hedge_after=0, api_key="k", settings=HedgedLLMService.Settings(model=model))
    messages = [{"role": "assistant", "tool_calls": [{"id": "1", "type": "function", "function": {"name": "f", "arguments": "{}"}}]},
                {"role": "tool", "tool_call_id": "1", "content": "{}"}]
    return llm.build_chat_completion_params({"messages": messages})["messages"], messages


def test_gemini_gets_a_signature_on_earlier_tool_calls_and_the_shared_context_is_left_alone():
    sent, context = _tool_history("gemini-3.1-flash-lite")
    assert sent[0]["tool_calls"][0]["extra_content"]["google"]["thought_signature"]  # without it Gemini answers 400
    assert "extra_content" not in context[0]["tool_calls"][0]  # the backup model reads the same context


def test_other_models_get_no_gemini_field():
    assert "extra_content" not in _tool_history("openai/gpt-oss-120b")[0][0]["tool_calls"][0]
