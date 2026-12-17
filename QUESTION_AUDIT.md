# Audit of all 150 questions

Generated from the question bank, the evidence for each answer and a full reading of every question on 2026-12-16. Ids starting with O are the 57 original questions in `backend/app/db/seed_assessment_catalog.py`. The others are the 93 in `backend/app/db/question_bank.py`.

**An AI model did the reading. No person has reviewed the questions yet.** No question or answer key was changed because of this audit.

| Result | Questions |
|---|---|
| **Verified:** evidence for the answer, and no concern found | 102 |
| **Needs a person's decision** | 48 (42 original, 6 added) |

| Evidence for the answer | Questions |
|---|---|
| Run as code | 83 |
| Found in documentation | 67 |
| No evidence | 0 |

No question marks a wrong option as right, but the marked answer of O24 is only partly accurate. Most concerns are about how well a question measures a student:

| Concern | Questions |
|---|---|
| Length clue | 32 |
| Wrong options | 18 |
| Difficulty | 12 |
| Typed answer | 8 |
| Wording | 6 |
| Topic | 1 |

**What the evidence means**

- **Run as code:** a script performed the situation and got the marked answer.
- **Found in documentation:** the linked page contains a statement that supports the answer. It is still worth reading.

**How to review:** for each question in the first list, decide whether to keep it, reword it or retire it, and note its id. Students always see the options in a shuffled order. `[x]` marks the keyed answer.

## Needs a person's decision

### O3. What HTTP status code should an API return when a client has valid credentials (authenticated) but lacks permission for the resource?

*http-rest-apis, http-methods-status, advanced* · Found in documentation: <https://www.rfc-editor.org/rfc/rfc9110.html>

- **Difficulty:** Asks for one remembered fact, which is closer to beginner than to advanced.
- **Typed answer:** `HTTP 403` is marked wrong.

**Answer:** 403

**Also accepted:** `403 forbidden`

**Explanation shown:** 401 means unauthenticated; 403 Forbidden means authenticated but unauthorized.

### O4. What is the primary purpose of adding a B-tree index on a PostgreSQL column used in WHERE filters?

*database-fundamentals, sql-indexing, beginner* · Run as code

- **Length clue:** The right option is clearly the longest (57 characters, the next one 35), so it can be picked without knowing the subject.

- [ ] Reduce disk space used by the table
- [x] Speed up read lookups at the cost of extra write overhead
- [ ] Automatically encrypt column values
- [ ] Prevent NULL values in the column

**Explanation shown:** Indexes accelerate SELECT lookups and sorting while adding storage and write maintenance overhead.

### O5. In ACID transactions, what does Atomicity guarantee?

*database-fundamentals, transactions-acid, intermediate* · Run as code

- **Length clue:** The right option is clearly the longest (68 characters, the next one 52), so it can be picked without knowing the subject.

- [ ] Concurrent transactions never see uncommitted writes
- [x] All operations in a transaction succeed together or none are applied
- [ ] Data remains encrypted on disk
- [ ] Queries run in under 10 milliseconds

**Explanation shown:** Atomicity guarantees all-or-nothing execution across statements within a transaction.

### O6. Given a composite index on (user_id, created_at), which query can best utilize the leading edge of the index?

*database-fundamentals, sql-indexing, advanced* · Run as code

- **Length clue:** The right option is clearly the longest (48 characters, the next one 31), so it can be picked without knowing the subject.

- [ ] WHERE created_at > '2026-01-01'
- [x] WHERE user_id = 42 AND created_at > '2026-01-01'
- [ ] WHERE LOWER(email) = 'a@b.com'
- [ ] ORDER BY id DESC

**Explanation shown:** B-tree composite indexes efficiently serve predicates filtering on the leftmost column(s).

### O7. Why should user passwords be stored using Argon2 or bcrypt instead of SHA-256?

*auth-and-security, password-hashing, beginner* · Found in documentation: <https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html>

- **Wrong options:** Only one wrong option is about hashing strength.
- **Length clue:** The right option is clearly the longest (98 characters, the next one 39), so it can be picked without knowing the subject.

- [ ] SHA-256 is reversible
- [x] Argon2/bcrypt are intentionally slow, salted, and memory/work-hardened against brute-force attacks
- [ ] PostgreSQL cannot store SHA-256 strings
- [ ] Argon2 produces shorter strings

**Explanation shown:** Fast general-purpose hashes like SHA-256 can be brute-forced rapidly on GPUs; Argon2 adds per-user salts and memory hardness.

### O8. What happens if an attacker modifies the `sub` claim inside an HS256-signed JWT without knowing the signing secret?

*auth-and-security, jwt-bearer, intermediate* · Run as code

- **Length clue:** The right option is clearly the longest (54 characters, the next one 34), so it can be picked without knowing the subject.

- [ ] The server accepts the new user ID
- [x] Signature verification fails and the token is rejected
- [ ] The token automatically refreshes
- [ ] Only expiration validation fails

**Explanation shown:** The HMAC-SHA256 signature covers header and payload, so tampering invalidates the signature.

### O9. Which standard JWT claim specifies the token's expiration timestamp?

*auth-and-security, jwt-bearer, advanced* · Run as code

- **Difficulty:** Asks for one remembered fact, which is closer to beginner than to advanced.
- **Typed answer:** `exp claim` and `"exp"` are marked wrong.

**Answer:** exp

**Also accepted:** nothing else

**Explanation shown:** The `exp` (Expiration Time) registered claim defines when a JWT must no longer be accepted.

### O10. In a cache-aside strategy, what does the application do on a cache miss?

*caching, cache-patterns, beginner* · Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/patterns/cache-aside>

- **Length clue:** The right option is clearly the longest (69 characters, the next one 49), so it can be picked without knowing the subject.

- [ ] Return HTTP 404 immediately
- [x] Read from the database, write the value into the cache, and return it
- [ ] Restart the cache server
- [ ] Write directly to the cache and skip the database

**Explanation shown:** On a cache miss, cache-aside fetches from the source database and populates the cache for future reads.

### O11. What risk does a very long TTL without invalidation introduce when underlying database records change?

*caching, cache-invalidation, intermediate* · Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/patterns/cache-aside>

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.

- [ ] Database deadlock
- [x] Stale data served to clients
- [ ] Increased SQL syntax errors
- [ ] JWT signature mismatch

**Explanation shown:** Serving cached entries after database updates without invalidation causes stale reads until TTL expiry.

### O12. What is a cache stampede (thundering herd)?

*caching, cache-invalidation, advanced* · Found in documentation: <https://en.wikipedia.org/wiki/Cache_stampede>

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Difficulty:** Asks for a definition, which is closer to intermediate.
- **Length clue:** The right option is clearly the longest (90 characters, the next one 39), so it can be picked without knowing the subject.

- [x] Multiple clients simultaneously missing an expired hot key and hitting the origin database
- [ ] A cache server running out of TCP ports
- [ ] Storing JSON instead of binary in Redis
- [ ] Duplicating database indexes

**Explanation shown:** When a popular key expires, concurrent misses can overwhelm the backing database unless mitigated with locking or probabilistic refresh.

### O13. What is the primary role of a reverse proxy / load balancer in front of backend API instances?

*system-design, traffic-control, beginner* · Found in documentation: <https://nginx.org/en/docs/http/load_balancing.html>

- **Wording:** Treats a reverse proxy and a load balancer as the same thing. A reverse proxy can stand in front of one server and balance nothing.
- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Length clue:** The right option is clearly the longest (60 characters, the next one 29), so it can be picked without knowing the subject.

- [ ] Compile Python bytecode
- [x] Distribute incoming traffic across healthy backend instances
- [ ] Replace relational databases
- [ ] Hash passwords in the browser

**Explanation shown:** Load balancers distribute client traffic across backend servers and avoid routing to unhealthy instances.

### O14. Which HTTP status code is standard when a client exceeds an API rate limit?

*system-design, traffic-control, intermediate* · Found in documentation: <https://www.rfc-editor.org/rfc/rfc6585.html>

- **Difficulty:** Remembering a status code is closer to beginner than to intermediate.

- [ ] 409 Conflict
- [x] 429 Too Many Requests
- [ ] 502 Bad Gateway
- [ ] 304 Not Modified

**Explanation shown:** 429 Too Many Requests signals that the client has sent too many requests in a given timeframe.

### O15. Why do backend systems offload long-running tasks like sending emails or generating PDFs to background queues?

*system-design, async-queues, advanced* · Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/best-practices/background-jobs>

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Difficulty:** The basic reason for using a queue is not advanced.
- **Length clue:** The right option is clearly the longest (77 characters, the next one 33), so it can be picked without knowing the subject.

- [x] To keep HTTP request handlers fast and resilient to transient worker failures
- [ ] Because HTTP cannot send JSON
- [ ] To bypass authentication
- [ ] To eliminate the need for logging

**Explanation shown:** Decoupling slow or retryable work into queues prevents HTTP timeouts and improves resilience.

### O16. Why should backend API servers be stateless for horizontal scaling?

*scalability, horizontal-scaling, beginner* · Found in documentation: <https://12factor.net/processes>

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Length clue:** The right option is clearly the longest (98 characters, the next one 36), so it can be picked without knowing the subject.

- [x] So any server instance can handle any client request without relying on local memory session state
- [ ] So the server needs no database
- [ ] To prevent HTTPS usage
- [ ] To avoid using environment variables

**Explanation shown:** Stateless instances allow load balancers to route requests freely and scale instances up or down.

