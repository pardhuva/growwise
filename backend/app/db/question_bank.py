"""Further questions for the catalog, added after the first three per skill.

Every skill needs at least six questions, two per difficulty: three give it a
first level, three new ones are left for a retake, and all six together carry
enough evidence for "strong".

Options list the right answer first. `_mcq` spreads the stored letters evenly,
and each assessment shuffles them again.
"""

from zlib import crc32


def _mcq(
    skill: str,
    topic: str,
    difficulty: str,
    prompt: str,
    right: str,
    wrong: tuple[str, str, str],
    explanation: str,
) -> dict:
    position = crc32(prompt.encode()) % 4
    texts = list(wrong)
    texts.insert(position, right)
    return {
        "skill_slug": skill,
        "topic_slug": topic,
        "question_type": "mcq",
        "difficulty": difficulty,
        "prompt": prompt,
        "options": [
            {"key": key, "text": text} for key, text in zip("ABCD", texts, strict=True)
        ],
        "correct_answer": "ABCD"[position],
        "accepted_answers": None,
        "explanation": explanation,
    }


def _typed(
    skill: str,
    topic: str,
    difficulty: str,
    prompt: str,
    answer: str,
    also_accepted: list[str],
    explanation: str,
) -> dict:
    return {
        "skill_slug": skill,
        "topic_slug": topic,
        "question_type": "objective",
        "difficulty": difficulty,
        "prompt": prompt,
        "options": None,
        "correct_answer": answer,
        "accepted_answers": also_accepted,
        "explanation": explanation,
    }


