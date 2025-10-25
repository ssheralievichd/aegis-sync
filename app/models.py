from datetime import datetime, timezone
from typing import Optional
from sqlmodel import Field, SQLModel


class LedgerBlock(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    index: int = Field(index=True, unique=True)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
    previous_hash: str = Field(index=True)
    current_hash: str
    nonce: int
    transactions_count: int
    transactions_root_hash: str = Field(description="Merkle root simulation for transactions")


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    public_address: str = Field(index=True, unique=True, description="Simulated public key for identity")
    registered_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))