### O17. Which database scaling technique helps offload heavy read traffic from a primary PostgreSQL instance?

*scalability, db-scaling, intermediate* · Found in documentation: <https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ReadRepl.html>

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.

- [ ] Removing all foreign keys
- [x] Adding read replicas
- [ ] Storing passwords in plaintext
- [ ] Disabling connection pooling

**Explanation shown:** Read replicas asynchronously replicate changes from the primary and serve read-only queries.

### O18. What is a common trade-off when reading immediately from an asynchronous read replica right after a write on the primary?

*scalability, db-scaling, advanced* · Found in documentation: <https://www.postgresql.org/docs/current/hot-standby.html>

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Difficulty:** The question itself says the replica is asynchronous, which gives the answer away.
- **Length clue:** The right option is clearly the longest (68 characters, the next one 33), so it can be picked without knowing the subject.

- [x] Replication lag may cause the user not to see their own recent write
- [ ] SQL injection becomes possible
- [ ] Primary keys change automatically
- [ ] HTTP GET switches to POST

**Explanation shown:** Asynchronous replication introduces brief lag, affecting read-your-own-writes consistency unless routed to primary.

### O20. Why is using a mutable default argument like `def add_item(x, items=[])` dangerous in Python?

*python, python-oop, intermediate* · Run as code

- **Topic:** Filed under decorators, context managers and exceptions, but it is about function defaults.
- **Length clue:** The right option is clearly the longest (79 characters, the next one 30), so it can be picked without knowing the subject.

- [ ] Lists cannot hold integers
- [x] The default list is created once at function definition and shared across calls
- [ ] Python raises a SyntaxError
- [ ] It disables garbage collection

**Explanation shown:** Default arguments are evaluated once when `def` executes, so mutating them persists across calls.

### O21. Which dunder method must a synchronous context manager implement alongside `__enter__`?

*python, python-oop, advanced* · Run as code

- **Difficulty:** Asks for one remembered fact, which is closer to beginner than to advanced.
- **Typed answer:** `__exit__()` is marked wrong.

**Answer:** __exit__

**Also accepted:** nothing else

**Explanation shown:** A synchronous context manager implements `__enter__` and `__exit__` for setup and cleanup.

### O23. What is the primary role of `Depends(...)` in a FastAPI route handler?

*fastapi, fastapi-di, intermediate* · Run as code

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Length clue:** The right option is clearly the longest (80 characters, the next one 40), so it can be picked without knowing the subject.

- [ ] Run database migrations on every request
- [x] Inject reusable dependencies such as DB sessions and current authenticated users
- [ ] Compile TypeScript code
- [ ] Encrypt responses with AES

**Explanation shown:** FastAPI's dependency injection system resolves shared concerns like `get_db` and `get_current_user`.

### O24. When a FastAPI dependency uses `yield` (e.g., yielding a DB session), when does the code after `yield` execute?

*fastapi, fastapi-di, advanced* · Run as code

- **Wording:** The marked answer says cleanup runs after the response is sent, even after an exception. Running it showed that after an exception it runs before the error response. It also depends on the version: FastAPI 0.106 to 0.117 always ran it before the response.
- **Length clue:** The right option is clearly the longest (73 characters, the next one 29), so it can be picked without knowing the subject.

- [ ] Before the route handler runs
- [ ] Only if the app restarts
- [x] After the response is sent (cleanup phase), even if an exception occurred
- [ ] Only on HTTP GET requests

**Explanation shown:** Code after `yield` runs during teardown after the path operation finishes, ensuring resources like DB sessions close.

### O26. What causes the N+1 query problem in SQLAlchemy?

*sqlalchemy, sqlalchemy-perf, intermediate* · Run as code

- **Length clue:** The right option is clearly the longest (97 characters, the next one 31), so it can be picked without knowing the subject.

- [ ] Using too many indexes
- [x] Fetching N parent rows and issuing a separate lazy-load query per parent to read its relationship
- [ ] Committing inside a transaction
- [ ] Using `pool_pre_ping=True`

**Explanation shown:** Lazy loading relationships inside a loop triggers 1 query for the list plus N queries for related rows.

### O27. Name a SQLAlchemy loader option (`selectinload` or `joinedload`) commonly used to eagerly load a 1-to-many collection in a separate `IN` query.

*sqlalchemy, sqlalchemy-perf, advanced* · Run as code

- **Wording:** The question names both candidates, so it is a choice between two. Only one of them uses an `IN` query.
- **Difficulty:** Asks for one remembered fact, which is closer to beginner than to advanced.
- **Typed answer:** `selectinload()` is marked wrong.

**Answer:** selectinload

**Also accepted:** `sqlalchemy.orm.selectinload`

**Explanation shown:** `selectinload` issues a single second `SELECT ... WHERE fk IN (...)` query, avoiding row multiplication on collections.

### O29. Why is calling `time.sleep(5)` inside an `async def` FastAPI route harmful?

*python-async, async-pitfalls, intermediate* · Run as code

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Length clue:** The right option is clearly the longest (88 characters, the next one 46), so it can be picked without knowing the subject.

- [x] It blocks the entire event loop thread for 5 seconds, stalling concurrent async requests
- [ ] Python forbids importing `time` in async files
- [ ] It deletes the SQLAlchemy engine
- [ ] It converts GET into POST

**Explanation shown:** `time.sleep` is synchronous and blocks the event loop thread; use `await asyncio.sleep(...)` instead.

### O30. How does FastAPI execute a standard synchronous `def` route handler safely without blocking the main asyncio event loop?

*python-async, async-pitfalls, advanced* · Run as code

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Length clue:** The right option is clearly the longest (49 characters, the next one 30), so it can be picked without knowing the subject.

- [x] It runs it in an external AnyIO worker threadpool
- [ ] It converts it into JavaScript
- [ ] It skips middleware
- [ ] It forces single-user mode

**Explanation shown:** FastAPI dispatches synchronous `def` endpoints to a threadpool while running `async def` endpoints directly on the event loop.

### O31. In Django REST Framework, what is the primary job of a Serializer?

*django-drf, drf-serializers, beginner* · Run as code

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Length clue:** The right option is clearly the longest (67 characters, the next one 25), so it can be picked without knowing the subject.

- [ ] Manage PostgreSQL backups
- [x] Validate incoming payloads and convert model instances to/from JSON
- [ ] Render React components
- [ ] Replace URL routing

**Explanation shown:** DRF Serializers handle deserialization/validation of request data and serialization of model instances.

### O35. Which Django ORM method fetches reverse ForeignKey or ManyToMany relationships using a separate `IN` query and joins them in Python?

*django-orm, django-querysets, advanced* · Run as code

- **Difficulty:** Asks for one remembered fact, which is closer to beginner than to advanced.
- **Typed answer:** `prefetch_related()` is marked wrong.

**Answer:** prefetch_related

**Also accepted:** nothing else

**Explanation shown:** `prefetch_related` executes a separate lookup for multi-valued relationships and joins results in Python.

### O36. When does DRF run `has_object_permission` compared to `has_permission`?

*django-drf, drf-permissions, advanced* · Run as code

- **Length clue:** The right option is clearly the longest (92 characters, the next one 27), so it can be picked without knowing the subject.

- [ ] Before authentication runs
- [x] Only when `get_object()` is called on detail views, after view-level `has_permission` passes
- [ ] Only on POST list creation
- [ ] Only in `manage.py migrate`

**Explanation shown:** View-level `has_permission` runs first; `has_object_permission` runs inside `check_object_permissions` on object retrieval.

### O37. What does `Promise.all([p1, p2])` do if `p1` rejects?

*javascript, js-closures-promises, beginner* · Run as code

- **Difficulty:** How `Promise.all` fails is closer to intermediate than to beginner.
- **Length clue:** The right option is clearly the longest (51 characters, the next one 37), so it can be picked without knowing the subject.

- [ ] It waits for `p2` and resolves anyway
- [x] It immediately rejects with `p1`'s rejection reason
- [ ] It converts the error to `null`
- [ ] It retries `p1` three times

**Explanation shown:** `Promise.all` fails fast and rejects as soon as any input promise rejects.

### O38. Which operator checks strict equality without implicit type coercion in JavaScript?

*javascript, js-es6, intermediate* · Run as code

- **Difficulty:** Telling `===` from `==` is closer to beginner than to intermediate.

- [ ] ==
- [x] ===
- [ ] =
- [ ] !=

**Explanation shown:** `===` compares both type and value without coercion.

### O39. What is a closure in JavaScript?

*javascript, js-closures-promises, advanced* · Run as code

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Difficulty:** Asks for a definition, which is closer to beginner than to advanced.
- **Length clue:** The right option is clearly the longest (71 characters, the next one 33), so it can be picked without knowing the subject.

- [ ] Closing a TCP socket in Node.js
- [x] A function bundled with references to its lexical outer scope variables
- [ ] A syntax error in strict mode
- [ ] A class constructor without `new`

**Explanation shown:** Closures allow inner functions to retain access to outer lexical variables even after the outer function returns.

### O40. Why are Node.js streams preferred over `fs.readFile` when serving a 2 GB file?

*nodejs, node-runtime, beginner* · Run as code

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Length clue:** The right option is clearly the longest (77 characters, the next one 45), so it can be picked without knowing the subject.

- [x] Streams process chunks incrementally without loading the entire file into RAM
- [ ] `fs.readFile` only reads JSON
- [ ] Streams bypass disk I/O
- [ ] Streams automatically compress files into PNG

