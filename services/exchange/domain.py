"""Strict HBR commands and the arithmetic domain shared by book and kernel."""

from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

MAX_PRICE = 100_000_000
MAX_QTY = 1_000_000
MAX_CASH = MAX_PRICE * MAX_QTY
MAX_SHARES = 1_000_000_000
MAX_ACCOUNTS = 64
MAX_LIVE = 128
MAX_SEQUENCE = 1_024
MAX_IDS = 4_096
MAX_VOLUME = MAX_SEQUENCE * MAX_QTY

Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")]
identifier = TypeAdapter(Identifier)


class Command(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    id: Identifier
    order: Identifier
    owner: Identifier


class Placement(Command):
    side: Literal["buy", "sell"]
    qty: int = Field(gt=0, le=MAX_QTY)
    limitCents: int = Field(gt=0, le=MAX_PRICE)


class Limit(Placement):
    kind: Literal["limit"]
    tif: Literal["GTC", "IOC"] = "GTC"


class Market(Placement):
    kind: Literal["market"]
    tif: Literal["IOC"] = "IOC"


class Cancel(Command):
    kind: Literal["cancel"]


Action = Annotated[Limit | Market | Cancel, Field(discriminator="kind")]


@dataclass(frozen=True)
class Balance:
    freeCash: int = 0
    heldCash: int = 0
    freeShares: int = 0
    heldShares: int = 0
