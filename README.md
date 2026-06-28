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

## 2. System Architecture & Control Flow

The service uses a **Layered Monolith** pattern ensuring high modularity and clean separation of concerns:
- **API/Router Layer**: Endpoint mappings, request/response validation (Pydantic), and rate limiting.
- **Service Layer**: Pure business logic (e.g. JWT workflows, duplicate detection, Fisher-Yates short code shuffling, group assignment).
- **Repository Layer**: Data access isolation (SQLAlchemy repositories for PostgreSQL, Motor for MongoDB click logs).
- **Data Layer**: PostgreSQL (relational mappings), MongoDB (click stream logs), Redis (caching and rate-limiting).

### Request Control Flow (Redirect Path)
```mermaid
sequenceDiagram
    Client->>FastAPI Router: GET /{short_code}
    FastAPI Router->>Redis Cache: check cached mapping
    alt Cache Hit
        Redis Cache-->>FastAPI Router: return original_url
    else Cache Miss
        Redis Cache-->>FastAPI Router: null
        FastAPI Router->>PostgreSQL DB: query by short_code
        PostgreSQL DB-->>FastAPI Router: return URL record
        FastAPI Router->>Redis Cache: set cache with TTL
    end
    FastAPI Router-->>Client: 302 Redirect to original_url
    FastAPI Router->>FastAPI BackgroundTasks: record_click(short_code, IP, UA, Referrer)
    Note over FastAPI BackgroundTasks: Runs Asynchronously
    FastAPI BackgroundTasks->>PostgreSQL DB: increment SQL click_count atomically
    FastAPI BackgroundTasks->>MongoDB: insert ClickLog document (anonymized hash, geo-resolved, parsed device/browser)
```

---

## 3. Technology Stack

- **Framework**: FastAPI (async-first, automatic Swagger UI docs)
- **Databases**: 
  - PostgreSQL (relational mappings & sequence generators)
  - MongoDB (high-volume click logs stream)
- **Caching & Rate Limiting**: Redis
- **ORM / Clients**: SQLAlchemy (asyncpg async driver), Motor (async MongoDB driver)
- **Testing**: pytest (fakeredis + in-memory Mongo mock)
- **Linting**: Ruff

---

## 4. Scenario Breakdown: Decomposition, Execution & Validation

### Scenario A: Greenfield Build (Core URL Shortener)
- **Decomposition**:
  - Core database design (User, URL mappings, Refresh tokens).
  - Clean sequence-based Base62 code generator with HMAC shuffling.
  - SSRF checker blocking private/local IPs.
  - Cache-aside mapping lookup and sliding-window rate limiting in Redis.
- **Execution**: Developed the core schemas and repositories. Integrated asyncpg connections and Alembic initial migration. Implemented security helper routines using bcrypt and PyJWT.
- **Validation**: Written 37 unit and integration tests covering JWT expiration, token rotation, health metrics, redirect resolution, and SSRF validator edge cases.

### Scenario B: Brownfield Build (MongoDB Analytics & QR Codes)
- **Decomposition**:
  - Integrate MongoDB into local environments (Docker Compose).
  - Implement Motor async database adapter and ClickLog schema.
  - Parse headers (User-Agent, Referrer) and compute SHA-256 IP hashes.
  - Expose analytics pipelines and add cache-aside coverage for analytics requests in Redis.
  - Render QR Codes and return PNG binary stream objects.
- **Execution**: Uncommented MongoDB container blocks, added `motor` and `qrcode` libraries. Updated redirect router to extract headers and trigger background tasks. Implemented aggregation facets in MongoDB and cache lookups in CacheManager.
- **Validation**: Added `test_analytics_api.py` and `test_qr_api.py`. Created `MockMongoCollection` to execute the aggregations completely in-memory during tests.

### Scenario C: Ambiguous Scenario (Link Groups)
- **Decomposition**:
  - Address folder categorization: groups are isolated per-user.
  - Link groups to URLs: a one-to-many relationship using a foreign key constraint.
  - Cascade behavior: deleting a group must set URL group assignments to `null` instead of deleting the URLs.
- **Execution**: Handcrafted Alembic migration `002_link_groups.py` to create the `groups` table and link the database relation. Implemented `GroupRepository`, `GroupService`, and `group_router.py`.
- **Validation**: Added `test_group_api.py` verifying ownership barriers, URL assignments, and paginated listings.

---

## 5. Setup and Installation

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

## 6. Testing Approach, Limitations & Trade-offs

### Testing Approach
- **In-Memory Isolation**: Tests run on SQLite `:memory:` connections, registering custom callback handlers to mock PostgreSQL `nextval` sequence queries.
- **Cache Mocking**: Uses `fakeredis` connection managers to isolate Redis caches per test.
- **NoSQL Mocking**: Leverages an in-memory `MockMongoCollection` to execute aggregation pipelines (converting matched documents to facet results) without requiring a running Mongo instance.

### Limitations
- **SQLite Concurrency Lock**: SQLite `:memory:` locks the entire database connection during active transactions. The race-condition integration tests sequentially verify idempotency, while unit tests mock `IntegrityError` to verify recovery paths.
- **Geolocation Resolution**: Geographic country codes are resolved using a deterministic mock lookup stub based on client IP lengths. In production, this should hook into a GeoIP2 database or Cloudflare headers.
- **Background Tasks In-Memory**: FastAPI `BackgroundTasks` run in the application process memory. If the server crashes before task execution, click logs may be lost.

### Trade-offs
- **BackgroundTasks vs Message Queue**: We chose FastAPI `BackgroundTasks` instead of Celery/RabbitMQ to avoid operational complexity and hardware overhead, maintaining p99 redirection latency below 50ms at the cost of durability guarantees.
- **IP Address Hashing vs Raw Storage**: We hash client IPs using SHA-256 with a salt before logging to MongoDB. This satisfies GDPR compliance and user privacy at the cost of performing precise unique-visitor mappings across longer time spans.

---

## 7. Docker Build (End-to-End Containerization)

To run the entire app stack (FastAPI container, Postgres, Redis, and MongoDB) fully inside Docker:
```bash
docker-compose up --build
```
This builds the multi-stage FastAPI image, creates database schemas, and starts all storage and application containers.
