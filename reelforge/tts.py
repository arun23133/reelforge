"""Text-to-speech provider adapter interface.

ReelForge deliberately bundles no TTS engine and no API keys. Providers
plug in behind one small interface so a creator can use a local engine, a
cloud API, or their own recorded voice without changing script code. The
built-in ``stub`` provider synthesises silence (a valid WAV whose duration
matches the estimated narration length) — useful for timing previews,
tests and pipeline dry-runs, and honest about producing no speech.
"""

from __future__ import annotations

import io
import math
import wave
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from .script import Script
from .subtitles import DEFAULT_WORDS_PER_SECOND


@dataclass
class VoiceProfile:
    id: str
    name: str
    language: str = "hi"
    description: str = ""


@dataclass
class SynthesisRequest:
    text: str
    voice_id: str = "default"
    language: str = "hi"
    speed: float = 1.0
    emotion: str = ""


@dataclass
class SynthesisResult:
    audio: bytes
    format: str = "wav"
    sample_rate: int = 16000
    duration_seconds: float = 0.0
    provider: str = ""
    metadata: dict = field(default_factory=dict)


class TTSProvider(ABC):
    """Interface every TTS backend implements."""

    name: str = "abstract"

    @abstractmethod
    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        """Turn one line of text into audio bytes."""

    def list_voices(self) -> list[VoiceProfile]:
        return []

    def health(self) -> dict:
        return {"provider": self.name, "ok": True}


class StubTTSProvider(TTSProvider):
    """No-op/local stub: silent WAV sized to the estimated line duration."""

    name = "stub"
    sample_rate = 16000

    def list_voices(self) -> list[VoiceProfile]:
        return [VoiceProfile("default", "Silent stub voice", "hi",
                             "Produces silence for timing previews; not speech.")]

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        if not isinstance(request.text, str) or not request.text.strip():
            raise ValueError("text is empty")
        if len(request.text) > 5000:
            raise ValueError("text is over 5000 characters; split the line")
        if isinstance(request.speed, bool) \
                or not isinstance(request.speed, (int, float)) \
                or not math.isfinite(request.speed) \
                or not (0.25 <= request.speed <= 4.0):
            raise ValueError("speed must be between 0.25 and 4.0")
        words = len(request.text.split())
        duration = max(0.4, words / (DEFAULT_WORDS_PER_SECOND * request.speed))
        frames = int(duration * self.sample_rate)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)  # 16-bit PCM
            wav.setframerate(self.sample_rate)
            wav.writeframes(b"\x00\x00" * frames)
        return SynthesisResult(
            audio=buf.getvalue(), format="wav", sample_rate=self.sample_rate,
            duration_seconds=round(duration, 3), provider=self.name,
            metadata={"silent": True, "voice_id": request.voice_id,
                      "emotion": request.emotion},
        )


# Backwards-friendly alias: the stub *is* the local no-op provider.
LocalStubProvider = StubTTSProvider


class ProviderRegistry:
    """Name -> provider registry; register custom backends at runtime."""

    def __init__(self) -> None:
        self._providers: dict[str, TTSProvider] = {}

    def register(self, provider: TTSProvider) -> TTSProvider:
        if not isinstance(provider, TTSProvider):
            raise TypeError("provider must implement TTSProvider")
        self._providers[provider.name] = provider
        return provider

    def get(self, name: str) -> TTSProvider:
        try:
            return self._providers[name]
        except KeyError:
            choices = ", ".join(sorted(self._providers)) or "(none)"
            raise KeyError(f"unknown TTS provider {name!r}; registered: {choices}") from None

    def names(self) -> list[str]:
        return sorted(self._providers)


def default_registry() -> ProviderRegistry:
    registry = ProviderRegistry()
    registry.register(StubTTSProvider())
    return registry


def synthesize_script(script: Script, provider: TTSProvider,
                      voice_map: dict[str, str] | None = None) -> list[SynthesisResult]:
    """Synthesise every line, mapping speakers to provider voice ids."""
    if not script.lines:
        raise ValueError("script has no lines to synthesise")
    if voice_map is not None and not isinstance(voice_map, dict):
        raise ValueError("voice_map must be an object/dict")
    voice_map = voice_map or {}
    results = []
    for i, line in enumerate(script.lines, 1):
        if not line.text.strip():
            raise ValueError(f"line {i}: text is empty")
        results.append(provider.synthesize(SynthesisRequest(
            text=line.text,
            voice_id=voice_map.get(line.speaker, "default"),
            language=script.language, emotion=line.emotion)))
    return results


def merge_wav(results: list[SynthesisResult]) -> bytes:
    """Concatenate same-format WAV results into one WAV (stdlib only)."""
    if not results:
        raise ValueError("nothing to merge")
    params = None
    frames = []
    for result in results:
        if result.format != "wav":
            raise ValueError(f"can only merge WAV, got {result.format!r}")
        try:
            wav_file = wave.open(io.BytesIO(result.audio), "rb")
        except (wave.Error, EOFError) as exc:
            raise ValueError(f"provider returned invalid WAV audio: {exc}") \
                from None
        with wav_file as wav:
            current = (wav.getnchannels(), wav.getsampwidth(),
                       wav.getframerate())
            if params is None:
                params = current
            elif current != params:
                raise ValueError("WAV formats differ; cannot merge")
            frames.append(wav.readframes(wav.getnframes()))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(params[0])
        wav.setsampwidth(params[1])
        wav.setframerate(params[2])
        for chunk in frames:
            wav.writeframes(chunk)
    return buf.getvalue()