**Explanation shown:** Streaming keeps memory footprint bounded instead of buffering the entire file in memory.

### O41. In Node.js, what happens if an `EventEmitter` emits an `'error'` event with no listener attached?

*nodejs, node-errors, intermediate* · Run as code

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Length clue:** The right option is clearly the longest (59 characters, the next one 25), so it can be picked without knowing the subject.

- [ ] It is silently ignored
- [x] Node throws the error and can crash the process if uncaught
- [ ] It converts into HTTP 200
- [ ] It restarts npm

**Explanation shown:** Unhandled `'error'` events on an `EventEmitter` throw an uncaught exception.

### O42. Why is `stream.pipeline()` recommended over manually chaining `.pipe()` in Node.js?

*nodejs, node-runtime, advanced* · Run as code

- **Length clue:** The right option is clearly the longest (99 characters, the next one 43), so it can be picked without knowing the subject.

- [ ] It skips backpressure handling
- [x] It automatically forwards errors and destroys/cleans up all streams when any stream fails or closes
- [ ] It buffers the whole stream in memory first
- [ ] It converts readable streams into JSON

**Explanation shown:** `stream.pipeline()` handles error propagation and cleans up streams on failure, preventing file descriptor and memory leaks.

### O44. How does Express distinguish an error-handling middleware from a standard middleware?

*express, express-routing, intermediate* · Run as code

- **Length clue:** The right option is clearly the longest (44 characters, the next one 21), so it can be picked without knowing the subject.

- [x] It has 4 parameters: `(err, req, res, next)`
- [ ] It is named `onError`
- [ ] It uses `app.error()`
- [ ] It returns a Promise

**Explanation shown:** Express identifies error-handling middleware strictly by its 4-argument function signature `(err, req, res, next)`.

### O45. In Express 4, why can an unhandled rejection inside an `async` route handler hang a request unless caught and passed to `next(err)`?

*express, express-middleware, advanced* · Found in documentation: <https://expressjs.com/en/guide/migrating-5.html>

- **Wording:** Out of date. With Express 4 on Node.js 22 the rejection stopped the whole server. The request only hung when Node.js was told to warn instead, which was the default before version 15.
- **Length clue:** The right option is clearly the longest (85 characters, the next one 50), so it can be picked without knowing the subject.

- [x] Express 4 does not automatically catch rejected promises returned from route handlers
- [ ] Express 4 disables JSON parsing in async functions
- [ ] Promises cannot run in HTTP POST routes
- [ ] Middleware always runs after `res.send()`

**Explanation shown:** Express 4 ignores returned rejected promises unless explicitly wrapped and forwarded to `next(err)` (Express 5 handles this natively).

### O47. What handles asynchronous file system operations and DNS lookups (`dns.lookup`) under the hood in Node.js?

*node-event-loop, libuv-concurrency, intermediate* · Run as code

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.

- [ ] The V8 garbage collector
- [x] The libuv thread pool
- [ ] Browser Web Workers
- [ ] PostgreSQL triggers

**Explanation shown:** libuv delegates blocking OS operations like file I/O and `dns.lookup` to its worker thread pool.

### O48. What is the best Node.js approach for heavy CPU-bound computation (like image resizing or large-scale cryptography) without blocking HTTP requests?

*node-event-loop, libuv-concurrency, advanced* · Run as code

- **Length clue:** The right option is clearly the longest (56 characters, the next one 40), so it can be picked without knowing the subject.

- [ ] Run it inside `setTimeout(..., 0)`
- [x] Offload to `worker_threads` or a separate worker process
- [ ] Wrap it in `Promise.resolve().then(...)`
- [ ] Increase Express middleware count

**Explanation shown:** Promises still execute on the single main JS thread; CPU-bound tasks require `worker_threads` or external worker processes.

### O50. Why must two Java objects that are equal according to `equals()` always return the same `hashCode()`?

*java, java-collections, intermediate* · Found in documentation: <https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Object.html>

- **Length clue:** The right option is clearly the longest (114 characters, the next one 62), so it can be picked without knowing the subject.

- [x] Otherwise hash-based collections like `HashMap` and `HashSet` can place them in different buckets and fail lookups
- [ ] The JVM refuses to compile classes without matching hash codes
- [ ] Java Streams only iterate objects with identical hash codes
- [ ] Garbage collection skips unequal hash codes

**Explanation shown:** `HashMap` and `HashSet` use `hashCode()` to locate the bucket before calling `equals()`.

### O51. Why is `ConcurrentHashMap` generally preferred over `Collections.synchronizedMap(new HashMap<>())` under high read/write concurrency?

*java, java-concurrency, advanced* · Found in documentation: <https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html>

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.
- **Length clue:** The right option is clearly the longest (103 characters, the next one 42), so it can be picked without knowing the subject.

- [ ] It disables thread safety for faster reads
- [x] It uses fine-grained bucket-level synchronization and lock-free reads instead of locking the entire map
- [ ] It stores keys on disk
- [ ] It automatically retries SQL queries

**Explanation shown:** `ConcurrentHashMap` avoids a single global mutex, allowing concurrent reads and partitioned updates.

### O53. Why is constructor injection preferred over field injection (`@Autowired` on fields) in Spring Boot?

*spring-boot, spring-ioc, intermediate* · Found in documentation: <https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-collaborators.html>

- **Length clue:** The right option is clearly the longest (102 characters, the next one 43), so it can be picked without knowing the subject.

- [x] It supports immutable `final` dependencies and straightforward unit testing without a Spring container
- [ ] Field injection is illegal in Java 17
- [ ] Constructor injection disables transactions
- [ ] It automatically creates PostgreSQL indexes

**Explanation shown:** Constructor injection makes required dependencies explicit, allows `final` fields, and simplifies unit testing.

### O54. Which Spring mechanism centralizes exception-to-HTTP-response mapping across all `@RestController` classes?

*spring-boot, spring-web, advanced* · Found in documentation: <https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/bind/annotation/RestControllerAdvice.html>

- **Length clue:** The right option is clearly the longest (21 characters, the next one 12), so it can be picked without knowing the subject.

- [x] @RestControllerAdvice
- [ ] @EnableAsync
- [ ] @EntityScan
- [ ] @Scheduled

**Explanation shown:** `@RestControllerAdvice` paired with `@ExceptionHandler` provides global REST error handling.

### O57. In JPA/Hibernate, what is the default fetch type for `@ManyToOne` relationships, and why can it cause performance issues?

*jpa-hibernate, jpa-entities, advanced* · Found in documentation: <https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/ManyToOne.html>

- **Length clue:** The right option is clearly the longest (86 characters, the next one 49), so it can be picked without knowing the subject.

- [ ] `LAZY`, preventing related data from ever loading
- [x] `EAGER`, which can load unneeded associations or trigger extra queries on JPQL fetches
- [ ] `BATCH`, which locks the table
- [ ] `NONE`, requiring native SQL

**Explanation shown:** `@ManyToOne` defaults to `FetchType.EAGER`, often causing unexpected extra selects unless overridden to `LAZY`.

### 1. Which HTTP status code is normally used when a DELETE succeeds and the response has no body?

*http-rest-apis, http-methods-status, beginner* · Found in documentation: <https://www.rfc-editor.org/rfc/rfc9110.html>

- **Typed answer:** `HTTP 204` is marked wrong.

**Answer:** 204

**Also accepted:** `204 No Content`, `No Content`

**Explanation shown:** 204 No Content means the request succeeded and there is nothing to return.

### 35. About how many seconds does `await asyncio.gather(asyncio.sleep(1), asyncio.sleep(1), asyncio.sleep(1))` take?

*python-async, asyncio-basics, intermediate* · Run as code

- **Typed answer:** `1 sec` and `about 1 second` are marked wrong.

**Answer:** 1

**Also accepted:** `1 second`, `1s`, `one`, `one second`, `1.0`

**Explanation shown:** The three sleeps run concurrently, so the total is the longest one, not the sum.

### 47. Two files both call `require('./db')`. How many times does the code in `db.js` run?

*nodejs, node-runtime, intermediate* · Run as code

- **Wording:** Does not say that both files are in the same folder. Otherwise `./db` means two different files.

- [x] Once, and both files get the same exported object
- [ ] Twice, and each file gets its own exported object
- [ ] Twice, but the second result replaces the first one
- [ ] Never, until one of the files calls a function in it

**Explanation shown:** Node caches modules after the first load, which is why a module can share one connection pool.

### 74. After `git reset --hard HEAD~1`, which Git command lists where HEAD has been, so that you can find the lost commit?

*git, git-history, advanced* · Run as code

- **Typed answer:** `git log -g` also lists where HEAD has been, but is marked wrong.

**Answer:** git reflog

**Also accepted:** `reflog`, `git reflog show`

**Explanation shown:** The commit still exists for a while. Find its id in the reflog and create a branch there.

### 81. PostgreSQL runs in a container whose data directory is in the container's own writable layer, with no volume. When is the data lost?

*docker, docker-running, advanced* · Found in documentation: <https://docs.docker.com/engine/storage/>

- **Wording:** The official PostgreSQL image creates a volume by itself, so the situation described does not happen with it.

- [ ] As soon as the container is stopped, even if it starts again
- [ ] Only when the image that the container came from is updated
- [ ] Never, because Docker keeps all container data on the host
- [x] When the container is removed, but not when it is only stopped

**Explanation shown:** The writable layer belongs to the container and is deleted with it. A volume has its own lifetime.

### 90. A queue promises at-least-once delivery. What must the consumer be able to handle?

