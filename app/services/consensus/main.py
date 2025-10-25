import time
import json
import httpx
import logging
import asyncio
from contextlib import asynccontextmanager
from typing import Set, Dict, List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend

from app.config import AppSettings, ConsensusSettings


logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("ConsensusService")

settings = AppSettings()
CONSENSUS_SETTINGS: ConsensusSettings = settings.CONSENSUS
IDENTITY_SERVICE_URL: str = "http://identity:8000"


class Vote(BaseModel):
    voter_address: str = Field(description="The unique public key/address of the voter.")
    candidate_id: str = Field(description="ID of the voted candidate.")
    timestamp: float = Field(default_factory=time.time)
    signature: str = Field(description="Simulated cryptographic signature of the vote data.")


class BlockHeader(BaseModel):
    """Data structure for a confirmed block header."""
    index: int
    timestamp: float
    previous_hash: str
    current_hash: str
    nonce: int
    transactions_count: int


class Block(BaseModel):
    header: BlockHeader
    votes: List[Vote]


class LedgerManager:
    def __init__(self, difficulty: int):
        self.chain: List[Block] = []
        self.pending_votes: List[Vote] = []
        self.difficulty = difficulty
        self.hash_prefix = "0" * difficulty
        self._create_genesis_block()

    def _hash(self, data: str) -> str:
        digest = hashes.Hash(hashes.SHA256(), backend=default_backend())
        digest.update(data.encode('utf-8'))
        return digest.finalize().hex()

    def _create_genesis_block(self):
        genesis_data = "Genesis Block - AegisSync Ledger"
        genesis_header = BlockHeader(
            index=0,
            timestamp=time.time(),
            previous_hash="0",
            current_hash=self._hash(genesis_data),
            nonce=0,
            transactions_count=0
        )
        self.chain.append(Block(header=genesis_header, votes=[]))
        logger.info("Genesis block created.")

    def get_last_block(self) -> Block:
        """Returns the most recently confirmed block."""
        return self.chain[-1]

    def add_vote(self, vote: Vote):
        self.pending_votes.append(vote)
        logger.info(f"Vote added to pool by {vote.voter_address[:8]}...")

    def proof_of_work(self, index: int, previous_hash: str, timestamp: float, votes_data: str) -> Dict[str, any]:
        nonce = 0
        while True:
            data_string = f"{index}{previous_hash}{timestamp}{votes_data}{nonce}"
            current_hash = self._hash(data_string)
            if current_hash.startswith(self.hash_prefix):
                return {"nonce": nonce, "hash": current_hash}
            nonce += 1
            if nonce % 100000 == 0:
                pass

    def create_new_block(self) -> Optional[Block]:
        if not self.pending_votes:
            return None

        last_block = self.get_last_block()
        new_index = last_block.header.index + 1
        block_votes = self.pending_votes[:CONSENSUS_SETTINGS.BLOCK_SIZE_LIMIT]
        votes_data = json.dumps([v.model_dump() for v in block_votes], sort_keys=True)
        start_time = time.time()
        proof = self.proof_of_work(
            index=new_index, 
            previous_hash=last_block.header.current_hash, 
            timestamp=start_time, 
            votes_data=votes_data
        )
        new_header = BlockHeader(
            index=new_index,
            timestamp=start_time,
            previous_hash=last_block.header.current_hash,
            current_hash=proof['hash'],
            nonce=proof['nonce'],
            transactions_count=len(block_votes)
        )
        new_block = Block(header=new_header, votes=block_votes)

        self.chain.append(new_block)
        self.pending_votes = self.pending_votes[len(block_votes):]

        logger.info(f"Block #{new_index} mined in {time.time() - start_time:.2f}s. Hash: {new_header.current_hash[:10]}...")
        return new_block


ledger_manager = LedgerManager(difficulty=CONSENSUS_SETTINGS.MINING_DIFFICULTY)


class ConnectionManager:
    """Handles active WebSocket connections and broadcasting messages."""
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        """Sends a JSON message to all connected clients."""
        payload = json.dumps(message)
        for connection in list(self.active_connections):
            try:
                await connection.send_text(payload)
            except WebSocketDisconnect:
                self.disconnect(connection)
            except Exception as e:
                logger.error(f"Error broadcasting to client: {e}")
                self.disconnect(connection)


@asynccontextmanager
async def lifespan(_: FastAPI):
    asyncio.create_task(mining_task())
    logger.info(f"Consensus mining task started with interval: {CONSENSUS_SETTINGS.SYNC_INTERVAL_SECONDS}s")
    yield


manager = ConnectionManager()
app = FastAPI(
    title="AegisSync Consensus & P2P Sync Service",
    version="0.1.0",
    lifespan=lifespan,
)


async def mining_task():
    """Runs periodically to attempt creating and broadcasting new blocks."""
    while True:
        await asyncio.sleep(CONSENSUS_SETTINGS.SYNC_INTERVAL_SECONDS)
        new_block = await asyncio.to_thread(ledger_manager.create_new_block)
        if new_block:
            header = new_block.header
            persistence_payload = {
                "index": header.index,
                "timestamp": header.timestamp,
                "previous_hash": header.previous_hash,
                "current_hash": header.current_hash,
                "nonce": header.nonce,
                "transactions_count": header.transactions_count,
                "transactions_root_hash": "PlaceholderRootHash" # Placeholder
            }

            try:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        f"{IDENTITY_SERVICE_URL}/ledger/block/add",
                        json=persistence_payload,
                        timeout=5.0
                    )
                    response.raise_for_status()
                    logger.info(f"Block #{header.index} successfully persisted via HTTP.")
            except httpx.HTTPStatusError as e:
                logger.error(f"Persistence failed (HTTP Error {e.response.status_code}): {e.response.text}")
                continue 
            except httpx.RequestError as e:
                logger.critical(f"Persistence failed (Connection Error to Identity Service): {e}")
                continue

            await manager.broadcast({
                "type": "NEW_BLOCK",
                "data": new_block.model_dump()
            })


@app.websocket("/ws/sync")
async def websocket_endpoint(websocket: WebSocket):
    """Handles the real-time, bidirectional communication channel."""
    await manager.connect(websocket)
    try:
        await websocket.send_json({
            "type": "INITIAL_SYNC",
            "chain": [b.model_dump() for b in ledger_manager.chain],
            "pending_count": len(ledger_manager.pending_votes)
        })

        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            if message.get("type") == "SUBMIT_VOTE":
                try:
                    vote = Vote(**message["data"])
                    ledger_manager.add_vote(vote)
                    await manager.broadcast({
                        "type": "VOTE_RECEIVED",
                        "voter": vote.voter_address[:8],
                        "pending_count": len(ledger_manager.pending_votes)
                    })
                except Exception as e:
                    logger.warning(f"Invalid vote submission received: {e}")
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info("Client disconnected from WebSocket.")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")


if __name__ == "__main__":
    import uvicorn
    import dotenv
    dotenv.load_dotenv()
    logger.info("Starting Consensus Service...")
    uvicorn.run(app, host="0.0.0.0", port=8001)

