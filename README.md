# AI-Assisted URL Shortener Service

A production-grade URL shortener service built from scratch in Python using **FastAPI**, **PostgreSQL**, **Redis**, and **MongoDB**.

This service encompasses both Phase 1 (Greenfield build) and Phase 2 (Brownfield changes) of the URL Shortener architecture.

---

## 1. Features

### Phase 1: Greenfield Build
- **JWT Authentication**: User registration, login, and refresh token rotation.
- **Short URL Creation**: Generate unique short codes dynamically, support custom aliases, and handle optional URL expiration (TTL).
- **Idempotency**: Submitting the same original URL by the same user returns the existing short link.
- **SSRF Prevention**: The URL validator blocks internal addresses, localhost, and loopbacks to secure redirects.
- **High-Performance Redirects**: Redirects (`GET /{short_code}`) are resolved cache-first using Redis, targeting latencies under 50ms (p99).
- **Atomic Counters**: URL clicks are updated asynchronously using database atomic increments.
- **Sliding Window Rate Limiting**: Redis-backed limits per IP or authenticated User to prevent brute-force attacks.
- **API Health Checks**: Structured monitoring endpoint `/health` verifying PostgreSQL and Redis connections with latency metrics.

### [TRACE: ADDED] Phase 2: Brownfield Additions
- **High-Throughput MongoDB Traffic Logging**: Redirection clicks capture User-Agent metadata, referrer details, SHA-256 hashed anonymized client IP addresses, and geolocation countries. These are asynchronously ingested into a NoSQL store.
- **Click Analytics API**: Endpoint `GET /api/urls/{short_code}/analytics` computes aggregated statistics including daily traffic trends, top referrers, country distribution, device platforms, and browser metrics (owner-only access).
- **Redis Analytics Caching**: Aggregated analytics queries are cached in Redis with a 5-minute TTL to reduce read loads on MongoDB.
- **QR Code Streaming**: Endpoint `GET /api/urls/{short_code}/qr` generates and streams PNG QR Codes of shortened links.
- **Concurrent Request Race Condition Handler**: Rescues database UniqueConstraint violations on concurrent duplicate submissions by rolling back savepoints and returning existing codes idempotently.

### [TRACE: ADDED] Ambiguous Scenario: Link Groups
- **Problem Statement**: The requirement for "Link Groups" was ambiguous, leaving folder taxonomy, relationship schemas, and CRUD endpoints unspecified.
- **Resolution & Assumptions**:
  - **Ownership & Isolation**: Groups are user-specific collection folders. A user can only see, write to, and list their own folders.
  - **Relational Schema**: Implemented a one-to-many relationship using a new PostgreSQL `groups` table and a nullable `group_id` foreign key column on the `urls` table (with `ondelete="SET NULL"` so deleting a folder does not delete the short links themselves).
  - **Group Management API**:
    - `POST /api/groups`: Create a new link group folder.
    - `GET /api/groups`: List all groups owned by the authenticated user.
    - `POST /api/urls/{short_code}/group`: Assign a shortened URL to a group folder (or remove it by passing `null`).
    - `GET /api/groups/{group_id}/urls`: Retrieve paginated listings of shortened URLs associated with a specific group folder.

---

## 2. System Architecture

The service uses a **Layered Monolith** pattern:
- **API/Router Layer**: Endpoint mappings, request/response validation (Pydantic), and rate limiting.
- **Service Layer**: Pure business logic (e.g. JWT workflows, duplicate detection, Fisher-Yates short code shuffling, group assignment).
- **Repository Layer**: Data access isolation (SQLAlchemy repositories for PostgreSQL, Motor for MongoDB click logs).
- **Data Layer**: PostgreSQL (relational mappings), MongoDB (click stream logs), Redis (caching and rate-limiting).

---

## 3. Technology Stack

- **Framework**: FastAPI (async-first, automatic Swagger UI docs)
- **Databases**: 
  - PostgreSQL (relational mappings)
  - MongoDB (high-volume click logs stream)
- **Caching & Rate Limiting**: Redis
- **ORM / Clients**: SQLAlchemy (asyncpg async driver), Motor (async MongoDB driver)
- **Testing**: pytest (fakeredis + in-memory Mongo mock)
- **Linting**: Ruff

---

## 4. Setup and Installation

### Prerequisites

Ensure you have the following installed:
- Python 3.11+
- Docker and Docker Compose

### Local Development Setup

1. **Clone the repository and navigate to directory**:
   ```bash
   cd AI_Assisted_URL_Shortner
   ```

2. **Copy the environment configuration**:
   ```bash
   cp .env.example .env
   ```

3. **Spin up PostgreSQL, Redis, and MongoDB using Docker Compose**:
   ```bash
   docker-compose up -d
   ```

4. **Set up virtual environment & install dependencies**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   pip install -e ".[dev]"
   ```

5. **Run migrations**:
   ```bash
   alembic upgrade head
   ```

6. **Start the FastAPI application**:
   ```bash
   uvicorn app.main:app --reload
   ```
   The application will be running at [http://localhost:8000](http://localhost:8000). You can explore interactive Swagger docs at [http://localhost:8000/docs](http://localhost:8000/docs).

---

## 5. Running the Tests

To run the complete test suite (unit + integration tests):
1. **Ensure the test database exists**:
   Access Postgres and run:
   ```sql
   CREATE DATABASE urlshortener_test;
   ```
2. **Execute pytest**:
   ```bash
   pytest
   ```
   Pytest runs the migrations on the test database, uses `fakeredis` to isolate the cache, mocks MongoDB using in-memory mock collectors, executes the endpoints, and automatically rolls back all transactions after each test run.

---

## 6. Docker Build (End-to-End Containerization)

To run the entire app stack (FastAPI container, Postgres, Redis, and MongoDB) fully inside Docker:
```bash
docker-compose up --build
```
This builds the multi-stage FastAPI image, creates database schemas, and starts all storage and application containers.