*message-queues, mq-reliability, intermediate* · Found in documentation: <https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html>

- **Wrong options:** Two or more wrong options have nothing to do with the subject, so they rule themselves out.

- [x] The same message arriving more than once
- [ ] Some of the messages never arriving at all
- [ ] Messages arriving before they are sent
- [ ] Only one message arriving in each day

**Explanation shown:** Make processing idempotent, for example by recording the ids of messages already handled.

## Verified

### O1. Which HTTP status code is most appropriate when a POST request creates a new resource?

*http-rest-apis, http-methods-status, beginner* · Found in documentation: <https://www.rfc-editor.org/rfc/rfc9110.html>

- [ ] 200 OK
- [x] 201 Created
- [ ] 204 No Content
- [ ] 400 Bad Request

**Explanation shown:** 201 Created indicates a request succeeded and resulted in one or more new resources being created.

### O2. Which HTTP methods are defined as idempotent by the HTTP specification?

*http-rest-apis, rest-design, intermediate* · Found in documentation: <https://www.rfc-editor.org/rfc/rfc9110.html>

- [ ] POST and PATCH
- [x] GET, PUT, and DELETE
- [ ] POST and PUT
- [ ] GET and POST

**Explanation shown:** Repeating GET, PUT, or DELETE requests produces the same server state as a single request.

### O19. Which Python built-in collection guarantees O(1) average-time membership checks (`x in items`)?

*python, python-core, beginner* · Run as code

- [ ] list
- [ ] tuple
- [x] set
- [ ] str

**Explanation shown:** Python sets and dicts use hash tables, providing O(1) average membership lookup.

### O22. How does FastAPI validate JSON request bodies automatically?

*fastapi, fastapi-validation, beginner* · Run as code

- [ ] Using SQLAlchemy table definitions directly
- [x] Using Pydantic BaseModel type annotations
- [ ] Using browser localStorage
- [ ] Using Jinja2 templates

**Explanation shown:** FastAPI uses Pydantic models for request parsing, validation, and OpenAPI schema generation.

### O25. In SQLAlchemy 2.x, what does `unique=True` on a `ForeignKey` column enforce in a 1-to-1 relationship?

*sqlalchemy, sqlalchemy-models, beginner* · Run as code

- [ ] Every row must have a NULL foreign key
- [x] At most one child row can reference each parent row
- [ ] Multiple children can share the same parent
- [ ] The table cannot be migrated

**Explanation shown:** A unique constraint on the foreign key column enforces 1-to-1 cardinality at the database level.

### O28. Which keyword pauses a coroutine until an awaitable completes without blocking the event loop?

*python-async, asyncio-basics, beginner* · Run as code

- [ ] yield from
- [x] await
- [ ] sleep
- [ ] thread

**Explanation shown:** `await` suspends the current coroutine so the event loop can schedule other tasks.

### O32. When writing custom field-level validation on a DRF Serializer for `email`, what method signature does DRF invoke automatically?

*django-drf, drf-serializers, intermediate* · Run as code

- [ ] `check_email(self, value)`
- [x] `validate_email(self, value)`
- [ ] `clean_field_email(self)`
- [ ] `on_email_parse(self, data)`

**Explanation shown:** DRF automatically calls `validate_<field_name>(self, value)` during `serializer.is_valid()`.

### O33. Which Django management command generates migration files from changes detected in `models.py`?

*django-orm, django-migrations, beginner* · Run as code

- [ ] migrate
- [x] makemigrations
- [ ] sqlmigrate
- [ ] check

**Explanation shown:** `makemigrations` inspects model changes and creates new migration scripts; `migrate` applies them.

### O34. Which Django ORM method uses a SQL JOIN to fetch single-valued ForeignKey or OneToOne related objects in one query?

*django-orm, django-querysets, intermediate* · Run as code

- [x] select_related
- [ ] annotate
- [ ] aggregate
- [ ] defer

**Explanation shown:** `select_related` performs a SQL JOIN for single-valued relationships; `prefetch_related` is used for reverse/M2M sets.

### O43. What must an Express middleware call to pass control to the next middleware or route handler?

*express, express-middleware, beginner* · Run as code

- [ ] continue()
- [x] next()
- [ ] return true
- [ ] await app()

**Explanation shown:** Calling `next()` passes control to the next matching middleware/route in the stack.

### O46. Which runs first after the current synchronous call stack clears in Node.js: a `Promise.then` microtask or a `setTimeout(..., 0)` timer callback?

*node-event-loop, event-loop-phases, beginner* · Run as code

- [ ] setTimeout(..., 0)
- [x] Promise.then microtask
- [ ] They run in random order
- [ ] Neither runs until process exit

**Explanation shown:** The microtask queue (`Promise.then`, `queueMicrotask`) drains completely before the event loop advances to timer/macrotask phases.

### O49. Which Java collection guarantees unique elements with O(1) average lookup?

*java, java-collections, beginner* · Found in documentation: <https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HashSet.html>

- [ ] ArrayList
- [ ] LinkedList
- [x] HashSet
- [ ] Vector

**Explanation shown:** `HashSet` uses a hash table internally for unique elements and O(1) average lookup.

### O52. Which Spring annotation combines `@Controller` and `@ResponseBody` for building JSON REST APIs?

*spring-boot, spring-web, beginner* · Found in documentation: <https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/bind/annotation/RestController.html>

- [ ] @Service
- [x] @RestController
- [ ] @Repository
- [ ] @Component

**Explanation shown:** `@RestController` serializes handler return values directly to the HTTP response body (typically JSON).

### O55. Which JPA annotation marks a Java class as a persistent entity mapped to a database table?

*jpa-hibernate, jpa-entities, beginner* · Found in documentation: <https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/Entity.html>

- [ ] @Service
- [x] @Entity
- [ ] @Bean
- [ ] @RestController

**Explanation shown:** `@Entity` declares a JPA-managed domain entity mapped to a relational table.

### O56. In Spring/JPA, what happens by default when an unchecked `RuntimeException` is thrown inside a `@Transactional` method?

*jpa-hibernate, jpa-transactions, intermediate* · Found in documentation: <https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html>

- [ ] The transaction commits partial changes
- [x] The transaction rolls back automatically
- [ ] Hibernate drops the table
- [ ] The exception is swallowed silently

**Explanation shown:** Spring's `@Transactional` rolls back on unchecked (`RuntimeException`/`Error`) exceptions by default.

### 2. Two clients load the same resource, then both send a PUT. How can the server reject the second, outdated update?

*http-rest-apis, rest-design, intermediate* · Found in documentation: <https://www.rfc-editor.org/rfc/rfc9110.html>

- [ ] Require a `Cache-Control: no-store` header on both of the requests
- [x] Require an `If-Match` header holding the ETag the client last read
- [ ] Return 201 for the first update and 200 for every one after it
- [ ] Accept only PATCH, because it can never overwrite newer data

**Explanation shown:** The ETag changes after the first update, so the second `If-Match` no longer matches and the server returns 412 Precondition Failed.

### 3. A POST that charges a card times out, so the client cannot tell whether it worked. What makes a retry safe?

*http-rest-apis, rest-design, advanced* · Found in documentation: <https://docs.stripe.com/api/idempotent_requests>

- [ ] Waiting for longer than the server's own timeout before sending the same request
- [ ] Retrying with a different request id, so the server treats it as new
- [ ] Changing the method to GET, since GET requests can always be repeated
- [x] Sending the same idempotency key, which the server remembers with the result

**Explanation shown:** The server recognises the repeated key and returns the stored result instead of charging again.

### 4. `customers LEFT JOIN orders` is used to list customers. What happens to a customer who has no orders?

*database-fundamentals, sql-indexing, beginner* · Run as code

- [ ] They are left out of the result, as there is nothing to join
- [ ] They appear once, with 0 in the order columns
- [ ] The query fails because the join has no match
- [x] They appear once, with NULL in the order columns

**Explanation shown:** A left join keeps every row from the left table and fills the missing right side with NULL.

### 5. Some rows have no manager. What does `SELECT * FROM employees WHERE manager_id = NULL` return?

*database-fundamentals, sql-indexing, intermediate* · Run as code

- [ ] Every row where `manager_id` has not been set to a value
- [x] No rows, because comparing with NULL is never true
- [ ] Every row, because NULL matches any value at all
- [ ] An error, because NULL cannot be used in WHERE

**Explanation shown:** `= NULL` gives unknown, not true. Use `IS NULL` to find missing values.

### 6. At Read Committed, two transactions each read a balance of 100, subtract 10 in application code, then write 90. Which change prevents the lost update?

*database-fundamentals, transactions-acid, advanced* · Run as code

- [x] Run `UPDATE accounts SET balance = balance - 10` instead
- [ ] Add an index on `balance`, so that both writes are faster
- [ ] Commit each read separately before writing the new value
- [ ] Select the balance twice and write the second value read

**Explanation shown:** The database locks the row and applies each subtraction to the latest value, giving 80. `SELECT ... FOR UPDATE` before reading would also work.

### 7. What is the difference between authentication and authorization?

*auth-and-security, jwt-bearer, beginner* · Found in documentation: <https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html>

- [x] Authentication confirms who you are; authorization decides what you may do
- [ ] Authentication decides what you may do; authorization confirms who you are
- [ ] Authentication is for people; authorization is only for other services
- [ ] Authentication happens on every request; authorization only at login

**Explanation shown:** An API first identifies the caller, then checks whether that caller is allowed to perform the action.

### 8. What does a unique random salt for each password protect against?

