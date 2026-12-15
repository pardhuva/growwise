# Phase 1 -- Project Foundation and App Architecture

**Project:** Growwise\
**Status:** Technically implemented; end-to-end flow verified.

## 1. Phase goal

Establish the initial full-stack foundation for Growwise: a React
frontend communicating with a FastAPI backend, with PostgreSQL providing
persistent storage.

## 2. What we implemented

### 2.1 Frontend -- React + Vite

-   Initialized the React application using Vite.
-   Created the initial `App.jsx` interface.
-   Installed Axios for HTTP communication.
-   Created `src/services/api.js` to configure a reusable Axios instance
    pointing to the FastAPI backend.

**Responsibility:** Display the interface, collect user input, call
backend APIs, and show returned data.

### 2.2 Backend -- FastAPI

-   Initialized the FastAPI application in `app/main.py`.
-   Added the root (`/`) and health (`/health`) endpoints.
-   Configured CORS so the local React development server can
    communicate with FastAPI.
-   Registered the user router with `app.include_router()`.

**Responsibility:** Receive HTTP requests, match them to endpoints,
validate data, execute application logic, and return responses.

### 2.3 Database -- PostgreSQL

-   Installed and started PostgreSQL.
-   Created the `growwise` database.
-   Configured the application to connect to the local PostgreSQL
    instance.

**Responsibility:** Persist application data beyond the lifetime of an
individual request or application run.

### 2.4 SQLAlchemy database integration

Created `app/db/session.py` and configured:

-   `Settings`: loads the database URL from the backend `.env` file.
-   `engine`: SQLAlchemy's database engine, configured with the
    connection URL and `pool_pre_ping=True`.
-   `SessionLocal`: creates SQLAlchemy database sessions.
-   `Base`: declarative base class for ORM models.
-   `get_db()`: provides a session to an endpoint and closes it after
    the request's database work is complete.

The application uses SQLAlchemy ORM for Python-based database
interaction and Psycopg as the PostgreSQL driver.

**Database interaction path:** FastAPI endpoint → SQLAlchemy → Psycopg →
PostgreSQL.

### 2.5 Database migrations -- Alembic

-   Initialized Alembic in the backend.
-   Configured `alembic/env.py` to use the application's SQLAlchemy
    metadata, settings, engine, and model imports.
-   Generated a migration for the initial `users` table.
-   Applied the migration to PostgreSQL using `alembic upgrade head`.

**Important distinction:** - SQLAlchemy models describe the desired
database structure. - Alembic creates and applies versioned changes to
the actual database schema. - Generating a migration does not apply it;
`alembic upgrade head` applies it.

### 2.6 SQLAlchemy model

Created `app/models/user.py`.

The `User` model maps to the PostgreSQL `users` table and defines:

-   `id`: primary key.
-   `name`: required string.
-   `email`: required, unique string.

A SQLAlchemy model represents a database table; an instance of the model
represents a row.

### 2.7 Pydantic schemas

Created `app/schemas/user.py` with:

-   `UserCreate`: validates the data accepted when creating a user.
-   `UserResponse`: defines the structure returned by the API and
    supports serialization from ORM attributes using
    `from_attributes=True`.
-   `UserUpdate`: validates the data accepted when updating a user.

**Models vs. schemas:** - Models define database structure. - Schemas
define API input and output structure.

### 2.8 User API router and CRUD endpoints

Created `app/routers/users.py` and registered the router in `main.py`.

Implemented:

  Method   Endpoint             Purpose
  -------- -------------------- --------------------
  POST     `/users/`            Create a user
  GET      `/users/`            Retrieve all users
  GET      `/users/{user_id}`   Retrieve one user
  PUT      `/users/{user_id}`   Update a user
  DELETE   `/users/{user_id}`   Delete a user

The endpoints use `Depends(get_db)` to obtain a database session.
SQLAlchemy queries and modifies records, while the Pydantic response
schema shapes the returned data.

### 2.9 Frontend--backend integration

-   Used the shared Axios instance to call the user API.
-   Built a temporary React screen to submit a user's name and email.
-   Retrieved users from the backend and displayed them in the frontend.
-   Verified that a user created through React was persisted in
    PostgreSQL.

This confirmed the complete end-to-end integration.

## 3A. Visualize the complete request and response flow

When a user performs an action in the React frontend, the request
travels through these components:

