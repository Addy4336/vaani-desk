"""End the call when the conversation is over, never in the middle of it.

The trigger is the agent's closing line, which the prompt reserves for a finished conversation. The line must then stay
quiet, counted from the moment nobody is speaking: briefly when the caller had said goodbye, longer when they had not,
so they can still speak. Any recognised word cancels it.
A missed closing only means the caller hangs up themselves; a wrong hang-up would cut someone off.
"""

from __future__ import annotations

import asyncio
import re

from pipecat.frames.frames import (BotStartedSpeakingFrame, BotStoppedSpeakingFrame, CancelFrame, EndFrame,
                                   UserStartedSpeakingFrame, VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

AFTER_BYE_SECONDS = 1.5
WITHOUT_BYE_SECONDS = 5.0

# What callers say to finish, as the recogniser writes it (often Gujarati letters for Hindi and English too).
_WORDS = set("bye by goodbye thanks no nothing ok okay બાય આવજો આભાર ધન્યવાદ થેન્ક્સ થેંક્સ બસ ના નહીં નથી ઓકે शुक्रिया धन्यवाद बस नहीं".split())
_PHRASES = ("end the call", "lend the call", "cut the call", "thank you", "થેન્ક યુ", "થેંક યુ", "થેન્ક્યુ", "થેંક્યુ", "that's all")
_CLOSINGS = ("દિવસ શુભ રહે", "दिन शुभ", "good day", "આવજો")  # the closing lines the system prompt asks for


def sounds_like_goodbye(text: str) -> bool:
    text = text.lower()
    return any(p in text for p in _PHRASES) or bool(_WORDS & set(re.split(r"[\s.,!?।\"-]+", text)))


def is_closing(reply: str) -> bool:
    return any(c in reply.lower() for c in _CLOSINGS)


class AutoHangup(FrameProcessor):
    """Sits after the audio output, where it sees both the agent and the caller speaking."""

    def __init__(self, on_hangup, after_bye: float = AFTER_BYE_SECONDS, without_bye: float = WITHOUT_BYE_SECONDS, **kwargs):
        super().__init__(**kwargs)
        self._on_hangup = on_hangup
        self._after_bye, self._without_bye = after_bye, without_bye
        self._quiet: float | None = None  # set while a hang-up is pending
        self._agent_talking = self._caller_talking = False
        self._timer: asyncio.Task | None = None

    def arm(self, caller_said: str, agent_said: str) -> None:
        """Called after each agent reply that was not interrupted."""
        if is_closing(agent_said) and "?" not in agent_said:
            self._quiet = self._after_bye if sounds_like_goodbye(caller_said) else self._without_bye
            self._restart()

    def _stop_timer(self) -> None:
        if self._timer:
            self._timer.cancel()
            self._timer = None

    def _restart(self) -> None:
        self._stop_timer()
        if self._quiet is not None and not (self._agent_talking or self._caller_talking):
            self._timer = asyncio.create_task(self._hang_up_after(self._quiet))

    async def _hang_up_after(self, quiet: float) -> None:
        await asyncio.sleep(quiet)
        self._quiet = None
        await self._on_hangup()

    async def process_frame(self, frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, UserStartedSpeakingFrame):  # recognised words: the conversation goes on
            self._quiet = None
            self._stop_timer()
        elif isinstance(frame, (BotStartedSpeakingFrame, BotStoppedSpeakingFrame)):
            self._agent_talking = isinstance(frame, BotStartedSpeakingFrame)
            self._restart()
        elif isinstance(frame, (VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame)):
            self._caller_talking = isinstance(frame, VADUserStartedSpeakingFrame)
            self._restart()
        elif isinstance(frame, (EndFrame, CancelFrame)):
            self._quiet = None
            self._stop_timer()
        await self.push_frame(frame, direction)