*auth-and-security, password-hashing, intermediate* · Found in documentation: <https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html>

- [ ] Guessing a weak password by trying it on the normal login form
- [ ] Reading the password while it travels over the network
- [x] Using one precomputed table of hashes against every account
- [ ] Stealing the session token after the user has logged in

**Explanation shown:** With unique salts, equal passwords have different hashes, so each one must be attacked separately.

### 9. An API checks only a JWT's signature and expiry. A user's access token is stolen. What is the main problem, and a common way to limit it?

*auth-and-security, jwt-bearer, advanced* · Found in documentation: <https://www.rfc-editor.org/rfc/rfc7009.html>

- [x] It works until it expires, so keep it short-lived and use revocable refresh tokens
- [ ] It works until the user logs out, so ask people to log out after each session
- [ ] It works only from the victim's IP address, so block that address for a while
- [ ] It stops working once copied, so the only problem is a confusing error message

**Explanation shown:** Nothing is looked up on the server, so a signed token cannot be withdrawn. Short lifetimes and a revocable refresh token, or a denylist, limit the damage.

### 10. A cache receives 1,000 lookups and answers 850 of them. What is its hit ratio, as a percentage?

*caching, cache-patterns, beginner* · Run as code

**Answer:** 85

**Also accepted:** `85%`, `85 %`, `85 percent`

**Explanation shown:** Hit ratio is hits divided by all lookups: 850 / 1,000 = 85%.

### 11. With cache-aside, what is the usual step after updating a record in the database?

*caching, cache-invalidation, intermediate* · Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/patterns/cache-aside>

- [ ] Extend the entry's TTL, so that the cached value lasts longer
- [ ] Do nothing, since the cache notices database changes itself
- [x] Delete the cached entry, so the next read loads the new value
- [ ] Restart the cache, so that every entry is loaded again at once

**Explanation shown:** Deleting is simple and safe: the next miss reads the current record and caches it.

### 12. Why add a small random amount to the TTL of many entries that are cached at the same moment?

*caching, cache-patterns, advanced* · Run as code

- [ ] So attackers cannot predict which of the keys are in the cache
- [x] So they do not all expire together and flood the database
- [ ] So the cache uses less memory for each entry it stores
- [ ] So every reader is certain to see the most recent value

**Explanation shown:** Jitter spreads the expiry times, so the reloads are spread out too.

### 13. Why does a load balancer run health checks against each API instance?

*system-design, traffic-control, beginner* · Found in documentation: <https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html>

- [ ] To measure how fast each user's connection happens to be
- [ ] To restart the database whenever an instance is slow
- [x] To stop sending requests to instances that are failing
- [ ] To encrypt the traffic between the separate instances

**Explanation shown:** An instance that fails its checks is taken out of rotation until it recovers.

### 14. Why should retries use exponential backoff with jitter rather than a fixed one-second delay?

*system-design, async-queues, intermediate* · Found in documentation: <https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/>

- [ ] It guarantees that the request will succeed on the second or third retry
- [x] It gives a struggling service room to recover and spreads the retries out
- [ ] It keeps the requests in the order in which the users originally sent them
- [ ] It avoids the need to set any limit on how many retries a client can make

**Explanation shown:** Growing delays reduce the load, and jitter stops many clients from retrying at the same instant. A retry limit is still needed.

### 15. What does a circuit breaker do while it is open?

*system-design, async-queues, advanced* · Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker>

- [ ] Queues every call until the unhealthy dependency is available again
- [ ] Sends each call twice, to make a successful reply more likely
- [x] Fails calls at once without contacting the unhealthy dependency
- [ ] Lets all calls through, but writes a log entry for each failure

**Explanation shown:** Failing fast frees resources and gives the dependency time to recover. After a pause, a few trial calls decide whether to close the circuit.

### 16. Which of these is horizontal scaling?

*scalability, horizontal-scaling, beginner* · Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/best-practices/auto-scaling>

- [ ] Moving the API to a server with four times the RAM
- [x] Running the API on four servers instead of one
- [ ] Rewriting the API's slowest endpoint to use less CPU
- [ ] Giving the API's database a disk four times as large

**Explanation shown:** Horizontal scaling adds machines. Making one machine bigger is vertical scaling.

### 17. PostgreSQL allows 100 connections. You run 20 API instances, each with a pool of up to 20 connections. What is the risk under load?

*scalability, db-scaling, intermediate* · Found in documentation: <https://www.postgresql.org/docs/current/runtime-config-connection.html>

- [ ] Only 20 connections are used, so the database sits idle
- [ ] PostgreSQL raises its own limit and runs out of disk space
- [ ] The pools share connections, so responses can get mixed up
- [x] Up to 400 connections are wanted, so some are refused

**Explanation shown:** Pool sizes add up across instances. Use smaller pools or a shared pooler such as PgBouncer.

### 18. An events table is sharded by creation date, one month per shard. Why might this scale writes poorly?

*scalability, db-scaling, advanced* · Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/patterns/sharding>

- [ ] Each new event has to be copied to every shard before it is accepted
- [x] All new events go to the current month's shard, so it becomes a hot spot
- [ ] Dates cannot be compared, so each write must scan all of the shards first
- [ ] Old shards are locked whenever a new month begins, so writes must wait

**Explanation shown:** The shard key should spread writes. A key such as a hashed user id does this, at the cost of slower date-range queries.

### 19. After running `a = [1, 2]; b = a; b.append(3)`, what is the value of `a`?

*python, python-core, beginner* · Run as code

- [ ] `[1, 2]`
- [ ] `[3]`
- [x] `[1, 2, 3]`
- [ ] `[1, 2, [3]]`

**Explanation shown:** `b = a` does not copy the list. Both names refer to the same object, so a change made through `b` is visible through `a`.

### 20. Given `gen = (n * n for n in range(3))`, what are the results of calling `list(gen)` twice in a row?

*python, python-core, intermediate* · Run as code

- [ ] `[0, 1, 4]` both times
- [ ] `[0, 1, 4]`, then a `StopIteration` error
- [x] `[0, 1, 4]`, then `[]`
- [ ] `[1, 4, 9]`, then `[]`

**Explanation shown:** A generator can be consumed only once. The first call uses up every value, so the second finds nothing left and returns an empty list.

### 21. Given `t = ([1],)`, what happens when you run `t[0] += [2]`?

*python, python-core, advanced* · Run as code

- [ ] It succeeds, and `t[0]` is `[1, 2]`
- [ ] It raises `TypeError`, and `t[0]` is still `[1]` afterwards
- [ ] It succeeds, and `t` becomes a new tuple
- [x] It raises `TypeError`, but `t[0]` is now `[1, 2]`

**Explanation shown:** `+=` first extends the list in place, then tries to assign the result back to `t[0]`. Tuples do not allow item assignment, so it raises `TypeError` after the list has already changed.

### 22. When does the `finally` block of a `try` statement run?

*python, python-oop, beginner* · Run as code

- [ ] Only when no exception is raised
- [ ] Only when an `except` block in the same statement handles an exception
- [ ] Only when an exception is not handled
- [x] Whether or not an exception is raised, even if `try` returns

**Explanation shown:** `finally` runs on the way out of the `try` statement in every case, including a `return`, which makes it suitable for cleanup.

### 23. Which decorator from the `functools` module is applied to a decorator's inner function so that it keeps the original function's name and docstring?

*python, python-oop, intermediate* · Run as code

**Answer:** wraps

**Also accepted:** `functools.wraps`, `@wraps`, `@functools.wraps`, `wraps(func)`, `@wraps(func)`, `@functools.wraps(func)`

**Explanation shown:** `functools.wraps` copies metadata such as `__name__` and `__doc__` from the original function. Without it, the decorated function reports the inner function's details.

### 24. A decorator `def memo(fn):` creates `cache = {}` before defining the inner function that uses it. If `memo` decorates two different functions, how many cache dictionaries are there?

*python, python-oop, advanced* · Run as code

- [x] Two, one for each decorated function
- [ ] One, shared by both of the functions
- [ ] One new dictionary for every call
- [ ] One per argument value

**Explanation shown:** The body of `memo` runs once each time it decorates a function. Each run creates its own `cache`, which that inner function keeps in its closure between calls.

### 25. Which HTTP status code does FastAPI return by default when a request body fails validation?

*fastapi, fastapi-validation, beginner* · Run as code

**Answer:** 422

**Also accepted:** `422 Unprocessable Entity`, `422 Unprocessable Content`, `HTTP 422`

**Explanation shown:** FastAPI raises `RequestValidationError` and responds with 422, including details of each invalid field.

### 26. A route declares `response_model=UserOut`, which has only `id` and `name`. The handler returns a dict that also contains `password_hash`. What does the client receive?

*fastapi, fastapi-validation, intermediate* · Run as code

- [ ] All three fields
- [ ] A server error, because of the extra field
- [x] Only `id` and `name`
- [ ] All three fields, with `password_hash` set to null

**Explanation shown:** FastAPI filters the returned data through `response_model`, so undeclared fields are removed. This helps stop internal data from leaking.

### 27. In a PATCH endpoint, every field of the Pydantic model `data` defaults to `None`. Which call returns only the fields the client sent, keeping any explicitly sent as null?

*fastapi, fastapi-validation, advanced* · Run as code

- [ ] `data.model_dump(exclude_none=True)`
- [ ] `data.model_dump(exclude_defaults=True)`
- [x] `data.model_dump(exclude_unset=True)`
- [ ] `data.model_dump()`

