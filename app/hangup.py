"""End the call when the conversation is over.

Two things end it: the agent's closing line, which the prompt reserves for a finished conversation, and the caller saying
bye. The call is cut once the closing has played. Nothing heard afterwards keeps it open: on real calls line noise, a
last "yes" or a stuck voice detector left the line open until the caller hung up.
"""

from __future__ import annotations

import asyncio
import re

from pipecat.frames.frames import BotStartedSpeakingFrame, BotStoppedSpeakingFrame, CancelFrame, EndFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

AFTER_CLOSING_SECONDS = 1.0  # quiet left after the closing line has played
LATEST_SECONDS = 8.0  # the call ends by this even if the closing is never spoken or its end is never reported

# Goodbye as the recogniser writes it (often Gujarati letters for Hindi and English too). "Thanks" and "no" are not here:
# callers say them mid-booking.
_BYE = set("bye goodbye बाय अलविदा બાય અલવિદા આવજો".split())
_BYE_PHRASES = ("end the call", "lend the call", "cut the call")
_BEFORE_BY = set("ok okay no good thanks thank you by".split())  # "by" alone is how "bye" is often written; "stop by" is not one
_DONT_END = re.compile(r"(don't|dont|do not|ડોન્ટ|डोंट) +(end|lend|cut) the call")
_BY_THE_WAY = ("બાય ધ વે", "बाय द वे")
_CLOSINGS = ("દિવસ શુભ રહે", "दिन शुभ", "good day", "આવજો")  # the closing lines the system prompt asks for


def says_bye(text: str) -> bool:
    text = text.lower().replace("’", "'")
    for phrase in _BY_THE_WAY:
        text = text.replace(phrase, "")
    words = [w for w in re.split(r"[\s.,!?।\"-]+", text) if w]
    if any(p in text for p in _BYE_PHRASES):
        return not _DONT_END.search(text)
    if len(words) > 4:  # short, so "bye" inside a sentence does not count
        return False
    return bool(_BYE & set(words)) or (words[-1:] == ["by"] and set(words) <= _BEFORE_BY)


def is_closing(reply: str) -> bool:
    return any(c in reply.lower() for c in _CLOSINGS)


class AutoHangup(FrameProcessor):
    """Sits after the audio output, where it sees the agent start and stop speaking."""

    def __init__(self, on_hangup, grace: float = AFTER_CLOSING_SECONDS, latest: float = LATEST_SECONDS, **kwargs):
        super().__init__(**kwargs)
        self._on_hangup = on_hangup
        self._grace, self._latest = grace, latest
        self._ending = self._done = self._agent_talking = False
        self._timer: asyncio.Task | None = None
        self._deadline: asyncio.Task | None = None

    def arm(self, agent_said: str) -> None:
        """Called after each agent reply, interrupted or not."""
        if is_closing(agent_said) and "?" not in agent_said:
            self.bye()
            self._restart()

    def bye(self) -> None:
        """The conversation is over. The call ends when the agent next finishes speaking, or at the deadline."""
        if not self._ending:
            self._ending = True
            self._deadline = asyncio.create_task(self._hang_up_after(self._latest))

    def _stop(self, task: asyncio.Task | None) -> None:
        if task and task is not asyncio.current_task():
            task.cancel()

    def _restart(self) -> None:
        self._stop(self._timer)
        self._timer = None
        if self._ending and not self._agent_talking:
            self._timer = asyncio.create_task(self._hang_up_after(self._grace))

    async def _hang_up_after(self, seconds: float) -> None:
        await asyncio.sleep(seconds)
        if not self._done:
            self._done = True
            await self._on_hangup()

    async def process_frame(self, frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, (BotStartedSpeakingFrame, BotStoppedSpeakingFrame)):
            self._agent_talking = isinstance(frame, BotStartedSpeakingFrame)
            self._restart()
        elif isinstance(frame, (EndFrame, CancelFrame)):
            self._done = True
            self._stop(self._timer)
            self._stop(self._deadline)
        await self.push_frame(frame, direction)
