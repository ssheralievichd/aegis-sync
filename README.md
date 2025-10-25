# AegisSync: Decentralized Voting & Identity Ledger

## Project Summary

AegisSync is a full-stack, real-time application that simulates a secure, decentralized ledger for voting and identity verification. The system uses a microservices architecture to separate persistence, consensus, and real-time synchronization. The core challenge lies in the **Consensus Service** which manages an in-memory ledger, performs simulated Proof-of-Work (PoW) to create immutable blocks, and broadcasts confirmations instantly via WebSockets to all connected clients.

## 🌟 Technology Stack

| Layer | Component | Purpose |
| :--- | :--- | :--- |
| **Backend/API** | FastAPI (Python) | High-performance asynchronous REST and WebSocket management. |
| **Real-Time Sync** | WebSockets | Bidirectional communication for block synchronization. |
| **Persistence** | PostgreSQL (SQLModel) | Storing user identities and the final immutable ledger chain. |
| **Consensus** | Hashing (`cryptography`) | Simulating block hashing and the PoW mechanism. |
| **Configuration** | Pydantic-Settings | Type-safe, environment-driven configuration management. |
| **Project Mgmt** | `uv` | Rapid dependency resolution and virtual environment management. |

## 📐 Architecture Breakdown

The backend consists of two primary services communicating over the internal Docker network:

1. **`identity` (Identity & Persistence Service, Port 8000):**
    * REST interface for user registration.
    * Single source of truth for the persistent `LedgerBlock` and `User` tables in PostgreSQL.
    * Exposes an internal endpoint (`/ledger/block/add`) used exclusively by the `consensus` service to write confirmed blocks.

2. **`consensus` (Consensus & Sync Service, Port 8001):**
    * **WebSocket Interface (`/ws/sync`):** Handles client connections, initial sync, and real-time block broadcasting.
    * **Background Task:** Periodically collects pending votes, executes the PoW simulation, and, upon success, sends the block to the `identity` service for persistence.

## 🛠️ Deployment and Setup

### Prerequisites

* Docker and Docker Compose installed.
* A Python environment with `uv` available (for dependency management if running locally).

### 1. Environment Configuration

Create the required `.env` file in the project root directory. This configures both the PostgreSQL container and the application settings.

```

# Database Configuration

POSTGRES_USER=aegissync_user
POSTGRES_PASSWORD=supersecret
POSTGRES_DB=aegissync_db

MINING_DIFFICULTY=4
BLOCK_SIZE_LIMIT=10
SYNC_INTERVAL_SECONDS=5.0

````

### 2. Launch the System

From the project root directory, run the Docker Compose file. This initializes PostgreSQL, builds the application image, and launches both the `identity` (Port 8000) and `consensus` (Port 8001) services.

```bash
docker compose up --build -d 
````

### 3\. Verification and Testing

#### A. Initial Service Check

Verify the backend services are running and healthy:

```bash
# Check REST API for Persistence
curl http://localhost:8000/
# Expected: {"service":"AegisSync Identity & Persistence","status":"Operational"}

# Check WebSocket Service Root (FastAPI status)
curl http://localhost:8001/
# Expected: {"title":"AegisSync Consensus & P2P Sync Service","version":"0.1.0"}
```

#### B. Simulate and Watch the Ledger

1. **Register a User (Simulated Identity):**

      * Use `http://localhost:8000/docs#/identity/register_user_users_register_post`
      * **Payload:** `{"username": "voter_alice", "public_address": "0xAlicePubkey"}`

2. **Monitor Block Mining:** Watch the `consensus` service logs. Every 5 seconds (or whenever the block limit is hit), it will attempt to mine a new block.

    ```bash
    docker logs -f aegissync-consensus
    # Look for logs like: "Block #X mined in X.XXs. Hash: 0000..."
    # And: "Block #X successfully persisted via HTTP."
    ```

3. **Verify Persistence:** After several blocks are mined, check the PostgreSQL persistence:

      * Use `http://localhost:8000/docs#/ledger/get_ledger_blocks_ledger_blocks_get` to retrieve the full, immutable ledger chain from the database.

## 🛑 Shutdown

To stop and remove all services:

```bash
docker compose down
```