**Explanation shown:** `exclude_unset` drops only the fields missing from the request. `exclude_none` and `exclude_defaults` would also drop a null the client sent on purpose to clear a value.

### 28. A router is created with `APIRouter(prefix="/users")` and has a route `@router.get("/{user_id}")`. It is added with `app.include_router(router, prefix="/api")`. What is the route's full path?

*fastapi, fastapi-di, beginner* · Run as code

- [ ] `/users/{user_id}`
- [ ] `/api/{user_id}`
- [ ] `/users/api/{user_id}`
- [x] `/api/users/{user_id}`

**Explanation shown:** The prefix given to `include_router` comes first, then the router's own prefix, then the route's path.

### 29. `GET /users/{user_id}`, with `user_id: int`, is declared before `GET /users/me`. What happens to a request for `/users/me`?

*fastapi, fastapi-di, intermediate* · Run as code

- [x] It fails validation, because `me` is not an integer
- [ ] It reaches the `/users/me` route, because exact paths win
- [ ] It reaches both routes in order
- [ ] It returns 404, because the paths conflict

**Explanation shown:** Routes are matched in the order they are declared, so the first one captures `me` as `user_id`. Declare fixed paths before parameterised ones.

### 30. During one request, two different dependencies both declare `Depends(get_settings)`. With the default options, how many times does `get_settings` run?

*fastapi, fastapi-di, advanced* · Run as code

- [x] Once, and the result is reused within that request
- [ ] Twice, once for each dependency
- [ ] Once, and the result is reused for the life of the application
- [ ] Three times, including the route itself

**Explanation shown:** FastAPI caches each dependency's result for the length of a single request. Use `Depends(get_settings, use_cache=False)` to run it every time.

### 31. What is the difference between `session.flush()` and `session.commit()`?

*sqlalchemy, sqlalchemy-models, beginner* · Run as code

- [ ] `flush` makes the changes permanent; `commit` only checks them for mistakes
- [ ] `flush` throws away pending changes; `commit` writes them to the database
- [x] `flush` sends the SQL but leaves the transaction open; `commit` makes it permanent
- [ ] There is no difference; `flush` is simply the older name for `commit`

**Explanation shown:** After a flush you can read generated ids, but a rollback still undoes everything.

### 32. With default settings, you call `session.commit()` and then read `user.name`. What happens?

*sqlalchemy, sqlalchemy-models, intermediate* · Run as code

- [ ] SQLAlchemy returns the old value from memory
- [x] SQLAlchemy runs a SELECT to reload the user
- [ ] SQLAlchemy raises `DetachedInstanceError`
- [ ] SQLAlchemy returns None until you query again

**Explanation shown:** `expire_on_commit` is True by default, so attributes are reloaded when next used.

### 33. A query uses `joinedload` for two separate one-to-many collections, with 50 and 40 rows for one parent. What is the problem?

*sqlalchemy, sqlalchemy-perf, advanced* · Run as code

- [ ] The joins conflict, so SQLAlchemy loads only the first of the collections
- [ ] Each collection is loaded lazily, so 90 further queries are sent for it
- [ ] The parent is returned 90 times, so the session saves it 90 times over
- [x] The joins multiply, so the database returns 2,000 rows for that parent

**Explanation shown:** Joining both collections pairs every row of one with every row of the other. `selectinload` avoids this with one extra query per collection.

### 34. `fetch` is defined with `async def`. What does calling `fetch()` without `await` do?

*python-async, asyncio-basics, beginner* · Run as code

- [ ] It runs the body at once, exactly like a normal function
- [x] It returns a coroutine object, and the body does not run
- [ ] It runs the body in a new thread and returns None
- [ ] It raises a SyntaxError, because `await` is required

**Explanation shown:** A coroutine runs only when awaited or scheduled as a task. Python warns that it was never awaited.

### 36. Why do the Python docs advise keeping a reference to the result of `asyncio.create_task(job())`?

*python-async, async-pitfalls, advanced* · Found in documentation: <https://docs.python.org/3/library/asyncio-task.html>

- [x] The event loop holds only a weak reference, so the task can be garbage-collected
- [ ] The event loop starts the task only after the variable has been read at least once
- [ ] The task blocks the event loop until its result is assigned to a variable
- [ ] The task is run a second time if nothing has stored its result by the end

**Explanation shown:** Without a strong reference, a task may disappear before it finishes. Store tasks in a set, or use `asyncio.TaskGroup`.

### 37. Which serializer method must you call before reading `serializer.validated_data` in Django REST Framework?

*django-drf, drf-serializers, beginner* · Run as code

**Answer:** is_valid

**Also accepted:** `is_valid()`, `serializer.is_valid()`, `serializer.is_valid`, `.is_valid()`

**Explanation shown:** `validated_data` is available only after `is_valid()` has run the validation.

### 38. What does registering a `ModelViewSet` with a DRF router give you?

*django-drf, drf-serializers, intermediate* · Run as code

- [ ] URLs for listing and retrieving only; writes need extra views
- [x] URLs for listing, creating, retrieving, updating and deleting
- [ ] Admin pages for the model, available to staff accounts only
- [ ] Database tables for the model, without writing a migration

**Explanation shown:** `ModelViewSet` includes all the standard actions, and the router creates their URL patterns.

### 39. In what order does Django run the classes in the `MIDDLEWARE` setting?

*django-drf, drf-permissions, advanced* · Run as code

- [ ] Top to bottom for the request, then top to bottom for the response
- [ ] Bottom to top for the request, then top to bottom for the response
- [x] Top to bottom for the request, then bottom to top for the response
- [ ] In alphabetical order for the request, and reversed for the response

**Explanation shown:** Each middleware wraps the next one, like layers of an onion, so the first in sees the response last.

### 40. When does `books = Book.objects.filter(price__lt=500)` query the database?

*django-orm, django-querysets, beginner* · Run as code

- [x] Only when `books` is used, for example in a loop
- [ ] At once, when the `filter` call on that line runs
- [ ] When the server starts and first loads the model
- [ ] Only when you call `books.save()` at a later time

**Explanation shown:** QuerySets are lazy, so you can keep chaining filters without running a query.

### 41. Why use `Product.objects.filter(id=1).update(stock=F('stock') - 1)` instead of reading `stock`, subtracting 1 and saving?

*django-orm, django-querysets, intermediate* · Run as code

- [ ] It checks automatically that the stock can never fall below zero
- [ ] It sends the update in the background, so the page loads faster
- [ ] It also runs the model's `save()` method and its related signals
- [x] The database does the subtraction, so simultaneous orders are not lost

**Explanation shown:** `F()` refers to the current column value inside the UPDATE. `update()` does not call `save()`, and it does not prevent negative values by itself.

### 42. You must add a required column to a large table while the old version of the app is still running. Which order is safest?

*django-orm, django-migrations, advanced* · Found in documentation: <https://docs.djangoproject.com/en/5.2/howto/writing-migrations/>

- [ ] Add it as required at once, then deploy the code that fills it in
- [ ] Drop the table, create it with the column, then restore the rows
- [ ] Make it required first, then add a default, then fill in the rows
- [x] Add it as nullable, fill in existing rows, then make it required

**Explanation shown:** The old app does not set the new column, so it must stay optional until every writer fills it.

### 43. What is the main difference between `let` and `var`?

*javascript, js-es6, beginner* · Run as code

- [ ] `let` is scoped to its function; `var` to its block
- [ ] `let` values cannot change; `var` values always can
- [x] `let` is scoped to its block; `var` to its function
- [ ] `let` holds only numbers; `var` can hold any type

**Explanation shown:** A `let` declared inside `{ }` is not visible outside it, while a `var` is visible throughout the function.

### 44. What does calling `f()` return, if `async function f() { return 5; }`?

*javascript, js-es6, intermediate* · Run as code

- [ ] The number 5, available at once
- [ ] undefined, until `f` has finished
- [x] A Promise that fulfils with 5
- [ ] A function that returns 5 when called

**Explanation shown:** An async function always returns a Promise. Use `await f()` to get 5.

### 45. What does `for (var i = 0; i < 3; i++) setTimeout(() => console.log(i));` print?

*javascript, js-closures-promises, advanced* · Run as code

- [x] 3, 3, 3
- [ ] 0, 1, 2
- [ ] 2, 2, 2
- [ ] undefined, undefined, undefined

**Explanation shown:** All three callbacks share one `i`, which is already 3 when they run. With `let`, each iteration has its own `i`.

### 46. The environment has `PORT=3000`. What is the type of `process.env.PORT` in Node.js?

*nodejs, node-errors, beginner* · Run as code

- [ ] A number
- [ ] An object
- [ ] It is undefined
- [x] A string

**Explanation shown:** Environment variables are always strings, so convert them when you need a number.

### 48. `stream.write(chunk)` returns `false`. Which event should you wait for before writing more?

*nodejs, node-runtime, advanced* · Run as code

**Answer:** drain

**Also accepted:** `'drain'`, `"drain"`, `the drain event`, `drain event`

**Explanation shown:** `false` means the buffer is full. `drain` fires when it is safe to continue, which keeps memory use under control.

### 49. What does `app.use(express.json())` do?

*express, express-middleware, beginner* · Run as code

- [x] Parses JSON request bodies and puts the result in `req.body`
- [ ] Turns every response into JSON, whatever the route handler sends
- [ ] Rejects any request whose `Accept` header is not for JSON
- [ ] Loads the app's settings from a JSON file when it starts up

**Explanation shown:** Without a body parser, `req.body` is not filled in.

