"""The seams that exist because what is behind them will be swapped, plus the transaction boundary."""

from contextlib import AbstractContextManager
from typing import Protocol


class Transactor(Protocol):
    def transaction(self) -> AbstractContextManager[None]:
        """Everything repositories do inside the block commits or rolls back together."""
        ...
