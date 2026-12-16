"""Idempotent seed data for Growwise Phase 3 career hierarchy and question bank."""

from sqlalchemy.orm import Session

from app.db.question_bank import MORE_QUESTIONS
from app.db.session import SessionLocal
from app.models.catalog import (
    CareerField,
    CareerFieldSkill,
    Question,
    Skill,
    SkillAlias,
    TechnologyPath,
    TechnologyPathSkill,
    Topic,
)

CAREER_FIELDS = [
    {
        "slug": "backend-engineering",
        "name": "Backend Engineering",
        "description": (
            "Design, build, secure, and scale server-side APIs, databases, "
            "and distributed backend services."
        ),
    }
]

TECHNOLOGY_PATHS = [
    {
        "career_field_slug": "backend-engineering",
        "slug": "python-fastapi",
        "name": "Python + FastAPI",
        "description": "Modern async Python APIs with FastAPI, Pydantic, and SQLAlchemy.",
    },
    {
        "career_field_slug": "backend-engineering",
        "slug": "python-django",
        "name": "Python + Django",
        "description": "Batteries-included backend development with Django and Django REST Framework.",
    },
    {
        "career_field_slug": "backend-engineering",
        "slug": "nodejs-express",
        "name": "JavaScript + Node.js + Express",
        "description": "Event-driven JavaScript backend services using Node.js and Express.",
    },
    {
        "career_field_slug": "backend-engineering",
        "slug": "java-spring-boot",
        "name": "Java + Spring Boot",
        "description": "Enterprise backend services with Java, Spring Boot, and JPA/Hibernate.",
    },
]

SKILLS = [
    # Common backend skills
    {
        "slug": "http-rest-apis",
        "name": "HTTP and REST APIs",
        "description": "HTTP methods, status codes, headers, idempotency, and RESTful resource design.",
    },
    {
        "slug": "database-fundamentals",
        "name": "Database Fundamentals",
        "description": "Relational modeling, SQL queries, indexes, joins, and ACID transactions.",
    },
    {
        "slug": "auth-and-security",
        "name": "Authentication and Authorization",
        "description": "Password hashing, JWTs, OAuth2 bearer flows, RBAC, and web API security.",
    },
    {
        "slug": "caching",
        "name": "Caching",
        "description": "Cache-aside patterns, TTL expiration, cache invalidation, and hit ratios.",
    },
    {
        "slug": "system-design",
        "name": "System Design",
        "description": "API gateways, load balancers, rate limiting, queues, and fault tolerance.",
    },
    {
        "slug": "scalability",
        "name": "Scalability",
        "description": "Horizontal scaling, stateless services, database read replicas, and bottlenecks.",
    },
    # Shared Python skill
    {
        "slug": "python",
        "name": "Python",
        "description": "Core Python data structures, OOP, typing, exceptions, and virtual environments.",
    },
    # Python + FastAPI skills
    {
        "slug": "fastapi",
        "name": "FastAPI",
        "description": "Dependency injection, Pydantic validation, routers, and OpenAPI schemas.",
    },
    {
        "slug": "sqlalchemy",
        "name": "SQLAlchemy",
        "description": "SQLAlchemy 2.x ORM models, relationships, sessions, and query optimization.",
    },
    {
        "slug": "python-async",
        "name": "Python Asynchronous Programming",
        "description": "asyncio event loop, async/await coroutines, and avoiding blocking I/O.",
    },
    # Python + Django skills
    {
        "slug": "django-drf",
        "name": "Django & DRF",
        "description": "Django views, serializers, viewsets, permissions, and middleware.",
    },
    {
        "slug": "django-orm",
        "name": "Django ORM",
        "description": "QuerySets, select_related, prefetch_related, and migrations.",
    },
    # Node.js + Express skills
    {
        "slug": "javascript",
        "name": "JavaScript",
        "description": "ES6+ closures, prototypes, promises, destructuring, and modules.",
    },
    {
        "slug": "nodejs",
        "name": "Node.js",
        "description": "Node runtime, streams, buffers, module resolution, and error handling.",
    },
    {
        "slug": "express",
        "name": "Express.js",
        "description": "Express routing, middleware chains, error handlers, and request parsing.",
    },
    {
        "slug": "node-event-loop",
        "name": "Event Loop and Asynchronous Programming",
        "description": "Call stack, microtasks, macrotasks, libuv thread pool, and async patterns.",
    },
    # Java + Spring Boot skills
    {
        "slug": "java",
        "name": "Java",
        "description": "Core Java OOP, collections, streams, generics, and exception handling.",
    },
    {
        "slug": "spring-boot",
        "name": "Spring Boot",
        "description": "Spring IoC container, dependency injection, REST controllers, and profiles.",
    },
    {
        "slug": "jpa-hibernate",
        "name": "JPA & Hibernate",
        "description": "Entity mapping, fetch strategies, transactions, and N+1 prevention.",
    },
    # Skills many jobs ask for, whatever the stack. They belong to no track, so
    # only assessments for a job cover them.
    {
        "slug": "dsa",
        "name": "Data Structures and Algorithms",
        "description": "Choosing data structures, time complexity, searching, sorting, and graphs. Concepts only, not coding.",
    },
    {
        "slug": "git",
        "name": "Git",
        "description": "Commits, history, branches, undoing changes, and working in a team.",
    },
    {
        "slug": "docker",
        "name": "Docker",
        "description": "Images, layers, containers, ports, volumes, and Compose.",
    },
    {
        "slug": "ci-cd",
        "name": "CI/CD",
        "description": "Automated builds and tests, secrets, deployments, and rollbacks.",
    },
    {
        "slug": "message-queues",
        "name": "Message Queues",
        "description": "Producers, consumers, delivery guarantees, ordering, and failures.",
    },
]

