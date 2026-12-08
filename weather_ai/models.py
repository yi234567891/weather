from dataclasses import dataclass


@dataclass(frozen=True)
class Alert:
    code: str
    title: str
    level: str
    score: int
    detail: str