``` text
React
  User action
     |
     v
Axios
  Sends HTTP request
     |
     v
FastAPI main
  Matches the HTTP method and URL
     |
     v
Router
  Executes the matching endpoint
     |
     v
Pydantic
  Validates request data
     |
     v
SQLAlchemy
  Python ORM operations are translated into SQL
     |
     v
Psycopg
  PostgreSQL database driver
     |
     v
PostgreSQL
  Executes the query
```

The result then travels back through the application: PostgreSQL returns
the query result, SQLAlchemy makes it available to the endpoint, FastAPI
serializes the response using the response schema, Axios receives the
JSON response, and React updates the interface.

**In short:** React → Axios → FastAPI → Router → Pydantic validation →
SQLAlchemy → Psycopg → PostgreSQL. The response returns to React through
the reverse path.

## 3. Complete request and response flow

For example, when a user submits the registration form:

1.  **React:** The user enters information and submits the form.
2.  **Axios:** Sends an HTTP request, such as `POST /users/`, to
    FastAPI.
3.  **FastAPI application:** Matches the HTTP method and URL to the
    registered router endpoint.
4.  **Pydantic request schema:** Validates the incoming request body
    before the endpoint function runs.
5.  **Router endpoint:** Executes the operation and its application
    logic.
6.  **SQLAlchemy ORM:** Uses Python objects and ORM methods to construct
    database operations and translate them into SQL.
7.  **Psycopg:** Sends the SQL to PostgreSQL through the database
    driver.
8.  **PostgreSQL:** Executes the query and returns the result.
9.  **SQLAlchemy and FastAPI:** The result is returned to the endpoint;
    FastAPI uses the response schema to serialize the response as JSON.
10. **Axios and React:** Axios receives the response, and React updates
    the interface.

**Key responsibilities:**

-   Router/endpoint: decides which operation to perform.
-   Pydantic schema: validates and structures API data.
-   SQLAlchemy: handles ORM-based database interaction.
-   Psycopg: communicates with PostgreSQL.
-   PostgreSQL: executes SQL and stores or retrieves data.

## 4. Simplified project structure

``` text
Growwise/
├── frontend/
│   └── src/
│       ├── services/
│       │   └── api.js
│       ├── App.jsx
│       └── main.jsx
│
├── backend/
│   ├── app/
│   │   ├── db/
│   │   │   └── session.py
│   │   ├── models/
│   │   │   └── user.py
│   │   ├── schemas/
│   │   │   └── user.py
│   │   ├── routers/
│   │   │   └── users.py
│   │   └── main.py
│   ├── alembic/
│   ├── alembic.ini
│   └── .env                 # Local secret configuration; do not commit
│
├── phases/
│   └── PHASE_1.md
├── .gitignore
└── MASTER_ROADMAP.md
```

This is a simplified view; generated files and other project
documentation are omitted.

## 5. Verification completed

-   FastAPI starts successfully.
-   React starts successfully.
-   React can communicate with FastAPI.
-   PostgreSQL connection was verified.
-   Alembic successfully created and applied the initial migration.
-   The `users` and `alembic_version` tables were visible in PostgreSQL.
-   User CRUD endpoints were implemented and tested through Swagger UI.
-   A user created through the React frontend appeared in the frontend
    list and was confirmed in PostgreSQL.

## 6. Key concepts learned

-   Frontend and backend responsibilities.
-   HTTP requests and REST API routing.
-   CORS and cross-origin browser requests.
-   SQLAlchemy engine, sessions, ORM models, and dependency injection.
-   PostgreSQL database and tables.
-   Alembic migrations and schema versioning.
-   Difference between SQLAlchemy models and Pydantic schemas.
-   CRUD operations.
-   End-to-end frontend, backend, and database integration.

## 7. Scope notes and next phase

The user CRUD implementation is a foundational integration exercise, not
the finished authentication system. Authentication, password hashing,
JWT-based access, protected endpoints, and complete student profiles
belong to Phase 2.

A separate service layer can be introduced as business logic grows,
rather than adding unnecessary abstraction to this initial foundation.

## 8. Phase 1 outcome

The core technical goal was achieved: Growwise has a working React
frontend, FastAPI backend, PostgreSQL database, SQLAlchemy integration,
Alembic migrations, and tested user CRUD functionality. A user can be
created through the frontend, persisted in PostgreSQL, retrieved through
the API, and displayed in React.

**Phase 1 technical implementation: complete.**\
**Repository documentation and Git commit/push: track separately until
confirmed.**