# Other names job descriptions use. Everyday words that could match by accident,
# such as "rest", "express" or "spring" alone, are left out on purpose.
SKILL_ALIASES = {
    "http-rest-apis": [
        "http", "rest api", "rest apis", "restful", "restful api", "restful apis",
        "api design", "api development", "web services",
    ],
    "database-fundamentals": [
        "sql", "postgresql", "postgres", "mysql", "relational database",
        "relational databases", "rdbms", "database", "databases",
    ],
    "auth-and-security": [
        "authentication", "authorization", "oauth", "oauth2", "jwt", "rbac",
    ],
    "caching": ["cache", "redis", "memcached"],
    "system-design": ["distributed systems", "microservices"],
    "scalability": ["horizontal scaling", "high availability"],
    "python": ["python3", "python 3"],
    "fastapi": ["fast api", "pydantic"],
    "sqlalchemy": ["sql alchemy"],
    "python-async": ["asyncio", "async python", "python async"],
    "django-drf": ["django", "drf", "django rest framework"],
    "javascript": ["js", "es6", "ecmascript"],
    "nodejs": ["node", "nodejs", "node js"],
    "express": ["expressjs", "express js"],
    "node-event-loop": ["event loop"],
    "java": ["core java", "java 8", "java 11", "java 17", "java 21"],
    "spring-boot": ["springboot", "spring framework", "spring mvc"],
    "jpa-hibernate": ["hibernate", "jpa", "spring data jpa"],
    "dsa": [
        "dsa", "data structures", "algorithms", "data structures & algorithms",
        "algorithms and data structures",
    ],
    "git": ["github", "version control"],
    "docker": ["containers", "containerization", "docker compose"],
    "ci-cd": [
        "cicd", "ci cd", "continuous integration", "continuous delivery",
        "continuous deployment", "github actions", "jenkins", "gitlab ci",
    ],
    "message-queues": [
        "message queue", "message broker", "message brokers", "messaging queues",
        "kafka", "apache kafka", "rabbitmq", "sqs",
    ],
}

CAREER_FIELD_SKILLS = {
    "backend-engineering": [
        "http-rest-apis",
        "database-fundamentals",
        "auth-and-security",
        "caching",
        "system-design",
        "scalability",
    ]
}

TECHNOLOGY_PATH_SKILLS = {
    "python-fastapi": ["python", "fastapi", "sqlalchemy", "python-async"],
    "python-django": ["python", "django-drf", "django-orm"],
    "nodejs-express": ["javascript", "nodejs", "express", "node-event-loop"],
    "java-spring-boot": ["java", "spring-boot", "jpa-hibernate"],
}

TOPICS = [
    ("http-rest-apis", "http-methods-status", "HTTP Methods & Status Codes"),
    ("http-rest-apis", "rest-design", "REST API Design & Idempotency"),
    ("database-fundamentals", "sql-indexing", "SQL & Indexing"),
    ("database-fundamentals", "transactions-acid", "Transactions & ACID"),
    ("auth-and-security", "password-hashing", "Password Hashing & Storage"),
    ("auth-and-security", "jwt-bearer", "JWT & Bearer Authentication"),
    ("caching", "cache-patterns", "Cache-Aside & TTL"),
    ("caching", "cache-invalidation", "Cache Invalidation & Consistency"),
    ("system-design", "traffic-control", "Load Balancing & Rate Limiting"),
    ("system-design", "async-queues", "Message Queues & Resilience"),
    ("scalability", "horizontal-scaling", "Stateless Horizontal Scaling"),
    ("scalability", "db-scaling", "Read Replicas & Partitioning"),
    ("python", "python-core", "Data Structures & Typing"),
    ("python", "python-oop", "Decorators, Context Managers & Exceptions"),
    ("fastapi", "fastapi-validation", "Pydantic & Path/Body Validation"),
    ("fastapi", "fastapi-di", "Dependency Injection & Routers"),
    ("sqlalchemy", "sqlalchemy-models", "Models, Sessions & Relationships"),
    ("sqlalchemy", "sqlalchemy-perf", "Eager Loading & N+1 Queries"),
    ("python-async", "asyncio-basics", "Coroutines & Event Loop"),
    ("python-async", "async-pitfalls", "Blocking I/O & Concurrency"),
    ("django-drf", "drf-serializers", "Serializers & Views"),
    ("django-drf", "drf-permissions", "Permissions & Middleware"),
    ("django-orm", "django-querysets", "QuerySet Optimization"),
    ("django-orm", "django-migrations", "Migrations & Transactions"),
    ("javascript", "js-closures-promises", "Closures & Promises"),
    ("javascript", "js-es6", "Modules & Async/Await"),
    ("nodejs", "node-runtime", "Modules & Streams"),
    ("nodejs", "node-errors", "Process & Error Handling"),
    ("express", "express-middleware", "Middleware Pipeline"),
    ("express", "express-routing", "Routing & Error Middleware"),
    ("node-event-loop", "event-loop-phases", "Microtasks & Event Loop Phases"),
    ("node-event-loop", "libuv-concurrency", "Non-Blocking I/O & Worker Threads"),
    ("java", "java-collections", "Collections & Streams"),
    ("java", "java-concurrency", "OOP & Concurrency"),
    ("spring-boot", "spring-ioc", "Dependency Injection & Beans"),
    ("spring-boot", "spring-web", "Controllers & Validation"),
    ("jpa-hibernate", "jpa-entities", "Entity Mapping & Fetch Types"),
    ("jpa-hibernate", "jpa-transactions", "Transactions & N+1 Queries"),
    ("dsa", "dsa-structures", "Data Structures & Complexity"),
    ("dsa", "dsa-algorithms", "Searching & Graph Algorithms"),
    ("git", "git-history", "Commits & History"),
    ("git", "git-teamwork", "Branches & Teamwork"),
    ("docker", "docker-images", "Images & Layers"),
    ("docker", "docker-running", "Ports, Networks & Volumes"),
    ("ci-cd", "ci-pipelines", "Pipelines & Secrets"),
    ("ci-cd", "cd-releases", "Releases & Rollbacks"),
    ("message-queues", "mq-delivery", "Producers, Consumers & Delivery"),
    ("message-queues", "mq-reliability", "Ordering, Retries & Failures"),
]


