"""Local Audio8 0.1B ONNX clone-voice provider (HTTP server).

The Audio8 runtime runs as a local FastAPI service; this provider talks to
its ``/api/tts`` endpoint and returns the cloned-voice WAV bytes.
"""

from __future__ import annotations

import requests

from .base import ProviderError, TTSResult, VoiceProvider


class Audio8Provider(VoiceProvider):
    name = "audio8"
    supports_clone = False
    supports_voice_list = False

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8024",
        voice: str = "yue",
        timeout: int = 180,
        logger=None,
    ) -> None:
        super().__init__(logger=logger)
        self.base_url = (base_url or "http://127.0.0.1:8024").rstrip("/")
        self.voice = voice or "yue"
        self.timeout = timeout

    def health_check(self) -> dict:
        try:
            resp = requests.get(f"{self.base_url}/api/health", timeout=10)
            return {"provider": self.name, "ok": resp.status_code == 200, "message": ""}
        except Exception as exc:  # noqa: BLE001
            return {"provider": self.name, "ok": False, "message": str(exc)}

    def synthesize(
        self,
        text: str,
        voice_id: str = "",
        speed: float = 1.0,
        pitch: int = 0,
        language: str = "auto",
    ) -> TTSResult:
        if not text.strip():
            raise ProviderError("待合成文本为空")

        payload = {
            "text": text,
            "voice_name": voice_id or self.voice,
            "max_new_tokens": 256,
            "seed": 42,
        }
        try:
            resp = requests.post(
                f"{self.base_url}/api/tts", json=payload, timeout=self.timeout
            )
            resp.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Audio8 克隆合成失败: {exc}") from exc

        if not resp.content:
            raise ProviderError("Audio8 返回空音频")

        return TTSResult(
            audio=resp.content,
            voice_id=voice_id or self.voice,
            provider=self.name,
            audio_format="wav",
        )