### 50. `app.get('/users/:id')` is registered before `app.get('/users/me')`, and it sends a response. What handles `GET /users/me`?

*express, express-routing, intermediate* · Run as code

- [ ] The second route, because exact paths are always preferred
- [ ] Both of the routes, one after the other in that same order
- [ ] Neither of them; Express stops with a duplicate route error
- [x] The first route, with `req.params.id` set to `'me'`

**Explanation shown:** Express uses the first route that matches, so register specific paths before ones with parameters.

### 51. An error-handling middleware is registered before the routes. A route then calls `next(err)`. What happens?

*express, express-routing, advanced* · Run as code

- [ ] The handler runs, because Express searches the whole stack for error handlers
- [ ] The handler runs twice: once before the route and again after the error
- [ ] The app stops at startup, because error handlers must be registered last
- [x] The handler is skipped, because Express only looks further down the stack

**Explanation shown:** Middleware runs in registration order, so error handlers belong after the routes they cover.

### 52. What does `setTimeout(fn, 100)` promise about when `fn` runs?

*node-event-loop, event-loop-phases, beginner* · Run as code

- [ ] After exactly 100 ms, even when other code is busy
- [ ] Within 100 ms, and as early as the loop has time
- [ ] After 100 ms, on a separate thread made for timers
- [x] No sooner than about 100 ms, and possibly later

**Explanation shown:** The delay is a minimum. If the main thread is busy, the callback has to wait.

### 53. How many threads does Node's libuv thread pool have by default?

*node-event-loop, libuv-concurrency, intermediate* · Found in documentation: <https://docs.libuv.org/en/v1.x/threadpool.html>

**Answer:** 4

**Also accepted:** `four`, `4 threads`, `four threads`

**Explanation shown:** The default is 4, and `UV_THREADPOOL_SIZE` changes it. File system work, `dns.lookup` and some crypto functions share the pool.

### 54. A CommonJS script runs `setTimeout(A, 0)`, `Promise.resolve().then(B)` and `process.nextTick(C)` in that order. In what order do the callbacks run?

*node-event-loop, event-loop-phases, advanced* · Run as code

- [ ] A, B, C
- [ ] B, C, A
- [ ] B, A, C
- [x] C, B, A

**Explanation shown:** When the script ends, Node empties the `nextTick` queue, then the promise microtasks, and only then moves on to timers.

### 55. What does `new String("hi") == new String("hi")` give in Java, and why?

*java, java-concurrency, beginner* · Found in documentation: <https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html>

- [ ] true, because `==` compares the contents of the strings
- [ ] true, because Java keeps only one copy of each string
- [x] false, because `==` compares references, not contents
- [ ] false, because the strings are compared before creation

**Explanation shown:** Each `new` creates a separate object. Use `equals()` to compare the text.

### 56. What does the statement `names.stream().filter(n -> { System.out.println(n); return true; });` print?

*java, java-collections, intermediate* · Found in documentation: <https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/package-summary.html>

- [ ] Every name, because `filter` visits each element at once
- [ ] Only the first name, because `filter` stops at a match
- [ ] The names in random order, because streams are parallel
- [x] Nothing, because the stream has no terminal operation

**Explanation shown:** Intermediate operations such as `filter` are lazy. They run only when a terminal operation such as `toList()` is called.

### 57. Two threads each run `count++` 1,000 times on a `volatile int count`. Why can the result be below 2,000?

*java, java-concurrency, advanced* · Found in documentation: <https://docs.oracle.com/javase/tutorial/essential/concurrency/interfere.html>

- [ ] `volatile` lets each thread keep its own copy, so one thread's total is always lost
- [ ] `volatile` stops the second thread from writing until the first has finished
- [x] `count++` is a read, an add and a write, and `volatile` does not make them one step
- [ ] `volatile` values are only 16 bits long, so the count wraps around too early

**Explanation shown:** Both threads can read the same value before either writes. Use `AtomicInteger` or a lock.

### 58. What is the default scope of a Spring bean?

*spring-boot, spring-ioc, beginner* · Found in documentation: <https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html>

**Answer:** singleton

**Also accepted:** `singleton scope`, `@Scope("singleton")`

**Explanation shown:** The container creates one instance and shares it everywhere the bean is injected.

### 59. A DTO has `@NotBlank` on `name`. The controller parameter has `@RequestBody` but no `@Valid` or `@Validated`. What happens when `name` is blank?

*spring-boot, spring-web, intermediate* · Found in documentation: <https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html>

- [ ] The request is rejected with 400, because constraints always run
- [ ] The request is rejected with 500, because `@Valid` is missing
- [x] The request is accepted, because the constraints are not checked
- [ ] The request is accepted, but `name` is changed to null for you

**Explanation shown:** Constraint annotations on a body are checked only when validation is requested, usually with `@Valid`.

### 60. A default-scoped `@Service` stores the current request's user in an instance field. What is wrong?

*spring-boot, spring-ioc, advanced* · Found in documentation: <https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html>

- [ ] Spring resets the fields after each call, so the user is always null
- [ ] Spring makes a service for each request, so memory use keeps growing
- [ ] Fields in a service must be static, so the application will not start
- [x] All requests share the service, so one user can see another's data

**Explanation shown:** Beans are singletons used by many threads at once. Pass request data as parameters instead.

### 61. What is the default fetch type of a `@OneToMany` relationship in JPA?

*jpa-hibernate, jpa-entities, beginner* · Found in documentation: <https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/OneToMany.html>

**Answer:** LAZY

**Also accepted:** `FetchType.LAZY`, `lazy loading`, `lazy fetch`

**Explanation shown:** Collections load when first used. `@ManyToOne` and `@OneToOne` are EAGER by default.

### 62. What usually causes a `LazyInitializationException`?

*jpa-hibernate, jpa-entities, intermediate* · Found in documentation: <https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/LazyInitializationException.html>

- [ ] Using a lazy association more than once inside the same transaction
- [ ] Marking an association as EAGER when the related table is empty
- [x] Using a lazy association after the persistence context has closed
- [ ] Saving an entity whose id has not been generated by the database

**Explanation shown:** Hibernate can no longer load the data. Fetch what you need inside the transaction, for example with a fetch join.

### 63. With Spring's default proxies, a non-transactional method calls `this.save()`, and `save()` in the same class is `@Transactional`. What happens?

*jpa-hibernate, jpa-transactions, advanced* · Found in documentation: <https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html>

- [x] No transaction starts, because the call does not go through the proxy
- [ ] A transaction starts, because the annotation is read on every call
- [ ] Two transactions start, one for each of the methods in the class
- [ ] The application does not start, because such calls are not allowed

**Explanation shown:** Spring adds the transaction in a proxy around the bean. A call through `this` goes straight to the object.

### 64. Which data structure removes the most recently added item first?

*dsa, dsa-structures, beginner* · Found in documentation: <https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Stack.html>

**Answer:** stack

**Also accepted:** `a stack`, `stacks`, `LIFO stack`

**Explanation shown:** A stack is last in, first out. A queue is first in, first out.

### 65. What must be true of a list before you can use binary search on it?

*dsa, dsa-algorithms, beginner* · Run as code

- [x] It must be sorted by the value you search for
- [ ] It must contain an even number of elements in total
- [ ] It must not contain the same value twice
- [ ] It must contain only positive whole numbers

**Explanation shown:** Each step discards half of the list, which is only safe when the order is known.

### 66. Which algorithm finds the path with the fewest edges in an unweighted graph?

*dsa, dsa-algorithms, intermediate* · Run as code

- [x] Breadth-first search
- [ ] Depth-first search
- [ ] Topological sort
- [ ] Binary search

**Explanation shown:** Breadth-first search visits nodes in order of distance from the start, so it first reaches each node by a shortest path.

### 67. What is the worst-case time to look up a key in a hash table that uses linked lists for collisions, and when does it happen?

*dsa, dsa-structures, intermediate* · Run as code

- [ ] O(1), since the hash always points to the exact key
- [x] O(n), when all the keys fall into the same bucket
- [ ] O(log n), when the keys were inserted in sorted order
- [ ] O(n log n), when the table has to grow during lookup

**Explanation shown:** Lookups are O(1) on average, but a bucket holding every key must be searched one by one.

### 68. What is the time complexity of `for i in range(n): j = n; while j > 0: j //= 2`, with the `while` inside the `for`?

*dsa, dsa-structures, advanced* · Run as code

- [ ] O(n)
- [ ] O(n²)
- [ ] O(log n)
- [x] O(n log n)

**Explanation shown:** The inner loop halves `j` each time, so it takes about log n steps, and it runs n times.

### 69. You need the k largest values from a stream of n numbers, where k is small and n is huge. Which approach uses O(k) memory?

*dsa, dsa-algorithms, advanced* · Run as code

- [ ] Keep a max-heap of every value seen and remove the largest from it k times over
- [x] Keep a min-heap of size k and replace its smallest value when a larger one arrives
- [ ] Store all the values in a list, sort it once at the end and take the last k
- [ ] Store all the values in a hash set and look for the maximum in it k times over

**Explanation shown:** The smallest of the current top k is always at the root, so each number costs at most O(log k).

### 70. What does `git add app.py` do?

*git, git-history, beginner* · Run as code

- [ ] Saves the file's current content as a new local commit
- [ ] Uploads the file's current content to the remote
- [ ] Creates an empty file called `app.py` in the repo
- [x] Stages the file's current content for the next commit

**Explanation shown:** Only staged content is included in `git commit`.