def _mcq(
    skill: str,
    topic: str,
    difficulty: str,
    prompt: str,
    options: list[tuple[str, str]],
    correct: str,
    explanation: str,
) -> dict:
    return {
        "skill_slug": skill,
        "topic_slug": topic,
        "question_type": "mcq",
        "difficulty": difficulty,
        "prompt": prompt,
        "options": [{"key": k, "text": v} for k, v in options],
        "correct_answer": correct,
        "accepted_answers": None,
        "explanation": explanation,
    }


def _obj(
    skill: str,
    topic: str,
    difficulty: str,
    prompt: str,
    correct: str,
    accepted: list[str] | None,
    explanation: str,
) -> dict:
    return {
        "skill_slug": skill,
        "topic_slug": topic,
        "question_type": "objective",
        "difficulty": difficulty,
        "prompt": prompt,
        "options": None,
        "correct_answer": correct,
        "accepted_answers": accepted,
        "explanation": explanation,
    }


QUESTIONS = [
    # Common: HTTP & REST APIs
    _mcq(
        "http-rest-apis",
        "http-methods-status",
        "beginner",
        "Which HTTP status code is most appropriate when a POST request creates a new resource?",
        [("A", "200 OK"), ("B", "201 Created"), ("C", "204 No Content"), ("D", "400 Bad Request")],
        "B",
        "201 Created indicates a request succeeded and resulted in one or more new resources being created.",
    ),
    _mcq(
        "http-rest-apis",
        "rest-design",
        "intermediate",
        "Which HTTP methods are defined as idempotent by the HTTP specification?",
        [("A", "POST and PATCH"), ("B", "GET, PUT, and DELETE"), ("C", "POST and PUT"), ("D", "GET and POST")],
        "B",
        "Repeating GET, PUT, or DELETE requests produces the same server state as a single request.",
    ),
    _obj(
        "http-rest-apis",
        "http-methods-status",
        "advanced",
        "What HTTP status code should an API return when a client has valid credentials (authenticated) but lacks permission for the resource?",
        "403",
        ["403 forbidden"],
        "401 means unauthenticated; 403 Forbidden means authenticated but unauthorized.",
    ),
    # Common: Database Fundamentals
    _mcq(
        "database-fundamentals",
        "sql-indexing",
        "beginner",
        "What is the primary purpose of adding a B-tree index on a PostgreSQL column used in WHERE filters?",
        [
            ("A", "Reduce disk space used by the table"),
            ("B", "Speed up read lookups at the cost of extra write overhead"),
            ("C", "Automatically encrypt column values"),
            ("D", "Prevent NULL values in the column"),
        ],
        "B",
        "Indexes accelerate SELECT lookups and sorting while adding storage and write maintenance overhead.",
    ),
    _mcq(
        "database-fundamentals",
        "transactions-acid",
        "intermediate",
        "In ACID transactions, what does Atomicity guarantee?",
        [
            ("A", "Concurrent transactions never see uncommitted writes"),
            ("B", "All operations in a transaction succeed together or none are applied"),
            ("C", "Data remains encrypted on disk"),
            ("D", "Queries run in under 10 milliseconds"),
        ],
        "B",
        "Atomicity guarantees all-or-nothing execution across statements within a transaction.",
    ),
    _mcq(
        "database-fundamentals",
        "sql-indexing",
        "advanced",
        "Given a composite index on (user_id, created_at), which query can best utilize the leading edge of the index?",
        [
            ("A", "WHERE created_at > '2026-01-01'"),
            ("B", "WHERE user_id = 42 AND created_at > '2026-01-01'"),
            ("C", "WHERE LOWER(email) = 'a@b.com'"),
            ("D", "ORDER BY id DESC"),
        ],
        "B",
        "B-tree composite indexes efficiently serve predicates filtering on the leftmost column(s).",
    ),
    # Common: Authentication & Authorization
    _mcq(
        "auth-and-security",
        "password-hashing",
        "beginner",
        "Why should user passwords be stored using Argon2 or bcrypt instead of SHA-256?",
        [
            ("A", "SHA-256 is reversible"),
            ("B", "Argon2/bcrypt are intentionally slow, salted, and memory/work-hardened against brute-force attacks"),
            ("C", "PostgreSQL cannot store SHA-256 strings"),
            ("D", "Argon2 produces shorter strings"),
        ],
        "B",
        "Fast general-purpose hashes like SHA-256 can be brute-forced rapidly on GPUs; Argon2 adds per-user salts and memory hardness.",
    ),
    _mcq(
        "auth-and-security",
        "jwt-bearer",
        "intermediate",
        "What happens if an attacker modifies the `sub` claim inside an HS256-signed JWT without knowing the signing secret?",
        [
            ("A", "The server accepts the new user ID"),
            ("B", "Signature verification fails and the token is rejected"),
            ("C", "The token automatically refreshes"),
            ("D", "Only expiration validation fails"),
        ],
        "B",
        "The HMAC-SHA256 signature covers header and payload, so tampering invalidates the signature.",
    ),
    _obj(
        "auth-and-security",
        "jwt-bearer",
        "advanced",
        "Which standard JWT claim specifies the token's expiration timestamp?",
        "exp",
        None,
        "The `exp` (Expiration Time) registered claim defines when a JWT must no longer be accepted.",
    ),
    # Common: Caching
    _mcq(
        "caching",
        "cache-patterns",
        "beginner",
        "In a cache-aside strategy, what does the application do on a cache miss?",
        [
            ("A", "Return HTTP 404 immediately"),
            ("B", "Read from the database, write the value into the cache, and return it"),
            ("C", "Restart the cache server"),
            ("D", "Write directly to the cache and skip the database"),
        ],
        "B",
        "On a cache miss, cache-aside fetches from the source database and populates the cache for future reads.",
    ),
    _mcq(
        "caching",
        "cache-invalidation",
        "intermediate",
        "What risk does a very long TTL without invalidation introduce when underlying database records change?",
        [
            ("A", "Database deadlock"),
            ("B", "Stale data served to clients"),
            ("C", "Increased SQL syntax errors"),
            ("D", "JWT signature mismatch"),
        ],
        "B",
        "Serving cached entries after database updates without invalidation causes stale reads until TTL expiry.",
    ),
    _mcq(
        "caching",
        "cache-invalidation",
        "advanced",
        "What is a cache stampede (thundering herd)?",
        [
            ("A", "Multiple clients simultaneously missing an expired hot key and hitting the origin database"),
            ("B", "A cache server running out of TCP ports"),
            ("C", "Storing JSON instead of binary in Redis"),
            ("D", "Duplicating database indexes"),
        ],
        "A",
        "When a popular key expires, concurrent misses can overwhelm the backing database unless mitigated with locking or probabilistic refresh.",
    ),
    # Common: System Design
    _mcq(
        "system-design",
        "traffic-control",
        "beginner",
        "What is the primary role of a reverse proxy / load balancer in front of backend API instances?",
        [
            ("A", "Compile Python bytecode"),
            ("B", "Distribute incoming traffic across healthy backend instances"),
            ("C", "Replace relational databases"),
            ("D", "Hash passwords in the browser"),
        ],
        "B",
        "Load balancers distribute client traffic across backend servers and avoid routing to unhealthy instances.",
    ),
    _mcq(
        "system-design",
        "traffic-control",
        "intermediate",
        "Which HTTP status code is standard when a client exceeds an API rate limit?",
        [("A", "409 Conflict"), ("B", "429 Too Many Requests"), ("C", "502 Bad Gateway"), ("D", "304 Not Modified")],
        "B",
        "429 Too Many Requests signals that the client has sent too many requests in a given timeframe.",
    ),
    _mcq(
        "system-design",
        "async-queues",
        "advanced",
        "Why do backend systems offload long-running tasks like sending emails or generating PDFs to background queues?",
        [
            ("A", "To keep HTTP request handlers fast and resilient to transient worker failures"),
            ("B", "Because HTTP cannot send JSON"),
            ("C", "To bypass authentication"),
            ("D", "To eliminate the need for logging"),
        ],
        "A",
        "Decoupling slow or retryable work into queues prevents HTTP timeouts and improves resilience.",
    ),
    # Common: Scalability
    _mcq(
        "scalability",
        "horizontal-scaling",
        "beginner",
        "Why should backend API servers be stateless for horizontal scaling?",
        [
            ("A", "So any server instance can handle any client request without relying on local memory session state"),
            ("B", "So the server needs no database"),
            ("C", "To prevent HTTPS usage"),
            ("D", "To avoid using environment variables"),
        ],
        "A",
        "Stateless instances allow load balancers to route requests freely and scale instances up or down.",
    ),
    _mcq(
        "scalability",
        "db-scaling",
        "intermediate",
        "Which database scaling technique helps offload heavy read traffic from a primary PostgreSQL instance?",
        [
            ("A", "Removing all foreign keys"),
            ("B", "Adding read replicas"),
            ("C", "Storing passwords in plaintext"),
            ("D", "Disabling connection pooling"),
        ],
        "B",
        "Read replicas asynchronously replicate changes from the primary and serve read-only queries.",
    ),
    _mcq(
        "scalability",
        "db-scaling",
        "advanced",
        "What is a common trade-off when reading immediately from an asynchronous read replica right after a write on the primary?",
        [
            ("A", "Replication lag may cause the user not to see their own recent write"),
            ("B", "SQL injection becomes possible"),
            ("C", "Primary keys change automatically"),
            ("D", "HTTP GET switches to POST"),
        ],
        "A",
        "Asynchronous replication introduces brief lag, affecting read-your-own-writes consistency unless routed to primary.",
    ),
    # Shared: Python
    _mcq(
        "python",
        "python-core",
        "beginner",
        "Which Python built-in collection guarantees O(1) average-time membership checks (`x in items`)?",
        [("A", "list"), ("B", "tuple"), ("C", "set"), ("D", "str")],
        "C",
        "Python sets and dicts use hash tables, providing O(1) average membership lookup.",
    ),
    _mcq(
        "python",
        "python-oop",
        "intermediate",
        "Why is using a mutable default argument like `def add_item(x, items=[])` dangerous in Python?",
        [
            ("A", "Lists cannot hold integers"),
            ("B", "The default list is created once at function definition and shared across calls"),
            ("C", "Python raises a SyntaxError"),
            ("D", "It disables garbage collection"),
        ],
        "B",
        "Default arguments are evaluated once when `def` executes, so mutating them persists across calls.",
    ),
    _obj(
        "python",
        "python-oop",
        "advanced",
        "Which dunder method must a synchronous context manager implement alongside `__enter__`?",
        "__exit__",
        None,
        "A synchronous context manager implements `__enter__` and `__exit__` for setup and cleanup.",
    ),
    # Python + FastAPI: FastAPI
    _mcq(
        "fastapi",
        "fastapi-validation",
        "beginner",
        "How does FastAPI validate JSON request bodies automatically?",
        [
            ("A", "Using SQLAlchemy table definitions directly"),
            ("B", "Using Pydantic BaseModel type annotations"),
            ("C", "Using browser localStorage"),
            ("D", "Using Jinja2 templates"),
        ],
        "B",
        "FastAPI uses Pydantic models for request parsing, validation, and OpenAPI schema generation.",
    ),
    _mcq(
        "fastapi",
        "fastapi-di",
        "intermediate",
        "What is the primary role of `Depends(...)` in a FastAPI route handler?",
        [
            ("A", "Run database migrations on every request"),
            ("B", "Inject reusable dependencies such as DB sessions and current authenticated users"),
            ("C", "Compile TypeScript code"),
            ("D", "Encrypt responses with AES"),
        ],
        "B",
        "FastAPI's dependency injection system resolves shared concerns like `get_db` and `get_current_user`.",
    ),
    _mcq(
        "fastapi",
        "fastapi-di",
        "advanced",
        "When a FastAPI dependency uses `yield` (e.g., yielding a DB session), when does the code after `yield` execute?",
        [
            ("A", "Before the route handler runs"),
            ("B", "Only if the app restarts"),
            ("C", "After the response is sent (cleanup phase), even if an exception occurred"),
            ("D", "Only on HTTP GET requests"),
        ],
        "C",
        "Code after `yield` runs during teardown after the path operation finishes, ensuring resources like DB sessions close.",
    ),
    # Python + FastAPI: SQLAlchemy
    _mcq(
        "sqlalchemy",
        "sqlalchemy-models",
        "beginner",
        "In SQLAlchemy 2.x, what does `unique=True` on a `ForeignKey` column enforce in a 1-to-1 relationship?",
        [
            ("A", "Every row must have a NULL foreign key"),
            ("B", "At most one child row can reference each parent row"),
            ("C", "Multiple children can share the same parent"),
            ("D", "The table cannot be migrated"),
        ],
        "B",
        "A unique constraint on the foreign key column enforces 1-to-1 cardinality at the database level.",
    ),
    _mcq(
        "sqlalchemy",
        "sqlalchemy-perf",
        "intermediate",
        "What causes the N+1 query problem in SQLAlchemy?",
        [
            ("A", "Using too many indexes"),
            ("B", "Fetching N parent rows and issuing a separate lazy-load query per parent to read its relationship"),
            ("C", "Committing inside a transaction"),
            ("D", "Using `pool_pre_ping=True`"),
        ],
        "B",
        "Lazy loading relationships inside a loop triggers 1 query for the list plus N queries for related rows.",
    ),
    _obj(
        "sqlalchemy",
        "sqlalchemy-perf",
        "advanced",
        "Name a SQLAlchemy loader option (`selectinload` or `joinedload`) commonly used to eagerly load a 1-to-many collection in a separate `IN` query.",
        "selectinload",
        ["sqlalchemy.orm.selectinload"],
        "`selectinload` issues a single second `SELECT ... WHERE fk IN (...)` query, avoiding row multiplication on collections.",
    ),
    # Python + FastAPI: Python Async
    _mcq(
        "python-async",
        "asyncio-basics",
        "beginner",
        "Which keyword pauses a coroutine until an awaitable completes without blocking the event loop?",
        [("A", "yield from"), ("B", "await"), ("C", "sleep"), ("D", "thread")],
        "B",
        "`await` suspends the current coroutine so the event loop can schedule other tasks.",
    ),
    _mcq(
        "python-async",
        "async-pitfalls",
        "intermediate",
        "Why is calling `time.sleep(5)` inside an `async def` FastAPI route harmful?",
        [
            ("A", "It blocks the entire event loop thread for 5 seconds, stalling concurrent async requests"),
            ("B", "Python forbids importing `time` in async files"),
            ("C", "It deletes the SQLAlchemy engine"),
            ("D", "It converts GET into POST"),
        ],
        "A",
        "`time.sleep` is synchronous and blocks the event loop thread; use `await asyncio.sleep(...)` instead.",
    ),
    _mcq(
        "python-async",
        "async-pitfalls",
        "advanced",
        "How does FastAPI execute a standard synchronous `def` route handler safely without blocking the main asyncio event loop?",
        [
            ("A", "It runs it in an external AnyIO worker threadpool"),
            ("B", "It converts it into JavaScript"),
            ("C", "It skips middleware"),
            ("D", "It forces single-user mode"),
        ],
        "A",
        "FastAPI dispatches synchronous `def` endpoints to a threadpool while running `async def` endpoints directly on the event loop.",
    ),
    # Python + Django
    _mcq(
        "django-drf",
        "drf-serializers",
        "beginner",
        "In Django REST Framework, what is the primary job of a Serializer?",
        [
            ("A", "Manage PostgreSQL backups"),
            ("B", "Validate incoming payloads and convert model instances to/from JSON"),
            ("C", "Render React components"),
            ("D", "Replace URL routing"),
        ],
        "B",
        "DRF Serializers handle deserialization/validation of request data and serialization of model instances.",
    ),
    _mcq(
        "django-drf",
        "drf-serializers",
        "intermediate",
        "When writing custom field-level validation on a DRF Serializer for `email`, what method signature does DRF invoke automatically?",
        [
            ("A", "`check_email(self, value)`"),
            ("B", "`validate_email(self, value)`"),
            ("C", "`clean_field_email(self)`"),
            ("D", "`on_email_parse(self, data)`"),
        ],
        "B",
        "DRF automatically calls `validate_<field_name>(self, value)` during `serializer.is_valid()`.",
    ),
    _mcq(
        "django-orm",
        "django-migrations",
        "beginner",
        "Which Django management command generates migration files from changes detected in `models.py`?",
        [("A", "migrate"), ("B", "makemigrations"), ("C", "sqlmigrate"), ("D", "check")],
        "B",
        "`makemigrations` inspects model changes and creates new migration scripts; `migrate` applies them.",
    ),
    _mcq(
        "django-orm",
        "django-querysets",
        "intermediate",
        "Which Django ORM method uses a SQL JOIN to fetch single-valued ForeignKey or OneToOne related objects in one query?",
        [("A", "select_related"), ("B", "annotate"), ("C", "aggregate"), ("D", "defer")],
        "A",
        "`select_related` performs a SQL JOIN for single-valued relationships; `prefetch_related` is used for reverse/M2M sets.",
    ),
    _obj(
        "django-orm",
        "django-querysets",
        "advanced",
        "Which Django ORM method fetches reverse ForeignKey or ManyToMany relationships using a separate `IN` query and joins them in Python?",
        "prefetch_related",
        None,
        "`prefetch_related` executes a separate lookup for multi-valued relationships and joins results in Python.",
    ),
    _mcq(
        "django-drf",
        "drf-permissions",
        "advanced",
        "When does DRF run `has_object_permission` compared to `has_permission`?",
        [
            ("A", "Before authentication runs"),
            ("B", "Only when `get_object()` is called on detail views, after view-level `has_permission` passes"),
            ("C", "Only on POST list creation"),
            ("D", "Only in `manage.py migrate`"),
        ],
        "B",
        "View-level `has_permission` runs first; `has_object_permission` runs inside `check_object_permissions` on object retrieval.",
    ),
    # Node.js + Express: JavaScript
    _mcq(
        "javascript",
        "js-closures-promises",
        "beginner",
        "What does `Promise.all([p1, p2])` do if `p1` rejects?",
        [
            ("A", "It waits for `p2` and resolves anyway"),
            ("B", "It immediately rejects with `p1`'s rejection reason"),
            ("C", "It converts the error to `null`"),
            ("D", "It retries `p1` three times"),
        ],
        "B",
        "`Promise.all` fails fast and rejects as soon as any input promise rejects.",
    ),
    _mcq(
        "javascript",
        "js-es6",
        "intermediate",
        "Which operator checks strict equality without implicit type coercion in JavaScript?",
        [("A", "=="), ("B", "==="), ("C", "="), ("D", "!=")],
        "B",
        "`===` compares both type and value without coercion.",
    ),
    _mcq(
        "javascript",
        "js-closures-promises",
        "advanced",
        "What is a closure in JavaScript?",
        [
            ("A", "Closing a TCP socket in Node.js"),
            ("B", "A function bundled with references to its lexical outer scope variables"),
            ("C", "A syntax error in strict mode"),
            ("D", "A class constructor without `new`"),
        ],
        "B",
        "Closures allow inner functions to retain access to outer lexical variables even after the outer function returns.",
    ),
    # Node.js + Express: Node.js
    _mcq(
        "nodejs",
        "node-runtime",
        "beginner",
        "Why are Node.js streams preferred over `fs.readFile` when serving a 2 GB file?",
        [
            ("A", "Streams process chunks incrementally without loading the entire file into RAM"),
            ("B", "`fs.readFile` only reads JSON"),
            ("C", "Streams bypass disk I/O"),
            ("D", "Streams automatically compress files into PNG"),
        ],
        "A",
        "Streaming keeps memory footprint bounded instead of buffering the entire file in memory.",
    ),
    _mcq(
        "nodejs",
        "node-errors",
        "intermediate",
        "In Node.js, what happens if an `EventEmitter` emits an `'error'` event with no listener attached?",
        [
            ("A", "It is silently ignored"),
            ("B", "Node throws the error and can crash the process if uncaught"),
            ("C", "It converts into HTTP 200"),
            ("D", "It restarts npm"),
        ],
        "B",
        "Unhandled `'error'` events on an `EventEmitter` throw an uncaught exception.",
    ),
    _mcq(
        "nodejs",
        "node-runtime",
        "advanced",
        "Why is `stream.pipeline()` recommended over manually chaining `.pipe()` in Node.js?",
        [
            ("A", "It skips backpressure handling"),
            ("B", "It automatically forwards errors and destroys/cleans up all streams when any stream fails or closes"),
            ("C", "It buffers the whole stream in memory first"),
            ("D", "It converts readable streams into JSON"),
        ],
        "B",
        "`stream.pipeline()` handles error propagation and cleans up streams on failure, preventing file descriptor and memory leaks.",
    ),
    # Node.js + Express: Express.js
    _mcq(
        "express",
        "express-middleware",
        "beginner",
        "What must an Express middleware call to pass control to the next middleware or route handler?",
        [("A", "continue()"), ("B", "next()"), ("C", "return true"), ("D", "await app()")],
        "B",
        "Calling `next()` passes control to the next matching middleware/route in the stack.",
    ),
    _mcq(
        "express",
        "express-routing",
        "intermediate",
        "How does Express distinguish an error-handling middleware from a standard middleware?",
        [
            ("A", "It has 4 parameters: `(err, req, res, next)`"),
            ("B", "It is named `onError`"),
            ("C", "It uses `app.error()`"),
            ("D", "It returns a Promise"),
        ],
        "A",
        "Express identifies error-handling middleware strictly by its 4-argument function signature `(err, req, res, next)`.",
    ),
    _mcq(
        "express",
        "express-middleware",
        "advanced",
        "In Express 4, why can an unhandled rejection inside an `async` route handler hang a request unless caught and passed to `next(err)`?",
        [
            ("A", "Express 4 does not automatically catch rejected promises returned from route handlers"),
            ("B", "Express 4 disables JSON parsing in async functions"),
            ("C", "Promises cannot run in HTTP POST routes"),
            ("D", "Middleware always runs after `res.send()`"),
        ],
        "A",
        "Express 4 ignores returned rejected promises unless explicitly wrapped and forwarded to `next(err)` (Express 5 handles this natively).",
    ),
    # Node.js + Express: Event Loop
    _mcq(
        "node-event-loop",
        "event-loop-phases",
        "beginner",
        "Which runs first after the current synchronous call stack clears in Node.js: a `Promise.then` microtask or a `setTimeout(..., 0)` timer callback?",
        [
            ("A", "setTimeout(..., 0)"),
            ("B", "Promise.then microtask"),
            ("C", "They run in random order"),
            ("D", "Neither runs until process exit"),
        ],
        "B",
        "The microtask queue (`Promise.then`, `queueMicrotask`) drains completely before the event loop advances to timer/macrotask phases.",
    ),
    _mcq(
        "node-event-loop",
        "libuv-concurrency",
        "intermediate",
        "What handles asynchronous file system operations and DNS lookups (`dns.lookup`) under the hood in Node.js?",
        [
            ("A", "The V8 garbage collector"),
            ("B", "The libuv thread pool"),
            ("C", "Browser Web Workers"),
            ("D", "PostgreSQL triggers"),
        ],
        "B",
        "libuv delegates blocking OS operations like file I/O and `dns.lookup` to its worker thread pool.",
    ),
    _mcq(
        "node-event-loop",
        "libuv-concurrency",
        "advanced",
        "What is the best Node.js approach for heavy CPU-bound computation (like image resizing or large-scale cryptography) without blocking HTTP requests?",
        [
            ("A", "Run it inside `setTimeout(..., 0)`"),
            ("B", "Offload to `worker_threads` or a separate worker process"),
            ("C", "Wrap it in `Promise.resolve().then(...)`"),
            ("D", "Increase Express middleware count"),
        ],
        "B",
        "Promises still execute on the single main JS thread; CPU-bound tasks require `worker_threads` or external worker processes.",
    ),
    # Java + Spring Boot
    _mcq(
        "java",
        "java-collections",
        "beginner",
        "Which Java collection guarantees unique elements with O(1) average lookup?",
        [("A", "ArrayList"), ("B", "LinkedList"), ("C", "HashSet"), ("D", "Vector")],
        "C",
        "`HashSet` uses a hash table internally for unique elements and O(1) average lookup.",
    ),
    _mcq(
        "java",
        "java-collections",
        "intermediate",
        "Why must two Java objects that are equal according to `equals()` always return the same `hashCode()`?",
        [
            ("A", "Otherwise hash-based collections like `HashMap` and `HashSet` can place them in different buckets and fail lookups"),
            ("B", "The JVM refuses to compile classes without matching hash codes"),
            ("C", "Java Streams only iterate objects with identical hash codes"),
            ("D", "Garbage collection skips unequal hash codes"),
        ],
        "A",
        "`HashMap` and `HashSet` use `hashCode()` to locate the bucket before calling `equals()`.",
    ),
    _mcq(
        "java",
        "java-concurrency",
        "advanced",
        "Why is `ConcurrentHashMap` generally preferred over `Collections.synchronizedMap(new HashMap<>())` under high read/write concurrency?",
        [
            ("A", "It disables thread safety for faster reads"),
            ("B", "It uses fine-grained bucket-level synchronization and lock-free reads instead of locking the entire map"),
            ("C", "It stores keys on disk"),
            ("D", "It automatically retries SQL queries"),
        ],
        "B",
        "`ConcurrentHashMap` avoids a single global mutex, allowing concurrent reads and partitioned updates.",
    ),
    _mcq(
        "spring-boot",
        "spring-web",
        "beginner",
        "Which Spring annotation combines `@Controller` and `@ResponseBody` for building JSON REST APIs?",
        [("A", "@Service"), ("B", "@RestController"), ("C", "@Repository"), ("D", "@Component")],
        "B",
        "`@RestController` serializes handler return values directly to the HTTP response body (typically JSON).",
    ),
    _mcq(
        "spring-boot",
        "spring-ioc",
        "intermediate",
        "Why is constructor injection preferred over field injection (`@Autowired` on fields) in Spring Boot?",
        [
            ("A", "It supports immutable `final` dependencies and straightforward unit testing without a Spring container"),
            ("B", "Field injection is illegal in Java 17"),
            ("C", "Constructor injection disables transactions"),
            ("D", "It automatically creates PostgreSQL indexes"),
        ],
        "A",
        "Constructor injection makes required dependencies explicit, allows `final` fields, and simplifies unit testing.",
    ),
    _mcq(
        "spring-boot",
        "spring-web",
        "advanced",
        "Which Spring mechanism centralizes exception-to-HTTP-response mapping across all `@RestController` classes?",
        [("A", "@RestControllerAdvice"), ("B", "@EnableAsync"), ("C", "@EntityScan"), ("D", "@Scheduled")],
        "A",
        "`@RestControllerAdvice` paired with `@ExceptionHandler` provides global REST error handling.",
    ),
    _mcq(
        "jpa-hibernate",
        "jpa-entities",
        "beginner",
        "Which JPA annotation marks a Java class as a persistent entity mapped to a database table?",
        [("A", "@Service"), ("B", "@Entity"), ("C", "@Bean"), ("D", "@RestController")],
        "B",
        "`@Entity` declares a JPA-managed domain entity mapped to a relational table.",
    ),
    _mcq(
        "jpa-hibernate",
        "jpa-transactions",
        "intermediate",
        "In Spring/JPA, what happens by default when an unchecked `RuntimeException` is thrown inside a `@Transactional` method?",
        [
            ("A", "The transaction commits partial changes"),
            ("B", "The transaction rolls back automatically"),
            ("C", "Hibernate drops the table"),
            ("D", "The exception is swallowed silently"),
        ],
        "B",
        "Spring's `@Transactional` rolls back on unchecked (`RuntimeException`/`Error`) exceptions by default.",
    ),
    _mcq(
        "jpa-hibernate",
        "jpa-entities",
        "advanced",
        "In JPA/Hibernate, what is the default fetch type for `@ManyToOne` relationships, and why can it cause performance issues?",
        [
            ("A", "`LAZY`, preventing related data from ever loading"),
            ("B", "`EAGER`, which can load unneeded associations or trigger extra queries on JPQL fetches"),
            ("C", "`BATCH`, which locks the table"),
            ("D", "`NONE`, requiring native SQL"),
        ],
        "B",
        "`@ManyToOne` defaults to `FetchType.EAGER`, often causing unexpected extra selects unless overridden to `LAZY`.",
    ),
]


