from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class ComplexRow:
    id: int
    naver_complex_no: str
    molit_name: str
