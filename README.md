# AI-Assisted URL Shortener Service

A production-grade URL shortener service built from scratch in Python using **FastAPI**, **PostgreSQL**, and **Redis**.

This service serves as Phase 1 (Greenfield build) of the AI-Assisted Software Engineering assignment. Phase 2 (Brownfield analytics system, MongoDB integration, QR codes, bulk shorteners, etc.) will build directly on this architecture.

---

## 1. Features (Phase 1 Greenfield)

- **JWT Authentication**: User registration, login, and refresh token rotation.
- **Short URL Creation**: Generate unique short codes dynamically, support custom aliases, and handle optional URL expiration (TTL).
- **Idempotency**: Submitting the same original URL by the same user returns the existing short link.
- **SSRF Prevention**: The URL validator blocks internal addresses, localhost, and loopbacks to secure redirects.
- **High-Performance Redirects**: Redirects (`GET /{short_code}`) are resolved cache-first using Redis, targeting latencies under 50ms (p99).
- **Atomic Counters**: URL clicks are updated asynchronously using database atomic increments.
- **Sliding Window Rate Limiting**: Redis-backed limits per IP or authenticated User to prevent brute-force attacks.
- **API Health Checks**: Structured monitoring endpoint `/health` verifying PostgreSQL and Redis connections with latency metrics.

---

## 2. System Architecture

The service uses a **Layered Monolith** pattern:
- **API/Router Layer**: Endpoint mappings, request/response validation (Pydantic), and rate limiting.
- **Service Layer**: Pure business logic (e.g. JWT workflows, duplicate detection, Fisher-Yates short code shuffling).
- **Repository Layer**: Data access isolation (SQLAlchemy repositories).
- **Data Layer**: PostgreSQL for persistence, Redis for caching and rate-limiting.

---

## 3. Technology Stack

- **Framework**: FastAPI (async-first, automatic Swagger UI docs)
- **Database**: PostgreSQL (ACID-compliant relational storage)
- **Caching & Rate Limiting**: Redis
- **ORM**: SQLAlchemy (asyncpg async driver)
- **Testing**: pytest (fakeredis + mock test sessions)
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

3. **Spin up PostgreSQL and Redis using Docker Compose**:
   ```bash
   docker-compose up -d postgres redis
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
   Pytest runs the migrations on the test database, uses `fakeredis` to isolate the cache, executes the endpoints, and automatically rolls back all transactions after each test run.

---

## 6. Docker Build (End-to-End Containerization)

To run the entire app stack (fastapi container, database, and cache) fully inside Docker:
```bash
docker-compose up --build
```
This builds the multi-stage FastAPI image, creates the PostgreSQL database schema automatically, initializes Redis, and starts the service.