def seed_assessment_catalog(db: Session) -> dict[str, int]:
    """Seed CareerFields, TechnologyPaths, Skills, Topics, and Questions idempotently."""
    created_counts = {
        "career_fields": 0,
        "technology_paths": 0,
        "skills": 0,
        "skill_aliases": 0,
        "topics": 0,
        "questions": 0,
    }

    fields_by_slug: dict[str, CareerField] = {}
    for item in CAREER_FIELDS:
        field = db.query(CareerField).filter(CareerField.slug == item["slug"]).first()
        if not field:
            field = CareerField(**item)
            db.add(field)
            db.flush()
            created_counts["career_fields"] += 1
        fields_by_slug[item["slug"]] = field

    paths_by_slug: dict[str, TechnologyPath] = {}
    for item in TECHNOLOGY_PATHS:
        field = fields_by_slug[item["career_field_slug"]]
        path = (
            db.query(TechnologyPath)
            .filter(
                TechnologyPath.career_field_id == field.id,
                TechnologyPath.slug == item["slug"],
            )
            .first()
        )
        if not path:
            path = TechnologyPath(
                career_field_id=field.id,
                slug=item["slug"],
                name=item["name"],
                description=item["description"],
            )
            db.add(path)
            db.flush()
            created_counts["technology_paths"] += 1
        paths_by_slug[item["slug"]] = path

    skills_by_slug: dict[str, Skill] = {}
    for item in SKILLS:
        skill = db.query(Skill).filter(Skill.slug == item["slug"]).first()
        if not skill:
            skill = Skill(**item)
            db.add(skill)
            db.flush()
            created_counts["skills"] += 1
        skills_by_slug[item["slug"]] = skill

    known_aliases = {row[0] for row in db.query(SkillAlias.alias)}
    for skill_slug, aliases in SKILL_ALIASES.items():
        for alias in aliases:
            if alias not in known_aliases:
                db.add(SkillAlias(skill_id=skills_by_slug[skill_slug].id, alias=alias))
                created_counts["skill_aliases"] += 1

    for field_slug, skill_slugs in CAREER_FIELD_SKILLS.items():
        field = fields_by_slug[field_slug]
        for idx, skill_slug in enumerate(skill_slugs, start=1):
            skill = skills_by_slug[skill_slug]
            link = (
                db.query(CareerFieldSkill)
                .filter(
                    CareerFieldSkill.career_field_id == field.id,
                    CareerFieldSkill.skill_id == skill.id,
                )
                .first()
            )
            if not link:
                db.add(
                    CareerFieldSkill(
                        career_field_id=field.id,
                        skill_id=skill.id,
                        is_core=True,
                        display_order=idx,
                    )
                )

    for path_slug, skill_slugs in TECHNOLOGY_PATH_SKILLS.items():
        path = paths_by_slug[path_slug]
        for idx, skill_slug in enumerate(skill_slugs, start=1):
            skill = skills_by_slug[skill_slug]
            link = (
                db.query(TechnologyPathSkill)
                .filter(
                    TechnologyPathSkill.technology_path_id == path.id,
                    TechnologyPathSkill.skill_id == skill.id,
                )
                .first()
            )
            if not link:
                db.add(
                    TechnologyPathSkill(
                        technology_path_id=path.id,
                        skill_id=skill.id,
                        display_order=idx,
                    )
                )

    db.flush()

    topics_by_key: dict[tuple[str, str], Topic] = {}
    for idx, (skill_slug, topic_slug, topic_name) in enumerate(TOPICS, start=1):
        skill = skills_by_slug[skill_slug]
        topic = (
            db.query(Topic)
            .filter(Topic.skill_id == skill.id, Topic.slug == topic_slug)
            .first()
        )
        if not topic:
            topic = Topic(
                skill_id=skill.id,
                slug=topic_slug,
                name=topic_name,
                display_order=idx,
            )
            db.add(topic)
            db.flush()
            created_counts["topics"] += 1
        topics_by_key[(skill_slug, topic_slug)] = topic

    for q_data in (*QUESTIONS, *MORE_QUESTIONS):
        skill = skills_by_slug[q_data["skill_slug"]]
        topic = topics_by_key[(q_data["skill_slug"], q_data["topic_slug"])]
        existing_q = (
            db.query(Question)
            .filter(
                Question.skill_id == skill.id,
                Question.topic_id == topic.id,
                Question.prompt == q_data["prompt"],
            )
            .first()
        )
        if not existing_q:
            db.add(
                Question(
                    skill_id=skill.id,
                    topic_id=topic.id,
                    question_type=q_data["question_type"],
                    difficulty=q_data["difficulty"],
                    prompt=q_data["prompt"],
                    options=q_data["options"],
                    correct_answer=q_data["correct_answer"],
                    accepted_answers=q_data["accepted_answers"],
                    explanation=q_data["explanation"],
                    is_active=True,
                )
            )
            created_counts["questions"] += 1

    db.commit()
    return created_counts


def main() -> None:
    db = SessionLocal()
    try:
        counts = seed_assessment_catalog(db)
        print("Seed completed:", counts)
    finally:
        db.close()


if __name__ == "__main__":
    main()