MORE_QUESTIONS = [
    # --- HTTP and REST APIs ---
    _typed(
        "http-rest-apis", "http-methods-status", "beginner",
        "Which HTTP status code is normally used when a DELETE succeeds and the response has no body?",
        "204", ["204 No Content", "No Content"],
        "204 No Content means the request succeeded and there is nothing to return.",
    ),
    _mcq(
        "http-rest-apis", "rest-design", "intermediate",
        "Two clients load the same resource, then both send a PUT. How can the server reject the second, outdated update?",
        "Require an `If-Match` header holding the ETag the client last read",
        (
            "Require a `Cache-Control: no-store` header on both of the requests",
            "Return 201 for the first update and 200 for every one after it",
            "Accept only PATCH, because it can never overwrite newer data",
        ),
        "The ETag changes after the first update, so the second `If-Match` no longer matches and the server returns 412 Precondition Failed.",
    ),
    _mcq(
        "http-rest-apis", "rest-design", "advanced",
        "A POST that charges a card times out, so the client cannot tell whether it worked. What makes a retry safe?",
        "Sending the same idempotency key, which the server remembers with the result",
        (
            "Waiting for longer than the server's own timeout before sending the same request",
            "Retrying with a different request id, so the server treats it as new",
            "Changing the method to GET, since GET requests can always be repeated",
        ),
        "The server recognises the repeated key and returns the stored result instead of charging again.",
    ),
    # --- Database fundamentals ---
    _mcq(
        "database-fundamentals", "sql-indexing", "beginner",
        "`customers LEFT JOIN orders` is used to list customers. What happens to a customer who has no orders?",
        "They appear once, with NULL in the order columns",
        (
            "They are left out of the result, as there is nothing to join",
            "They appear once, with 0 in the order columns",
            "The query fails because the join has no match",
        ),
        "A left join keeps every row from the left table and fills the missing right side with NULL.",
    ),
    _mcq(
        "database-fundamentals", "sql-indexing", "intermediate",
        "Some rows have no manager. What does `SELECT * FROM employees WHERE manager_id = NULL` return?",
        "No rows, because comparing with NULL is never true",
        (
            "Every row where `manager_id` has not been set to a value",
            "Every row, because NULL matches any value at all",
            "An error, because NULL cannot be used in WHERE",
        ),
        "`= NULL` gives unknown, not true. Use `IS NULL` to find missing values.",
    ),
    _mcq(
        "database-fundamentals", "transactions-acid", "advanced",
        "At Read Committed, two transactions each read a balance of 100, subtract 10 in application code, then write 90. Which change prevents the lost update?",
        "Run `UPDATE accounts SET balance = balance - 10` instead",
        (
            "Add an index on `balance`, so that both writes are faster",
            "Commit each read separately before writing the new value",
            "Select the balance twice and write the second value read",
        ),
        "The database locks the row and applies each subtraction to the latest value, giving 80. `SELECT ... FOR UPDATE` before reading would also work.",
    ),
    # --- Authentication and authorization ---
    _mcq(
        "auth-and-security", "jwt-bearer", "beginner",
        "What is the difference between authentication and authorization?",
        "Authentication confirms who you are; authorization decides what you may do",
        (
            "Authentication decides what you may do; authorization confirms who you are",
            "Authentication is for people; authorization is only for other services",
            "Authentication happens on every request; authorization only at login",
        ),
        "An API first identifies the caller, then checks whether that caller is allowed to perform the action.",
    ),
    _mcq(
        "auth-and-security", "password-hashing", "intermediate",
        "What does a unique random salt for each password protect against?",
        "Using one precomputed table of hashes against every account",
        (
            "Guessing a weak password by trying it on the normal login form",
            "Reading the password while it travels over the network",
            "Stealing the session token after the user has logged in",
        ),
        "With unique salts, equal passwords have different hashes, so each one must be attacked separately.",
    ),
    _mcq(
        "auth-and-security", "jwt-bearer", "advanced",
        "An API checks only a JWT's signature and expiry. A user's access token is stolen. What is the main problem, and a common way to limit it?",
        "It works until it expires, so keep it short-lived and use revocable refresh tokens",
        (
            "It works until the user logs out, so ask people to log out after each session",
            "It works only from the victim's IP address, so block that address for a while",
            "It stops working once copied, so the only problem is a confusing error message",
        ),
        "Nothing is looked up on the server, so a signed token cannot be withdrawn. Short lifetimes and a revocable refresh token, or a denylist, limit the damage.",
    ),
    # --- Caching ---
    _typed(
        "caching", "cache-patterns", "beginner",
        "A cache receives 1,000 lookups and answers 850 of them. What is its hit ratio, as a percentage?",
        "85", ["85%", "85 %", "85 percent"],
        "Hit ratio is hits divided by all lookups: 850 / 1,000 = 85%.",
    ),
    _mcq(
        "caching", "cache-invalidation", "intermediate",
        "With cache-aside, what is the usual step after updating a record in the database?",
        "Delete the cached entry, so the next read loads the new value",
        (
            "Extend the entry's TTL, so that the cached value lasts longer",
            "Do nothing, since the cache notices database changes itself",
            "Restart the cache, so that every entry is loaded again at once",
        ),
        "Deleting is simple and safe: the next miss reads the current record and caches it.",
    ),
    _mcq(
        "caching", "cache-patterns", "advanced",
        "Why add a small random amount to the TTL of many entries that are cached at the same moment?",
        "So they do not all expire together and flood the database",
        (
            "So attackers cannot predict which of the keys are in the cache",
            "So the cache uses less memory for each entry it stores",
            "So every reader is certain to see the most recent value",
        ),
        "Jitter spreads the expiry times, so the reloads are spread out too.",
    ),
    # --- System design ---
    _mcq(
        "system-design", "traffic-control", "beginner",
        "Why does a load balancer run health checks against each API instance?",
        "To stop sending requests to instances that are failing",
        (
            "To measure how fast each user's connection happens to be",
            "To restart the database whenever an instance is slow",
            "To encrypt the traffic between the separate instances",
        ),
        "An instance that fails its checks is taken out of rotation until it recovers.",
    ),
    _mcq(
        "system-design", "async-queues", "intermediate",
        "Why should retries use exponential backoff with jitter rather than a fixed one-second delay?",
        "It gives a struggling service room to recover and spreads the retries out",
        (
            "It guarantees that the request will succeed on the second or third retry",
            "It keeps the requests in the order in which the users originally sent them",
            "It avoids the need to set any limit on how many retries a client can make",
        ),
        "Growing delays reduce the load, and jitter stops many clients from retrying at the same instant. A retry limit is still needed.",
    ),
    _mcq(
        "system-design", "async-queues", "advanced",
        "What does a circuit breaker do while it is open?",
        "Fails calls at once without contacting the unhealthy dependency",
        (
            "Queues every call until the unhealthy dependency is available again",
            "Sends each call twice, to make a successful reply more likely",
            "Lets all calls through, but writes a log entry for each failure",
        ),
        "Failing fast frees resources and gives the dependency time to recover. After a pause, a few trial calls decide whether to close the circuit.",
    ),
    # --- Scalability ---
    _mcq(
        "scalability", "horizontal-scaling", "beginner",
        "Which of these is horizontal scaling?",
        "Running the API on four servers instead of one",
        (
            "Moving the API to a server with four times the RAM",
            "Rewriting the API's slowest endpoint to use less CPU",
            "Giving the API's database a disk four times as large",
        ),
        "Horizontal scaling adds machines. Making one machine bigger is vertical scaling.",
    ),
    _mcq(
        "scalability", "db-scaling", "intermediate",
        "PostgreSQL allows 100 connections. You run 20 API instances, each with a pool of up to 20 connections. What is the risk under load?",
        "Up to 400 connections are wanted, so some are refused",
        (
            "Only 20 connections are used, so the database sits idle",
            "PostgreSQL raises its own limit and runs out of disk space",
            "The pools share connections, so responses can get mixed up",
        ),
        "Pool sizes add up across instances. Use smaller pools or a shared pooler such as PgBouncer.",
    ),
    _mcq(
        "scalability", "db-scaling", "advanced",
        "An events table is sharded by creation date, one month per shard. Why might this scale writes poorly?",
        "All new events go to the current month's shard, so it becomes a hot spot",
        (
            "Each new event has to be copied to every shard before it is accepted",
            "Dates cannot be compared, so each write must scan all of the shards first",
            "Old shards are locked whenever a new month begins, so writes must wait",
        ),
        "The shard key should spread writes. A key such as a hashed user id does this, at the cost of slower date-range queries.",
    ),
    # --- Python and FastAPI ---
    _mcq(
        "python", "python-core", "beginner",
        "After running `a = [1, 2]; b = a; b.append(3)`, what is the value of `a`?",
        "`[1, 2, 3]`",
        (
            "`[1, 2]`",
            "`[3]`",
            "`[1, 2, [3]]`",
        ),
        "`b = a` does not copy the list. Both names refer to the same object, so a change made through `b` is visible through `a`.",
    ),
    _mcq(
        "python", "python-core", "intermediate",
        "Given `gen = (n * n for n in range(3))`, what are the results of calling `list(gen)` twice in a row?",
        "`[0, 1, 4]`, then `[]`",
        (
            "`[0, 1, 4]` both times",
            "`[0, 1, 4]`, then a `StopIteration` error",
            "`[1, 4, 9]`, then `[]`",
        ),
        "A generator can be consumed only once. The first call uses up every value, so the second finds nothing left and returns an empty list.",
    ),
    _mcq(
        "python", "python-core", "advanced",
        "Given `t = ([1],)`, what happens when you run `t[0] += [2]`?",
        "It raises `TypeError`, but `t[0]` is now `[1, 2]`",
        (
            "It succeeds, and `t[0]` is `[1, 2]`",
            "It raises `TypeError`, and `t[0]` is still `[1]` afterwards",
            "It succeeds, and `t` becomes a new tuple",
        ),
        "`+=` first extends the list in place, then tries to assign the result back to `t[0]`. Tuples do not allow item assignment, so it raises `TypeError` after the list has already changed.",
    ),
    _mcq(
        "python", "python-oop", "beginner",
        "When does the `finally` block of a `try` statement run?",
        "Whether or not an exception is raised, even if `try` returns",
        (
            "Only when no exception is raised",
            "Only when an `except` block in the same statement handles an exception",
            "Only when an exception is not handled",
        ),
        "`finally` runs on the way out of the `try` statement in every case, including a `return`, which makes it suitable for cleanup.",
    ),
    _typed(
        "python", "python-oop", "intermediate",
        "Which decorator from the `functools` module is applied to a decorator's inner function so that it keeps the original function's name and docstring?",
        "wraps", ["functools.wraps", "@wraps", "@functools.wraps", "wraps(func)", "@wraps(func)", "@functools.wraps(func)"],
        "`functools.wraps` copies metadata such as `__name__` and `__doc__` from the original function. Without it, the decorated function reports the inner function's details.",
    ),
    _mcq(
        "python", "python-oop", "advanced",
        "A decorator `def memo(fn):` creates `cache = {}` before defining the inner function that uses it. If `memo` decorates two different functions, how many cache dictionaries are there?",
        "Two, one for each decorated function",
        (
            "One, shared by both of the functions",
            "One new dictionary for every call",
            "One per argument value",
        ),
        "The body of `memo` runs once each time it decorates a function. Each run creates its own `cache`, which that inner function keeps in its closure between calls.",
    ),
    _typed(
        "fastapi", "fastapi-validation", "beginner",
        "Which HTTP status code does FastAPI return by default when a request body fails validation?",
        "422", ["422 Unprocessable Entity", "422 Unprocessable Content", "HTTP 422"],
        "FastAPI raises `RequestValidationError` and responds with 422, including details of each invalid field.",
    ),
    _mcq(
        "fastapi", "fastapi-validation", "intermediate",
        "A route declares `response_model=UserOut`, which has only `id` and `name`. The handler returns a dict that also contains `password_hash`. What does the client receive?",
        "Only `id` and `name`",
        (
            "All three fields",
            "A server error, because of the extra field",
            "All three fields, with `password_hash` set to null",
        ),
        "FastAPI filters the returned data through `response_model`, so undeclared fields are removed. This helps stop internal data from leaking.",
    ),
    _mcq(
        "fastapi", "fastapi-validation", "advanced",
        "In a PATCH endpoint, every field of the Pydantic model `data` defaults to `None`. Which call returns only the fields the client sent, keeping any explicitly sent as null?",
        "`data.model_dump(exclude_unset=True)`",
        (
            "`data.model_dump(exclude_none=True)`",
            "`data.model_dump(exclude_defaults=True)`",
            "`data.model_dump()`",
        ),
        "`exclude_unset` drops only the fields missing from the request. `exclude_none` and `exclude_defaults` would also drop a null the client sent on purpose to clear a value.",
    ),
    _mcq(
        "fastapi", "fastapi-di", "beginner",
        "A router is created with `APIRouter(prefix=\"/users\")` and has a route `@router.get(\"/{user_id}\")`. It is added with `app.include_router(router, prefix=\"/api\")`. What is the route's full path?",
        "`/api/users/{user_id}`",
        (
            "`/users/{user_id}`",
            "`/api/{user_id}`",
            "`/users/api/{user_id}`",
        ),
        "The prefix given to `include_router` comes first, then the router's own prefix, then the route's path.",
    ),
    _mcq(
        "fastapi", "fastapi-di", "intermediate",
        "`GET /users/{user_id}`, with `user_id: int`, is declared before `GET /users/me`. What happens to a request for `/users/me`?",
        "It fails validation, because `me` is not an integer",
        (
            "It reaches the `/users/me` route, because exact paths win",
            "It reaches both routes in order",
            "It returns 404, because the paths conflict",
        ),
        "Routes are matched in the order they are declared, so the first one captures `me` as `user_id`. Declare fixed paths before parameterised ones.",
    ),
    _mcq(
        "fastapi", "fastapi-di", "advanced",
        "During one request, two different dependencies both declare `Depends(get_settings)`. With the default options, how many times does `get_settings` run?",
        "Once, and the result is reused within that request",
        (
            "Twice, once for each dependency",
            "Once, and the result is reused for the life of the application",
            "Three times, including the route itself",
        ),
        "FastAPI caches each dependency's result for the length of a single request. Use `Depends(get_settings, use_cache=False)` to run it every time.",
    ),
    # --- SQLAlchemy ---
    _mcq(
        "sqlalchemy", "sqlalchemy-models", "beginner",
        "What is the difference between `session.flush()` and `session.commit()`?",
        "`flush` sends the SQL but leaves the transaction open; `commit` makes it permanent",
        (
            "`flush` makes the changes permanent; `commit` only checks them for mistakes",
            "`flush` throws away pending changes; `commit` writes them to the database",
            "There is no difference; `flush` is simply the older name for `commit`",
        ),
        "After a flush you can read generated ids, but a rollback still undoes everything.",
    ),
    _mcq(
        "sqlalchemy", "sqlalchemy-models", "intermediate",
        "With default settings, you call `session.commit()` and then read `user.name`. What happens?",
        "SQLAlchemy runs a SELECT to reload the user",
        (
            "SQLAlchemy returns the old value from memory",
            "SQLAlchemy raises `DetachedInstanceError`",
            "SQLAlchemy returns None until you query again",
        ),
        "`expire_on_commit` is True by default, so attributes are reloaded when next used.",
    ),
    _mcq(
        "sqlalchemy", "sqlalchemy-perf", "advanced",
        "A query uses `joinedload` for two separate one-to-many collections, with 50 and 40 rows for one parent. What is the problem?",
        "The joins multiply, so the database returns 2,000 rows for that parent",
        (
            "The joins conflict, so SQLAlchemy loads only the first of the collections",
            "Each collection is loaded lazily, so 90 further queries are sent for it",
            "The parent is returned 90 times, so the session saves it 90 times over",
        ),
        "Joining both collections pairs every row of one with every row of the other. `selectinload` avoids this with one extra query per collection.",
    ),
    # --- Python asynchronous programming ---
    _mcq(
        "python-async", "asyncio-basics", "beginner",
        "`fetch` is defined with `async def`. What does calling `fetch()` without `await` do?",
        "It returns a coroutine object, and the body does not run",
        (
            "It runs the body at once, exactly like a normal function",
            "It runs the body in a new thread and returns None",
            "It raises a SyntaxError, because `await` is required",
        ),
        "A coroutine runs only when awaited or scheduled as a task. Python warns that it was never awaited.",
    ),
    _typed(
        "python-async", "asyncio-basics", "intermediate",
        "About how many seconds does `await asyncio.gather(asyncio.sleep(1), asyncio.sleep(1), asyncio.sleep(1))` take?",
        "1", ["1 second", "1s", "one", "one second", "1.0"],
        "The three sleeps run concurrently, so the total is the longest one, not the sum.",
    ),
    _mcq(
        "python-async", "async-pitfalls", "advanced",
        "Why do the Python docs advise keeping a reference to the result of `asyncio.create_task(job())`?",
        "The event loop holds only a weak reference, so the task can be garbage-collected",
        (
            "The event loop starts the task only after the variable has been read at least once",
            "The task blocks the event loop until its result is assigned to a variable",
            "The task is run a second time if nothing has stored its result by the end",
        ),
        "Without a strong reference, a task may disappear before it finishes. Store tasks in a set, or use `asyncio.TaskGroup`.",
    ),
    # --- Django and DRF ---
    _typed(
        "django-drf", "drf-serializers", "beginner",
        "Which serializer method must you call before reading `serializer.validated_data` in Django REST Framework?",
        "is_valid", ["is_valid()", "serializer.is_valid()", "serializer.is_valid", ".is_valid()"],
        "`validated_data` is available only after `is_valid()` has run the validation.",
    ),
    _mcq(
        "django-drf", "drf-serializers", "intermediate",
        "What does registering a `ModelViewSet` with a DRF router give you?",
        "URLs for listing, creating, retrieving, updating and deleting",
        (
            "URLs for listing and retrieving only; writes need extra views",
            "Admin pages for the model, available to staff accounts only",
            "Database tables for the model, without writing a migration",
        ),
        "`ModelViewSet` includes all the standard actions, and the router creates their URL patterns.",
    ),
    _mcq(
        "django-drf", "drf-permissions", "advanced",
        "In what order does Django run the classes in the `MIDDLEWARE` setting?",
        "Top to bottom for the request, then bottom to top for the response",
        (
            "Top to bottom for the request, then top to bottom for the response",
            "Bottom to top for the request, then top to bottom for the response",
            "In alphabetical order for the request, and reversed for the response",
        ),
        "Each middleware wraps the next one, like layers of an onion, so the first in sees the response last.",
    ),
    # --- Django ORM ---
    _mcq(
        "django-orm", "django-querysets", "beginner",
        "When does `books = Book.objects.filter(price__lt=500)` query the database?",
        "Only when `books` is used, for example in a loop",
        (
            "At once, when the `filter` call on that line runs",
            "When the server starts and first loads the model",
            "Only when you call `books.save()` at a later time",
        ),
        "QuerySets are lazy, so you can keep chaining filters without running a query.",
    ),
    _mcq(
        "django-orm", "django-querysets", "intermediate",
        "Why use `Product.objects.filter(id=1).update(stock=F('stock') - 1)` instead of reading `stock`, subtracting 1 and saving?",
        "The database does the subtraction, so simultaneous orders are not lost",
        (
            "It checks automatically that the stock can never fall below zero",
            "It sends the update in the background, so the page loads faster",
            "It also runs the model's `save()` method and its related signals",
        ),
        "`F()` refers to the current column value inside the UPDATE. `update()` does not call `save()`, and it does not prevent negative values by itself.",
    ),
    _mcq(
        "django-orm", "django-migrations", "advanced",
        "You must add a required column to a large table while the old version of the app is still running. Which order is safest?",
        "Add it as nullable, fill in existing rows, then make it required",
        (
            "Add it as required at once, then deploy the code that fills it in",
            "Drop the table, create it with the column, then restore the rows",
            "Make it required first, then add a default, then fill in the rows",
        ),
        "The old app does not set the new column, so it must stay optional until every writer fills it.",
    ),
    # --- JavaScript ---
    _mcq(
        "javascript", "js-es6", "beginner",
        "What is the main difference between `let` and `var`?",
        "`let` is scoped to its block; `var` to its function",
        (
            "`let` is scoped to its function; `var` to its block",
            "`let` values cannot change; `var` values always can",
            "`let` holds only numbers; `var` can hold any type",
        ),
        "A `let` declared inside `{ }` is not visible outside it, while a `var` is visible throughout the function.",
    ),
    _mcq(
        "javascript", "js-es6", "intermediate",
        "What does calling `f()` return, if `async function f() { return 5; }`?",
        "A Promise that fulfils with 5",
        (
            "The number 5, available at once",
            "undefined, until `f` has finished",
            "A function that returns 5 when called",
        ),
        "An async function always returns a Promise. Use `await f()` to get 5.",
    ),
    _mcq(
        "javascript", "js-closures-promises", "advanced",
        "What does `for (var i = 0; i < 3; i++) setTimeout(() => console.log(i));` print?",
        "3, 3, 3",
        ("0, 1, 2", "2, 2, 2", "undefined, undefined, undefined"),
        "All three callbacks share one `i`, which is already 3 when they run. With `let`, each iteration has its own `i`.",
    ),
    # --- Node.js ---
    _mcq(
        "nodejs", "node-errors", "beginner",
        "The environment has `PORT=3000`. What is the type of `process.env.PORT` in Node.js?",
        "A string",
        ("A number", "An object", "It is undefined"),
        "Environment variables are always strings, so convert them when you need a number.",
    ),
    _mcq(
        "nodejs", "node-runtime", "intermediate",
        "Two files both call `require('./db')`. How many times does the code in `db.js` run?",
        "Once, and both files get the same exported object",
        (
            "Twice, and each file gets its own exported object",
            "Twice, but the second result replaces the first one",
            "Never, until one of the files calls a function in it",
        ),
        "Node caches modules after the first load, which is why a module can share one connection pool.",
    ),
    _typed(
        "nodejs", "node-runtime", "advanced",
        "`stream.write(chunk)` returns `false`. Which event should you wait for before writing more?",
        "drain", ["'drain'", "\"drain\"", "the drain event", "drain event"],
        "`false` means the buffer is full. `drain` fires when it is safe to continue, which keeps memory use under control.",
    ),
    # --- Express ---
    _mcq(
        "express", "express-middleware", "beginner",
        "What does `app.use(express.json())` do?",
        "Parses JSON request bodies and puts the result in `req.body`",
        (
            "Turns every response into JSON, whatever the route handler sends",
            "Rejects any request whose `Accept` header is not for JSON",
            "Loads the app's settings from a JSON file when it starts up",
        ),
        "Without a body parser, `req.body` is not filled in.",
    ),
    _mcq(
        "express", "express-routing", "intermediate",
        "`app.get('/users/:id')` is registered before `app.get('/users/me')`, and it sends a response. What handles `GET /users/me`?",
        "The first route, with `req.params.id` set to `'me'`",
        (
            "The second route, because exact paths are always preferred",
            "Both of the routes, one after the other in that same order",
            "Neither of them; Express stops with a duplicate route error",
        ),
        "Express uses the first route that matches, so register specific paths before ones with parameters.",
    ),
    _mcq(
        "express", "express-routing", "advanced",
        "An error-handling middleware is registered before the routes. A route then calls `next(err)`. What happens?",
        "The handler is skipped, because Express only looks further down the stack",
        (
            "The handler runs, because Express searches the whole stack for error handlers",
            "The handler runs twice: once before the route and again after the error",
            "The app stops at startup, because error handlers must be registered last",
        ),
        "Middleware runs in registration order, so error handlers belong after the routes they cover.",
    ),
    # --- Event loop ---
    _mcq(
        "node-event-loop", "event-loop-phases", "beginner",
        "What does `setTimeout(fn, 100)` promise about when `fn` runs?",
        "No sooner than about 100 ms, and possibly later",
        (
            "After exactly 100 ms, even when other code is busy",
            "Within 100 ms, and as early as the loop has time",
            "After 100 ms, on a separate thread made for timers",
        ),
        "The delay is a minimum. If the main thread is busy, the callback has to wait.",
    ),
    _typed(
        "node-event-loop", "libuv-concurrency", "intermediate",
        "How many threads does Node's libuv thread pool have by default?",
        "4", ["four", "4 threads", "four threads"],
        "The default is 4, and `UV_THREADPOOL_SIZE` changes it. File system work, `dns.lookup` and some crypto functions share the pool.",
    ),
    _mcq(
        "node-event-loop", "event-loop-phases", "advanced",
        "A CommonJS script runs `setTimeout(A, 0)`, `Promise.resolve().then(B)` and `process.nextTick(C)` in that order. In what order do the callbacks run?",
        "C, B, A",
        ("A, B, C", "B, C, A", "B, A, C"),
        "When the script ends, Node empties the `nextTick` queue, then the promise microtasks, and only then moves on to timers.",
    ),
    # --- Java ---
    _mcq(
        "java", "java-concurrency", "beginner",
        "What does `new String(\"hi\") == new String(\"hi\")` give in Java, and why?",
        "false, because `==` compares references, not contents",
        (
            "true, because `==` compares the contents of the strings",
            "true, because Java keeps only one copy of each string",
            "false, because the strings are compared before creation",
        ),
        "Each `new` creates a separate object. Use `equals()` to compare the text.",
    ),
    _mcq(
        "java", "java-collections", "intermediate",
        "What does the statement `names.stream().filter(n -> { System.out.println(n); return true; });` print?",
        "Nothing, because the stream has no terminal operation",
        (
            "Every name, because `filter` visits each element at once",
            "Only the first name, because `filter` stops at a match",
            "The names in random order, because streams are parallel",
        ),
        "Intermediate operations such as `filter` are lazy. They run only when a terminal operation such as `toList()` is called.",
    ),
    _mcq(
        "java", "java-concurrency", "advanced",
        "Two threads each run `count++` 1,000 times on a `volatile int count`. Why can the result be below 2,000?",
        "`count++` is a read, an add and a write, and `volatile` does not make them one step",
        (
            "`volatile` lets each thread keep its own copy, so one thread's total is always lost",
            "`volatile` stops the second thread from writing until the first has finished",
            "`volatile` values are only 16 bits long, so the count wraps around too early",
        ),
        "Both threads can read the same value before either writes. Use `AtomicInteger` or a lock.",
    ),
    # --- Spring Boot ---
    _typed(
        "spring-boot", "spring-ioc", "beginner",
        "What is the default scope of a Spring bean?",
        "singleton", ["singleton scope", "@Scope(\"singleton\")"],
        "The container creates one instance and shares it everywhere the bean is injected.",
    ),
    _mcq(
        "spring-boot", "spring-web", "intermediate",
        "A DTO has `@NotBlank` on `name`. The controller parameter has `@RequestBody` but no `@Valid` or `@Validated`. What happens when `name` is blank?",
        "The request is accepted, because the constraints are not checked",
        (
            "The request is rejected with 400, because constraints always run",
            "The request is rejected with 500, because `@Valid` is missing",
            "The request is accepted, but `name` is changed to null for you",
        ),
        "Constraint annotations on a body are checked only when validation is requested, usually with `@Valid`.",
    ),
    _mcq(
        "spring-boot", "spring-ioc", "advanced",
        "A default-scoped `@Service` stores the current request's user in an instance field. What is wrong?",
        "All requests share the service, so one user can see another's data",
        (
            "Spring resets the fields after each call, so the user is always null",
            "Spring makes a service for each request, so memory use keeps growing",
            "Fields in a service must be static, so the application will not start",
        ),
        "Beans are singletons used by many threads at once. Pass request data as parameters instead.",
    ),
    # --- JPA and Hibernate ---
    _typed(
        "jpa-hibernate", "jpa-entities", "beginner",
        "What is the default fetch type of a `@OneToMany` relationship in JPA?",
        "LAZY", ["FetchType.LAZY", "lazy loading", "lazy fetch"],
        "Collections load when first used. `@ManyToOne` and `@OneToOne` are EAGER by default.",
    ),
    _mcq(
        "jpa-hibernate", "jpa-entities", "intermediate",
        "What usually causes a `LazyInitializationException`?",
        "Using a lazy association after the persistence context has closed",
        (
            "Using a lazy association more than once inside the same transaction",
            "Marking an association as EAGER when the related table is empty",
            "Saving an entity whose id has not been generated by the database",
        ),
        "Hibernate can no longer load the data. Fetch what you need inside the transaction, for example with a fetch join.",
    ),
    _mcq(
        "jpa-hibernate", "jpa-transactions", "advanced",
        "With Spring's default proxies, a non-transactional method calls `this.save()`, and `save()` in the same class is `@Transactional`. What happens?",
        "No transaction starts, because the call does not go through the proxy",
        (
            "A transaction starts, because the annotation is read on every call",
            "Two transactions start, one for each of the methods in the class",
            "The application does not start, because such calls are not allowed",
        ),
        "Spring adds the transaction in a proxy around the bean. A call through `this` goes straight to the object.",
    ),
    # --- Data structures and algorithms ---
    _typed(
        "dsa", "dsa-structures", "beginner",
        "Which data structure removes the most recently added item first?",
        "stack", ["a stack", "stacks", "LIFO stack"],
        "A stack is last in, first out. A queue is first in, first out.",
    ),
    _mcq(
        "dsa", "dsa-algorithms", "beginner",
        "What must be true of a list before you can use binary search on it?",
        "It must be sorted by the value you search for",
        (
            "It must contain an even number of elements in total",
            "It must not contain the same value twice",
            "It must contain only positive whole numbers",
        ),
        "Each step discards half of the list, which is only safe when the order is known.",
    ),
    _mcq(
        "dsa", "dsa-algorithms", "intermediate",
        "Which algorithm finds the path with the fewest edges in an unweighted graph?",
        "Breadth-first search",
        ("Depth-first search", "Topological sort", "Binary search"),
        "Breadth-first search visits nodes in order of distance from the start, so it first reaches each node by a shortest path.",
    ),
    _mcq(
        "dsa", "dsa-structures", "intermediate",
        "What is the worst-case time to look up a key in a hash table that uses linked lists for collisions, and when does it happen?",
        "O(n), when all the keys fall into the same bucket",
        (
            "O(1), since the hash always points to the exact key",
            "O(log n), when the keys were inserted in sorted order",
            "O(n log n), when the table has to grow during lookup",
        ),
        "Lookups are O(1) on average, but a bucket holding every key must be searched one by one.",
    ),
    _mcq(
        "dsa", "dsa-structures", "advanced",
        "What is the time complexity of `for i in range(n): j = n; while j > 0: j //= 2`, with the `while` inside the `for`?",
        "O(n log n)",
        ("O(n)", "O(n²)", "O(log n)"),
        "The inner loop halves `j` each time, so it takes about log n steps, and it runs n times.",
    ),
    _mcq(
        "dsa", "dsa-algorithms", "advanced",
        "You need the k largest values from a stream of n numbers, where k is small and n is huge. Which approach uses O(k) memory?",
        "Keep a min-heap of size k and replace its smallest value when a larger one arrives",
        (
            "Keep a max-heap of every value seen and remove the largest from it k times over",
            "Store all the values in a list, sort it once at the end and take the last k",
            "Store all the values in a hash set and look for the maximum in it k times over",
        ),
        "The smallest of the current top k is always at the root, so each number costs at most O(log k).",
    ),
    # --- Git ---
    _mcq(
        "git", "git-history", "beginner",
        "What does `git add app.py` do?",
        "Stages the file's current content for the next commit",
        (
            "Saves the file's current content as a new local commit",
            "Uploads the file's current content to the remote",
            "Creates an empty file called `app.py` in the repo",
        ),
        "Only staged content is included in `git commit`.",
    ),
    _mcq(
        "git", "git-teamwork", "beginner",
        "What is the difference between `git fetch` and `git pull`?",
        "`fetch` only downloads new commits; `pull` also brings them into your branch",
        (
            "`fetch` brings new commits into your branch; `pull` only downloads them",
            "`fetch` downloads one file; `pull` downloads the whole of the repository",
            "`fetch` is for public repositories; `pull` is for the private ones only",
        ),
        "After a fetch you can look at the changes before merging them.",
    ),
    _mcq(
        "git", "git-teamwork", "intermediate",
        "A bad commit is already on the shared `main` branch. How do you undo it without rewriting history?",
        "`git revert <commit>`, which adds a commit with the opposite changes",
        (
            "`git reset --hard <commit>~1`, followed by a forced push to `main`",
            "`git commit --amend`, which edits the bad commit where it already is",
            "`git stash`, which hides the bad commit from everyone on the branch",
        ),
        "Reverting keeps the existing commits, so nobody else's copy of the branch breaks.",
    ),
    _mcq(
        "git", "git-history", "intermediate",
        "Why should you avoid rebasing commits that others have already based work on?",
        "Rebasing creates new commits with new ids, so their history no longer matches",
        (
            "Rebasing deletes the remote branch, so nobody else is able to push to it",
            "Rebasing joins all commits into one, so the individual messages are lost",
            "Rebasing locks the branch, so others must wait until you finish with it",
        ),
        "Their copies still contain the old commits, which leads to duplicates and confusing conflicts.",
    ),
    _typed(
        "git", "git-history", "advanced",
        "After `git reset --hard HEAD~1`, which Git command lists where HEAD has been, so that you can find the lost commit?",
        "git reflog", ["reflog", "git reflog show"],
        "The commit still exists for a while. Find its id in the reflog and create a branch there.",
    ),
    _mcq(
        "git", "git-teamwork", "advanced",
        "An API key was pushed to a public repository, then removed in the next commit. What must you do first?",
        "Revoke the key, because it is still in the history and may be copied",
        (
            "Nothing more, because the newest commit no longer contains the key",
            "Add the file to `.gitignore`, which also removes it from the history",
            "Make the repository private, which cancels any copies made earlier",
        ),
        "Old commits remain readable, so treat the key as stolen. Cleaning the history can come afterwards.",
    ),
    # --- Docker ---
    _mcq(
        "docker", "docker-images", "beginner",
        "How are a Docker image and a container related?",
        "A container is a running or stopped instance created from an image",
        (
            "An image is a running or stopped instance created from a container",
            "A container is a compressed image that is ready to be downloaded",
            "They are the same thing, seen before and after it is uploaded",
        ),
        "One read-only image can be used to start many containers.",
    ),
    _mcq(
        "docker", "docker-running", "beginner",
        "What does `-p 8080:80` mean in `docker run -p 8080:80 web`?",
        "Port 8080 on the host goes to port 80 in the container",
        (
            "Port 80 on the host goes to port 8080 in the container",
            "The container may use any port between 80 and 8080",
            "The container runs 80 copies, starting at port 8080",
        ),
        "The order is host first, then container.",
    ),
    _mcq(
        "docker", "docker-images", "intermediate",
        "Why do Dockerfiles often copy `requirements.txt` and install packages before copying the rest of the code?",
        "So the install step stays cached when only the code changes",
        (
            "So the packages can be shared with the host machine's Python",
            "So the code cannot be read by anyone who has the image",
            "So the packages are installed again on every single build",
        ),
        "A changed layer invalidates every layer after it. Putting things that rarely change first keeps builds fast.",
    ),
    _typed(
        "docker", "docker-running", "intermediate",
        "A Compose file defines the services `api` and `db` on the default network. Which host name should `api` use to reach the database?",
        "db", ["'db'", "\"db\""],
        "Compose lets services find each other by service name. `localhost` would mean the `api` container itself.",
    ),
    _mcq(
        "docker", "docker-images", "advanced",
        "What is the main benefit of a multi-stage Docker build?",
        "Build tools are left behind, so the final image is smaller and has less to attack",
        (
            "Each stage runs in its own container, so the app can use several CPU cores",
            "Every stage is included in the final image, so that problems are easier to find",
            "The image is built on several machines, so it works on any operating system",
        ),
        "The last stage copies only the finished files from earlier stages.",
    ),
    _mcq(
        "docker", "docker-running", "advanced",
        "PostgreSQL runs in a container whose data directory is in the container's own writable layer, with no volume. When is the data lost?",
        "When the container is removed, but not when it is only stopped",
        (
            "As soon as the container is stopped, even if it starts again",
            "Only when the image that the container came from is updated",
            "Never, because Docker keeps all container data on the host",
        ),
        "The writable layer belongs to the container and is deleted with it. A volume has its own lifetime.",
    ),
    # --- CI/CD ---
    _mcq(
        "ci-cd", "ci-pipelines", "beginner",
        "What is the main purpose of continuous integration?",
        "To build and test every change soon after it is pushed",
        (
            "To write the release notes after each version is out",
            "To let developers work for months without merging code",
            "To replace code review with a fully automatic approval",
        ),
        "Frequent, automatically tested merges show problems while they are still small.",
    ),
    _mcq(
        "ci-cd", "cd-releases", "beginner",
        "How does continuous delivery differ from continuous deployment?",
        "Delivery keeps changes ready and a person releases them; deployment releases them automatically",
        (
            "Delivery releases changes automatically; deployment waits for a person to release them",
            "Delivery is for mobile apps that need a store review; deployment is only for websites",
            "Delivery runs the tests on every change; deployment skips them so that releases are fast",
        ),
        "Both depend on automated checks. The difference is the final step to production.",
    ),
    _mcq(
        "ci-cd", "ci-pipelines", "intermediate",
        "Where should a pipeline's production database password be kept?",
        "In the CI system's secret store, given to the job when it runs",
        (
            "In the pipeline file, so that every change to it can be reviewed",
            "In the Docker image, so the app always has it when it starts",
            "In the build log, so the team can find it when a job fails",
        ),
        "Anything in the repository, image or log can be read by people who should not have it.",
    ),
    _mcq(
        "ci-cd", "cd-releases", "intermediate",
        "How does a blue-green deployment allow a fast rollback?",
        "The old version keeps running, so traffic can be switched back to it",
        (
            "The old version is rebuilt from its source whenever an error is found",
            "The new version is tested for so long that it never needs rollback",
            "The new version replaces servers one by one, each with a backup",
        ),
        "Two full environments exist side by side, and only one receives live traffic.",
    ),
    _mcq(
        "ci-cd", "cd-releases", "advanced",
        "Why build an artifact once and promote that same artifact from staging to production?",
        "So what runs in production is exactly what was tested",
        (
            "So staging and production can share a single database",
            "So the tests in staging can be skipped when time is short",
            "So production can be given newer packages than staging",
        ),
        "A second build can pick up different dependencies or tools. Only the configuration should differ.",
    ),
    _mcq(
        "ci-cd", "cd-releases", "advanced",
        "During a rolling deployment, a migration renames a column that the old version still uses. What is the problem, and the usual fix?",
        "Old instances break; add the new column first and drop the old one in a later release",
        (
            "New instances break; run the migration again after every instance has been replaced",
            "Nothing breaks; the database keeps the old name working until all instances restart",
            "Both versions break; stop using migrations and change the columns by hand instead",
        ),
        "Both versions run at the same time, so each schema change must work with both. This is often called expand and contract.",
    ),
    # --- Message queues ---
    _mcq(
        "message-queues", "mq-delivery", "beginner",
        "What does putting a message queue between two services achieve?",
        "The sender can carry on even if the receiver is slow or down",
        (
            "The receiver replies much faster than it would to a direct call",
            "The two services can share the same memory and variables",
            "The messages can never be lost, delayed or sent two times",
        ),
        "The queue holds the messages until the receiver is ready. Delivery guarantees still depend on how it is set up.",
    ),
    _mcq(
        "message-queues", "mq-delivery", "beginner",
        "When should a consumer acknowledge a message that must not be lost?",
        "After it has finished processing the message",
        (
            "As soon as it receives it, before doing any work",
            "Before it connects to the message broker",
            "Never, since the broker deletes it anyway",
        ),
        "If the consumer crashes before acknowledging, the broker can deliver the message again.",
    ),
    _mcq(
        "message-queues", "mq-reliability", "intermediate",
        "A queue promises at-least-once delivery. What must the consumer be able to handle?",
        "The same message arriving more than once",
        (
            "Some of the messages never arriving at all",
            "Messages arriving before they are sent",
            "Only one message arriving in each day",
        ),
        "Make processing idempotent, for example by recording the ids of messages already handled.",
    ),
    _typed(
        "message-queues", "mq-reliability", "intermediate",
        "What is the usual name for the separate queue that holds messages which failed processing too many times?",
        "dead-letter queue",
        ["dead letter queue", "dlq", "dead-letter", "dead letter", "dead-letter queue (dlq)"],
        "It keeps bad messages from blocking the main queue, and lets people inspect them.",
    ),
    _mcq(
        "message-queues", "mq-reliability", "advanced",
        "A Kafka topic has several partitions. How do you keep all the events of one order in sequence?",
        "Use the order id as the message key, so they go to one partition",
        (
            "Add more consumers, so that all of the partitions are read at once",
            "Nothing is needed, because Kafka keeps order across a whole topic",
            "Send each event to every partition, so that all of them have a copy",
        ),
        "Kafka guarantees order only within a partition, and messages with the same key go to the same partition.",
    ),
    _typed(
        "message-queues", "mq-delivery", "advanced",
        "A Kafka topic has 4 partitions, and one consumer group with 6 consumers reads it. How many of the consumers receive nothing?",
        "2", ["two", "2 consumers", "two consumers"],
        "Within a group, each partition is read by only one consumer, so two are left without a partition.",
    ),
]
