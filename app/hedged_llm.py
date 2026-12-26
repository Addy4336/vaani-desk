"""Ask a second LLM when the first is slow or fails: free tiers have long, unpredictable waits, and a caller hears them as dead air."""

from __future__ import annotations

import asyncio

from loguru import logger
from pipecat.services.openai.llm import OpenAILLMService

from app.reply_guard import guard


async def _until_answer(request):
    """Open a stream and read until it says something. Reasoning models send empty chunks first, which must not win the race."""
    stream = await request
    chunks = stream.__aiter__()
    head = []
    try:
        async for chunk in chunks:
            head.append(chunk)
            delta = chunk.choices[0].delta if chunk.choices else None
            if delta and (delta.content or delta.tool_calls):
                return head, chunks, stream
        raise RuntimeError("the model returned an empty reply")
    except BaseException:  # cancelled as the loser, or failed: release the connection
        await stream.close()
        raise


async def _replay(head, chunks, stream):
    try:
        for chunk in head:
            yield _indexed(chunk)
        async for chunk in chunks:
            yield _indexed(chunk)
    finally:
        await stream.close()


async def _indexed_stream(stream):
    async for chunk in stream:
        yield _indexed(chunk)


def _indexed(chunk):
    """Gemini's OpenAI-compatible endpoint leaves tool_calls[].index empty, and Pipecat needs it."""
    for choice in chunk.choices or []:
        for i, call in enumerate((choice.delta and choice.delta.tool_calls) or []):
            if call.index is None:
                call.index = i
    return chunk


GIVE_UP_SECONDS = 8.0  # past this, both models: the caller is told to repeat rather than left in silence


class HedgedLLMService(OpenAILLMService):
    supports_developer_role = False

    def __init__(self, *, backup: OpenAILLMService | None, hedge_after: float, **kwargs):
        super().__init__(**kwargs)
        self._backup = backup
        self.check = None  # the call's rule on the reply's words; set per call
        self._hedge_after = hedge_after

    def build_chat_completion_params(self, params_from_context):
        """Gemini answers 400 when an earlier tool call comes back without the signature it sent, and Pipecat drops it.
        This is Google's documented value for that case; other models do not get the field."""
        params = super().build_chat_completion_params(params_from_context)
        if self._settings.model.startswith("gemini"):
            signed = {"google": {"thought_signature": "skip_thought_signature_validator"}}
            params["messages"] = [{**m, "tool_calls": [{**c, "extra_content": signed} for c in m["tool_calls"]]} if m.get("tool_calls") else m
                                  for m in params["messages"]]  # copies: the backup model reads the same context
        return params

    async def get_chat_completions(self, context):
        """Every reply goes through the reply rules, whichever model wrote it."""
        if self._backup is None:
            return guard(_indexed_stream(await asyncio.wait_for(super().get_chat_completions(context), GIVE_UP_SECONDS)), self.check)
        return guard(await asyncio.wait_for(self._race(context), GIVE_UP_SECONDS), self.check)

    async def _race(self, context):
        primary = asyncio.create_task(_until_answer(super().get_chat_completions(context)))
        tasks = [primary]
        winner = None
        try:
            done, _ = await asyncio.wait(tasks, timeout=self._hedge_after)
            if not done or primary.exception():
                logger.info(f"llm: primary {'failed' if done else 'slow'}, asking the backup too")
                tasks.append(asyncio.create_task(_until_answer(self._backup.get_chat_completions(context))))
            pending = set(tasks)
            while pending and not winner:
                done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                winner = next((t for t in tasks if t in done and not t.exception()), None)
            if not winner:
                raise primary.exception()
            if len(tasks) > 1:
                logger.info(f"llm: {'primary' if winner is primary else 'backup'} answered")
            return _replay(*winner.result())
        finally:
            losers = [t for t in tasks if t is not winner]
            for task in losers:
                if not task.done():
                    task.cancel()
                elif not task.cancelled() and not task.exception():
                    await task.result()[2].close()
            await asyncio.gather(*losers, return_exceptions=True)