### 71. What is the difference between `git fetch` and `git pull`?

*git, git-teamwork, beginner* · Run as code

- [ ] `fetch` brings new commits into your branch; `pull` only downloads them
- [ ] `fetch` downloads one file; `pull` downloads the whole of the repository
- [ ] `fetch` is for public repositories; `pull` is for the private ones only
- [x] `fetch` only downloads new commits; `pull` also brings them into your branch

**Explanation shown:** After a fetch you can look at the changes before merging them.

### 72. A bad commit is already on the shared `main` branch. How do you undo it without rewriting history?

*git, git-teamwork, intermediate* · Run as code

- [ ] `git reset --hard <commit>~1`, followed by a forced push to `main`
- [ ] `git commit --amend`, which edits the bad commit where it already is
- [x] `git revert <commit>`, which adds a commit with the opposite changes
- [ ] `git stash`, which hides the bad commit from everyone on the branch

**Explanation shown:** Reverting keeps the existing commits, so nobody else's copy of the branch breaks.

### 73. Why should you avoid rebasing commits that others have already based work on?

*git, git-history, intermediate* · Run as code

- [ ] Rebasing deletes the remote branch, so nobody else is able to push to it
- [ ] Rebasing joins all commits into one, so the individual messages are lost
- [x] Rebasing creates new commits with new ids, so their history no longer matches
- [ ] Rebasing locks the branch, so others must wait until you finish with it

**Explanation shown:** Their copies still contain the old commits, which leads to duplicates and confusing conflicts.

### 75. An API key was pushed to a public repository, then removed in the next commit. What must you do first?

*git, git-teamwork, advanced* · Run as code

- [ ] Nothing more, because the newest commit no longer contains the key
- [x] Revoke the key, because it is still in the history and may be copied
- [ ] Add the file to `.gitignore`, which also removes it from the history
- [ ] Make the repository private, which cancels any copies made earlier

**Explanation shown:** Old commits remain readable, so treat the key as stolen. Cleaning the history can come afterwards.

### 76. How are a Docker image and a container related?

*docker, docker-images, beginner* · Found in documentation: <https://docs.docker.com/reference/cli/docker/container/create/>

- [ ] An image is a running or stopped instance created from a container
- [ ] A container is a compressed image that is ready to be downloaded
- [x] A container is a running or stopped instance created from an image
- [ ] They are the same thing, seen before and after it is uploaded

**Explanation shown:** One read-only image can be used to start many containers.

### 77. What does `-p 8080:80` mean in `docker run -p 8080:80 web`?

*docker, docker-running, beginner* · Found in documentation: <https://docs.docker.com/engine/network/port-publishing/>

- [ ] Port 80 on the host goes to port 8080 in the container
- [ ] The container may use any port between 80 and 8080
- [ ] The container runs 80 copies, starting at port 8080
- [x] Port 8080 on the host goes to port 80 in the container

**Explanation shown:** The order is host first, then container.

### 78. Why do Dockerfiles often copy `requirements.txt` and install packages before copying the rest of the code?

*docker, docker-images, intermediate* · Found in documentation: <https://docs.docker.com/build/cache/>

- [ ] So the packages can be shared with the host machine's Python
- [ ] So the code cannot be read by anyone who has the image
- [ ] So the packages are installed again on every single build
- [x] So the install step stays cached when only the code changes

**Explanation shown:** A changed layer invalidates every layer after it. Putting things that rarely change first keeps builds fast.

### 79. A Compose file defines the services `api` and `db` on the default network. Which host name should `api` use to reach the database?

*docker, docker-running, intermediate* · Found in documentation: <https://docs.docker.com/compose/how-tos/networking/>

**Answer:** db

**Also accepted:** `'db'`, `"db"`

**Explanation shown:** Compose lets services find each other by service name. `localhost` would mean the `api` container itself.

### 80. What is the main benefit of a multi-stage Docker build?

*docker, docker-images, advanced* · Found in documentation: <https://docs.docker.com/build/building/multi-stage/>

- [ ] Each stage runs in its own container, so the app can use several CPU cores
- [x] Build tools are left behind, so the final image is smaller and has less to attack
- [ ] Every stage is included in the final image, so that problems are easier to find
- [ ] The image is built on several machines, so it works on any operating system

**Explanation shown:** The last stage copies only the finished files from earlier stages.

### 82. What is the main purpose of continuous integration?

*ci-cd, ci-pipelines, beginner* · Found in documentation: <https://martinfowler.com/articles/continuousIntegration.html>

- [ ] To write the release notes after each version is out
- [ ] To let developers work for months without merging code
- [ ] To replace code review with a fully automatic approval
- [x] To build and test every change soon after it is pushed

**Explanation shown:** Frequent, automatically tested merges show problems while they are still small.

### 83. How does continuous delivery differ from continuous deployment?

*ci-cd, cd-releases, beginner* · Found in documentation: <https://martinfowler.com/bliki/ContinuousDelivery.html>

- [ ] Delivery releases changes automatically; deployment waits for a person to release them
- [ ] Delivery is for mobile apps that need a store review; deployment is only for websites
- [ ] Delivery runs the tests on every change; deployment skips them so that releases are fast
- [x] Delivery keeps changes ready and a person releases them; deployment releases them automatically

**Explanation shown:** Both depend on automated checks. The difference is the final step to production.

### 84. Where should a pipeline's production database password be kept?

*ci-cd, ci-pipelines, intermediate* · Found in documentation: <https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html>

- [x] In the CI system's secret store, given to the job when it runs
- [ ] In the pipeline file, so that every change to it can be reviewed
- [ ] In the Docker image, so the app always has it when it starts
- [ ] In the build log, so the team can find it when a job fails

**Explanation shown:** Anything in the repository, image or log can be read by people who should not have it.

### 85. How does a blue-green deployment allow a fast rollback?

*ci-cd, cd-releases, intermediate* · Found in documentation: <https://martinfowler.com/bliki/BlueGreenDeployment.html>

- [ ] The old version is rebuilt from its source whenever an error is found
- [ ] The new version is tested for so long that it never needs rollback
- [x] The old version keeps running, so traffic can be switched back to it
- [ ] The new version replaces servers one by one, each with a backup

**Explanation shown:** Two full environments exist side by side, and only one receives live traffic.

### 86. Why build an artifact once and promote that same artifact from staging to production?

*ci-cd, cd-releases, advanced* · Found in documentation: <https://12factor.net/build-release-run>

- [ ] So staging and production can share a single database
- [ ] So the tests in staging can be skipped when time is short
- [ ] So production can be given newer packages than staging
- [x] So what runs in production is exactly what was tested

**Explanation shown:** A second build can pick up different dependencies or tools. Only the configuration should differ.

### 87. During a rolling deployment, a migration renames a column that the old version still uses. What is the problem, and the usual fix?

*ci-cd, cd-releases, advanced* · Found in documentation: <https://martinfowler.com/bliki/ParallelChange.html>

- [x] Old instances break; add the new column first and drop the old one in a later release
- [ ] New instances break; run the migration again after every instance has been replaced
- [ ] Nothing breaks; the database keeps the old name working until all instances restart
- [ ] Both versions break; stop using migrations and change the columns by hand instead

**Explanation shown:** Both versions run at the same time, so each schema change must work with both. This is often called expand and contract.

### 88. What does putting a message queue between two services achieve?

*message-queues, mq-delivery, beginner* · Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling>

- [x] The sender can carry on even if the receiver is slow or down
- [ ] The receiver replies much faster than it would to a direct call
- [ ] The two services can share the same memory and variables
- [ ] The messages can never be lost, delayed or sent two times

**Explanation shown:** The queue holds the messages until the receiver is ready. Delivery guarantees still depend on how it is set up.

### 89. When should a consumer acknowledge a message that must not be lost?

*message-queues, mq-delivery, beginner* · Found in documentation: <https://www.rabbitmq.com/docs/confirms>

- [ ] As soon as it receives it, before doing any work
- [ ] Before it connects to the message broker
- [ ] Never, since the broker deletes it anyway
- [x] After it has finished processing the message

**Explanation shown:** If the consumer crashes before acknowledging, the broker can deliver the message again.

### 91. What is the usual name for the separate queue that holds messages which failed processing too many times?

*message-queues, mq-reliability, intermediate* · Found in documentation: <https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html>

**Answer:** dead-letter queue

**Also accepted:** `dead letter queue`, `dlq`, `dead-letter`, `dead letter`, `dead-letter queue (dlq)`

**Explanation shown:** It keeps bad messages from blocking the main queue, and lets people inspect them.

### 92. A Kafka topic has several partitions. How do you keep all the events of one order in sequence?

*message-queues, mq-reliability, advanced* · Found in documentation: <https://kafka.apache.org/41/getting-started/introduction/>

- [ ] Add more consumers, so that all of the partitions are read at once
- [ ] Nothing is needed, because Kafka keeps order across a whole topic
- [ ] Send each event to every partition, so that all of them have a copy
- [x] Use the order id as the message key, so they go to one partition

**Explanation shown:** Kafka guarantees order only within a partition, and messages with the same key go to the same partition.

### 93. A Kafka topic has 4 partitions, and one consumer group with 6 consumers reads it. How many of the consumers receive nothing?

*message-queues, mq-delivery, advanced* · Found in documentation: <https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html>

**Answer:** 2

**Also accepted:** `two`, `2 consumers`, `two consumers`

**Explanation shown:** Within a group, each partition is read by only one consumer, so two are left without a partition.
