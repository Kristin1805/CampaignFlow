from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterable, Sequence


@dataclass(frozen=True)
class ExportColumn:
    key: str
    label: str


@dataclass
class ExportWorksheet:
    name: str
    columns: Sequence[ExportColumn]
    rows: Iterable[Sequence]


class BaseExportGenerator(ABC):
    @abstractmethod
    def generate(
        self,
        *,
        destination,
        worksheets: Iterable[ExportWorksheet],
        timezone_name: str,
    ) -> int:
        raise NotImplementedError