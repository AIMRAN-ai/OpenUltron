"""Keep the desktop UI available when no general inference engine is running."""

from collections.abc import AsyncIterator, Sequence
from typing import Any

from ultron.core.types import Message
from ultron.engine._base import EngineConnectionError, InferenceEngine


class OfflineEngine(InferenceEngine):
    """Unregistered placeholder. The Ultron HUD has its own provider connection."""

    engine_id = "offline"

    def list_models(self) -> list[str]:
        return []

    def health(self) -> bool:
        return False

    def can_serve(self, model: str) -> bool:
        return False

    def generate(
        self, messages: Sequence[Message], *, model: str, **kwargs: Any
    ) -> dict[str, Any]:
        raise EngineConnectionError("Start an inference engine and restart Ultron.")

    async def stream(
        self, messages: Sequence[Message], *, model: str, **kwargs: Any
    ) -> AsyncIterator[str]:
        yield self.generate(messages, model=model, **kwargs)["content"]
