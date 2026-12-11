from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class JSONResult:
    data: dict
    model: str


class LLMProvider(ABC):
    embed_model: str = ''

    @abstractmethod
    def generate_json(self, system: str, user: str) -> JSONResult:
        pass

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        pass
