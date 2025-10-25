import logging
from datetime import datetime
from contextlib import asynccontextmanager
from typing import AsyncGenerator, List
from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import create_engine, SQLModel, select

from app.models import User, LedgerBlock
from app.config import AppSettings


class BlockData(BaseModel):
    index: int
    timestamp: float
    previous_hash: str
    current_hash: str
    nonce: int
    transactions_count: int
    transactions_root_hash: str = "PlaceholderRootHash" # Placeholder for Merkle root


logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("IdentityService")
settings = AppSettings()
engine = create_engine(settings.DB.url, echo=False)


async def init_db():
    logger.info("Initializing database...")
    async with engine.begin() as _:  # type: ignore
        import asyncio
        from sqlmodel import create_engine as sync_create_engine
        sync_engine = sync_create_engine(settings.DB.url.replace('+asyncpg', ''))
        await asyncio.to_thread(SQLModel.metadata.create_all, sync_engine)

    logger.info("Database tables created or already exist.")


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSession(engine) as session:  # type: ignore
        yield session


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="AegisSync Identity & Persistence Service",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/", status_code=status.HTTP_200_OK)
def read_root():
    return {"service": "AegisSync Identity & Persistence", "status": "Operational"}


@app.post("/users/register", response_model=User, status_code=status.HTTP_201_CREATED)
async def register_user(user: User, session: AsyncSession = Depends(get_session)):
    existing_user = await session.execute(select(User).where(User.username == user.username))
    if existing_user.first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already registered")

    session.add(user)
    await session.commit()
    await session.refresh(user)
    logger.info(f"New user registered: {user.username}")
    return user


@app.post("/ledger/block/add", status_code=status.HTTP_201_CREATED)
async def add_ledger_block(block_data: BlockData, session: AsyncSession = Depends(get_session)):
    """Receives and persists a newly mined block to the PostgreSQL ledger."""
    existing_block = await session.execute(
        select(LedgerBlock).where(LedgerBlock.index == block_data.index)
    )
    if existing_block.first():
        logger.warning(f"Block index {block_data.index} already exists. Conflict avoided.")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Block index already exists")

    block = LedgerBlock(
        **block_data.model_dump(exclude={'timestamp'}),
        timestamp=datetime.fromtimestamp(block_data.timestamp)
    )
    session.add(block)
    await session.commit()
    logger.info(f"New block #{block.index} persisted. Hash: {block.current_hash[:10]}...")
    return {"message": "Block persisted successfully", "index": block.index}


@app.get("/ledger/blocks", response_model=List[LedgerBlock])
async def get_ledger_blocks(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(LedgerBlock).order_by(LedgerBlock.index))
    blocks = result.scalars().all()
    return blocks


if __name__ == "__main__":
    import uvicorn
    import dotenv

    dotenv.load_dotenv()
    logger.info("Starting Identity Service...")
    uvicorn.run(app, host="0.0.0.0", port=8000)

