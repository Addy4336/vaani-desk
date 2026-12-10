"""Connects to /api/offer as a browser would, sends a 440 Hz tone, checks the tone comes back."""
import asyncio, fractions, sys, time

import httpx, numpy as np
from aiortc import RTCPeerConnection, RTCSessionDescription
from aiortc.mediastreams import AudioStreamTrack
from av import AudioFrame

URL = sys.argv[1]


class Tone(AudioStreamTrack):
    def __init__(self):
        super().__init__()
        self.n = 0

    async def recv(self):
        await asyncio.sleep(0.02)
        t = (np.arange(960) + self.n) / 48000
        self.n += 960
        pcm = (np.sin(2 * np.pi * 440 * t) * 12000).astype(np.int16)
        f = AudioFrame.from_ndarray(pcm.reshape(1, -1), format="s16", layout="mono")
        f.sample_rate, f.pts, f.time_base = 48000, self.n - 960, fractions.Fraction(1, 48000)
        return f


async def main():
    pc = RTCPeerConnection()
    pc.addTrack(Tone())
    got = []

    @pc.on("track")
    def on_track(track):
        async def rd():
            while True:
                fr = await track.recv()
                got.append(fr.to_ndarray().astype(np.float32).ravel())
        asyncio.ensure_future(rd())

    await pc.setLocalDescription(await pc.createOffer())
    async with httpx.AsyncClient() as c:
        r = await c.post(URL + "/api/offer", json={"sdp": pc.localDescription.sdp, "type": "offer"})
    r.raise_for_status()
    a = r.json()
    await pc.setRemoteDescription(RTCSessionDescription(sdp=a["sdp"], type=a["type"]))
    await asyncio.sleep(6)
    await pc.close()
    if not got:
        print("FAIL: no audio frames received"); return
    x = np.concatenate(got)[::2][-48000 * 2:]
    rms = float(np.sqrt(np.mean(x ** 2)))
    # dominant frequency over interleaved/mono samples at 48 kHz
    spec = np.abs(np.fft.rfft(x))
    peak_hz = float(np.argmax(spec) * 48000 / len(x))
    print(f"frames={len(got)} rms={rms:.0f} peak_hz~{peak_hz:.0f}")
    print("PASS" if rms > 1000 and abs(peak_hz - 440) < 30 else "FAIL")


asyncio.run(main())
