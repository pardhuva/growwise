# Audit of the 93 added questions

These questions were written with AI help on 2026-12-16 and are in `backend/app/db/question_bank.py`. This file is generated from that bank. **No person has reviewed them yet.**

| Evidence for the answer | Questions | Numbers |
|---|---|---|
| ✅ Run as code | 48 | 4, 5, 6, 10, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 37, 38, 39, 40, 41, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 54, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75 |
| 📄 Found in documentation | 42 | 1, 2, 3, 7, 8, 11, 13, 14, 15, 16, 17, 18, 36, 42, 53, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93 |
| ❓ Not verified | 3 | 9, 12, 76 |

**What each one means**

- **Run as code:** a script performed the situation and got the keyed answer. The strongest evidence.
- **Found in documentation:** the linked page contains a statement that supports the answer. A script matched it and the AI judged that it fits, so it is worth reading the page.
- **Not verified:** the answer rests on the AI's general knowledge only.

**What was not checked:** the evidence covers the *right* answer. Whether every wrong option is clearly wrong, and whether the difficulty is fair, was judged only by the AI that wrote them.

**How to review:** start with the unverified ones, then the documentation ones. For each, ask: is the marked answer right, could any other option also be right, and is the wording clear? Note the numbers you want changed. Letters are not shown, because options are shuffled for each student.

`[x]` marks the keyed answer.

## http-rest-apis

### 1. Which HTTP status code is normally used when a DELETE succeeds and the response has no body?

*beginner, http-methods-status* · 📄 Found in documentation: <https://www.rfc-editor.org/rfc/rfc9110.html>

**Answer:** 204

**Also accepted:** `204 No Content`, `No Content`

**Explanation shown:** 204 No Content means the request succeeded and there is nothing to return.

### 2. Two clients load the same resource, then both send a PUT. How can the server reject the second, outdated update?

*intermediate, rest-design* · 📄 Found in documentation: <https://www.rfc-editor.org/rfc/rfc9110.html>

- [ ] Require a `Cache-Control: no-store` header on both of the requests
- [x] Require an `If-Match` header holding the ETag the client last read
- [ ] Return 201 for the first update and 200 for every one after it
- [ ] Accept only PATCH, because it can never overwrite newer data

**Explanation shown:** The ETag changes after the first update, so the second `If-Match` no longer matches and the server returns 412 Precondition Failed.

### 3. A POST that charges a card times out, so the client cannot tell whether it worked. What makes a retry safe?

*advanced, rest-design* · 📄 Found in documentation: <https://docs.stripe.com/api/idempotent_requests>

- [ ] Waiting for longer than the server's own timeout before sending the same request
- [ ] Retrying with a different request id, so the server treats it as new
- [ ] Changing the method to GET, since GET requests can always be repeated
- [x] Sending the same idempotency key, which the server remembers with the result

**Explanation shown:** The server recognises the repeated key and returns the stored result instead of charging again.

## database-fundamentals

### 4. `customers LEFT JOIN orders` is used to list customers. What happens to a customer who has no orders?

*beginner, sql-indexing* · ✅ Run as code

- [ ] They are left out of the result, as there is nothing to join
- [ ] They appear once, with 0 in the order columns
- [ ] The query fails because the join has no match
- [x] They appear once, with NULL in the order columns

**Explanation shown:** A left join keeps every row from the left table and fills the missing right side with NULL.

### 5. Some rows have no manager. What does `SELECT * FROM employees WHERE manager_id = NULL` return?

*intermediate, sql-indexing* · ✅ Run as code

- [ ] Every row where `manager_id` has not been set to a value
- [x] No rows, because comparing with NULL is never true
- [ ] Every row, because NULL matches any value at all
- [ ] An error, because NULL cannot be used in WHERE

**Explanation shown:** `= NULL` gives unknown, not true. Use `IS NULL` to find missing values.

### 6. At Read Committed, two transactions each read a balance of 100, subtract 10 in application code, then write 90. Which change prevents the lost update?

*advanced, transactions-acid* · ✅ Run as code

- [x] Run `UPDATE accounts SET balance = balance - 10` instead
- [ ] Add an index on `balance`, so that both writes are faster
- [ ] Commit each read separately before writing the new value
- [ ] Select the balance twice and write the second value read

**Explanation shown:** The database locks the row and applies each subtraction to the latest value, giving 80. `SELECT ... FOR UPDATE` before reading would also work.

## auth-and-security

### 7. What is the difference between authentication and authorization?

*beginner, jwt-bearer* · 📄 Found in documentation: <https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html>

- [x] Authentication confirms who you are; authorization decides what you may do
- [ ] Authentication decides what you may do; authorization confirms who you are
- [ ] Authentication is for people; authorization is only for other services
- [ ] Authentication happens on every request; authorization only at login

**Explanation shown:** An API first identifies the caller, then checks whether that caller is allowed to perform the action.

### 8. What does a unique random salt for each password protect against?

*intermediate, password-hashing* · 📄 Found in documentation: <https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html>

- [ ] Guessing a weak password by trying it on the normal login form
- [ ] Reading the password while it travels over the network
- [x] Using one precomputed table of hashes against every account
- [ ] Stealing the session token after the user has logged in

**Explanation shown:** With unique salts, equal passwords have different hashes, so each one must be attacked separately.

### 9. An API checks only a JWT's signature and expiry. A user's access token is stolen. What is the main problem, and a common way to limit it?

*advanced, jwt-bearer* · ❓ Not verified

- [x] It works until it expires, so keep it short-lived and use revocable refresh tokens
- [ ] It works until the user logs out, so ask people to log out after each session
- [ ] It works only from the victim's IP address, so block that address for a while
- [ ] It stops working once copied, so the only problem is a confusing error message

**Explanation shown:** Nothing is looked up on the server, so a signed token cannot be withdrawn. Short lifetimes and a revocable refresh token, or a denylist, limit the damage.

## caching

### 10. A cache receives 1,000 lookups and answers 850 of them. What is its hit ratio, as a percentage?

*beginner, cache-patterns* · ✅ Run as code

**Answer:** 85

**Also accepted:** `85%`, `85 %`, `85 percent`

**Explanation shown:** Hit ratio is hits divided by all lookups: 850 / 1,000 = 85%.

### 11. With cache-aside, what is the usual step after updating a record in the database?

*intermediate, cache-invalidation* · 📄 Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/patterns/cache-aside>

- [ ] Extend the entry's TTL, so that the cached value lasts longer
- [ ] Do nothing, since the cache notices database changes itself
- [x] Delete the cached entry, so the next read loads the new value
- [ ] Restart the cache, so that every entry is loaded again at once

**Explanation shown:** Deleting is simple and safe: the next miss reads the current record and caches it.

### 12. Why add a small random amount to the TTL of many entries that are cached at the same moment?

*advanced, cache-patterns* · ❓ Not verified

- [ ] So attackers cannot predict which of the keys are in the cache
- [x] So they do not all expire together and flood the database
- [ ] So the cache uses less memory for each entry it stores
- [ ] So every reader is certain to see the most recent value

**Explanation shown:** Jitter spreads the expiry times, so the reloads are spread out too.

## system-design

### 13. Why does a load balancer run health checks against each API instance?

*beginner, traffic-control* · 📄 Found in documentation: <https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html>

- [ ] To measure how fast each user's connection happens to be
- [ ] To restart the database whenever an instance is slow
- [x] To stop sending requests to instances that are failing
- [ ] To encrypt the traffic between the separate instances

**Explanation shown:** An instance that fails its checks is taken out of rotation until it recovers.

### 14. Why should retries use exponential backoff with jitter rather than a fixed one-second delay?

*intermediate, async-queues* · 📄 Found in documentation: <https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/>

- [ ] It guarantees that the request will succeed on the second or third retry
- [x] It gives a struggling service room to recover and spreads the retries out
- [ ] It keeps the requests in the order in which the users originally sent them
- [ ] It avoids the need to set any limit on how many retries a client can make

**Explanation shown:** Growing delays reduce the load, and jitter stops many clients from retrying at the same instant. A retry limit is still needed.

### 15. What does a circuit breaker do while it is open?

*advanced, async-queues* · 📄 Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker>

- [ ] Queues every call until the unhealthy dependency is available again
- [ ] Sends each call twice, to make a successful reply more likely
- [x] Fails calls at once without contacting the unhealthy dependency
- [ ] Lets all calls through, but writes a log entry for each failure

**Explanation shown:** Failing fast frees resources and gives the dependency time to recover. After a pause, a few trial calls decide whether to close the circuit.

## scalability

### 16. Which of these is horizontal scaling?

*beginner, horizontal-scaling* · 📄 Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/best-practices/auto-scaling>

- [ ] Moving the API to a server with four times the RAM
- [x] Running the API on four servers instead of one
- [ ] Rewriting the API's slowest endpoint to use less CPU
- [ ] Giving the API's database a disk four times as large

**Explanation shown:** Horizontal scaling adds machines. Making one machine bigger is vertical scaling.

### 17. PostgreSQL allows 100 connections. You run 20 API instances, each with a pool of up to 20 connections. What is the risk under load?

*intermediate, db-scaling* · 📄 Found in documentation: <https://www.postgresql.org/docs/current/runtime-config-connection.html>

- [ ] Only 20 connections are used, so the database sits idle
- [ ] PostgreSQL raises its own limit and runs out of disk space
- [ ] The pools share connections, so responses can get mixed up
- [x] Up to 400 connections are wanted, so some are refused

**Explanation shown:** Pool sizes add up across instances. Use smaller pools or a shared pooler such as PgBouncer.

### 18. An events table is sharded by creation date, one month per shard. Why might this scale writes poorly?

*advanced, db-scaling* · 📄 Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/patterns/sharding>

- [ ] Each new event has to be copied to every shard before it is accepted
- [x] All new events go to the current month's shard, so it becomes a hot spot
- [ ] Dates cannot be compared, so each write must scan all of the shards first
- [ ] Old shards are locked whenever a new month begins, so writes must wait

**Explanation shown:** The shard key should spread writes. A key such as a hashed user id does this, at the cost of slower date-range queries.

## python

### 19. After running `a = [1, 2]; b = a; b.append(3)`, what is the value of `a`?

*beginner, python-core* · ✅ Run as code

- [ ] `[1, 2]`
- [ ] `[3]`
- [x] `[1, 2, 3]`
- [ ] `[1, 2, [3]]`

**Explanation shown:** `b = a` does not copy the list. Both names refer to the same object, so a change made through `b` is visible through `a`.

### 20. Given `gen = (n * n for n in range(3))`, what are the results of calling `list(gen)` twice in a row?

*intermediate, python-core* · ✅ Run as code

- [ ] `[0, 1, 4]` both times
- [ ] `[0, 1, 4]`, then a `StopIteration` error
- [x] `[0, 1, 4]`, then `[]`
- [ ] `[1, 4, 9]`, then `[]`

**Explanation shown:** A generator can be consumed only once. The first call uses up every value, so the second finds nothing left and returns an empty list.

### 21. Given `t = ([1],)`, what happens when you run `t[0] += [2]`?

*advanced, python-core* · ✅ Run as code

- [ ] It succeeds, and `t[0]` is `[1, 2]`
- [ ] It raises `TypeError`, and `t[0]` is still `[1]` afterwards
- [ ] It succeeds, and `t` becomes a new tuple
- [x] It raises `TypeError`, but `t[0]` is now `[1, 2]`

**Explanation shown:** `+=` first extends the list in place, then tries to assign the result back to `t[0]`. Tuples do not allow item assignment, so it raises `TypeError` after the list has already changed.

### 22. When does the `finally` block of a `try` statement run?

*beginner, python-oop* · ✅ Run as code

- [ ] Only when no exception is raised
- [ ] Only when an `except` block in the same statement handles an exception
- [ ] Only when an exception is not handled
- [x] Whether or not an exception is raised, even if `try` returns

**Explanation shown:** `finally` runs on the way out of the `try` statement in every case, including a `return`, which makes it suitable for cleanup.

### 23. Which decorator from the `functools` module is applied to a decorator's inner function so that it keeps the original function's name and docstring?

*intermediate, python-oop* · ✅ Run as code

**Answer:** wraps

**Also accepted:** `functools.wraps`, `@wraps`, `@functools.wraps`, `wraps(func)`, `@wraps(func)`, `@functools.wraps(func)`

**Explanation shown:** `functools.wraps` copies metadata such as `__name__` and `__doc__` from the original function. Without it, the decorated function reports the inner function's details.

### 24. A decorator `def memo(fn):` creates `cache = {}` before defining the inner function that uses it. If `memo` decorates two different functions, how many cache dictionaries are there?

*advanced, python-oop* · ✅ Run as code

- [x] Two, one for each decorated function
- [ ] One, shared by both of the functions
- [ ] One new dictionary for every call
- [ ] One per argument value

**Explanation shown:** The body of `memo` runs once each time it decorates a function. Each run creates its own `cache`, which that inner function keeps in its closure between calls.

## fastapi

### 25. Which HTTP status code does FastAPI return by default when a request body fails validation?

*beginner, fastapi-validation* · ✅ Run as code

**Answer:** 422

**Also accepted:** `422 Unprocessable Entity`, `422 Unprocessable Content`, `HTTP 422`

**Explanation shown:** FastAPI raises `RequestValidationError` and responds with 422, including details of each invalid field.

### 26. A route declares `response_model=UserOut`, which has only `id` and `name`. The handler returns a dict that also contains `password_hash`. What does the client receive?

*intermediate, fastapi-validation* · ✅ Run as code

- [ ] All three fields
- [ ] A server error, because of the extra field
- [x] Only `id` and `name`
- [ ] All three fields, with `password_hash` set to null

**Explanation shown:** FastAPI filters the returned data through `response_model`, so undeclared fields are removed. This helps stop internal data from leaking.

### 27. In a PATCH endpoint, every field of the Pydantic model `data` defaults to `None`. Which call returns only the fields the client sent, keeping any explicitly sent as null?

*advanced, fastapi-validation* · ✅ Run as code

- [ ] `data.model_dump(exclude_none=True)`
- [ ] `data.model_dump(exclude_defaults=True)`
- [x] `data.model_dump(exclude_unset=True)`
- [ ] `data.model_dump()`

**Explanation shown:** `exclude_unset` drops only the fields missing from the request. `exclude_none` and `exclude_defaults` would also drop a null the client sent on purpose to clear a value.

### 28. A router is created with `APIRouter(prefix="/users")` and has a route `@router.get("/{user_id}")`. It is added with `app.include_router(router, prefix="/api")`. What is the route's full path?

*beginner, fastapi-di* · ✅ Run as code

- [ ] `/users/{user_id}`
- [ ] `/api/{user_id}`
- [ ] `/users/api/{user_id}`
- [x] `/api/users/{user_id}`

**Explanation shown:** The prefix given to `include_router` comes first, then the router's own prefix, then the route's path.

### 29. `GET /users/{user_id}`, with `user_id: int`, is declared before `GET /users/me`. What happens to a request for `/users/me`?

*intermediate, fastapi-di* · ✅ Run as code

- [x] It fails validation, because `me` is not an integer
- [ ] It reaches the `/users/me` route, because exact paths win
- [ ] It reaches both routes in order
- [ ] It returns 404, because the paths conflict

**Explanation shown:** Routes are matched in the order they are declared, so the first one captures `me` as `user_id`. Declare fixed paths before parameterised ones.

### 30. During one request, two different dependencies both declare `Depends(get_settings)`. With the default options, how many times does `get_settings` run?

*advanced, fastapi-di* · ✅ Run as code

- [x] Once, and the result is reused within that request
- [ ] Twice, once for each dependency
- [ ] Once, and the result is reused for the life of the application
- [ ] Three times, including the route itself

**Explanation shown:** FastAPI caches each dependency's result for the length of a single request. Use `Depends(get_settings, use_cache=False)` to run it every time.

## sqlalchemy

### 31. What is the difference between `session.flush()` and `session.commit()`?

*beginner, sqlalchemy-models* · ✅ Run as code

- [ ] `flush` makes the changes permanent; `commit` only checks them for mistakes
- [ ] `flush` throws away pending changes; `commit` writes them to the database
- [x] `flush` sends the SQL but leaves the transaction open; `commit` makes it permanent
- [ ] There is no difference; `flush` is simply the older name for `commit`

**Explanation shown:** After a flush you can read generated ids, but a rollback still undoes everything.

### 32. With default settings, you call `session.commit()` and then read `user.name`. What happens?

*intermediate, sqlalchemy-models* · ✅ Run as code

- [ ] SQLAlchemy returns the old value from memory
- [x] SQLAlchemy runs a SELECT to reload the user
- [ ] SQLAlchemy raises `DetachedInstanceError`
- [ ] SQLAlchemy returns None until you query again

**Explanation shown:** `expire_on_commit` is True by default, so attributes are reloaded when next used.

### 33. A query uses `joinedload` for two separate one-to-many collections, with 50 and 40 rows for one parent. What is the problem?

*advanced, sqlalchemy-perf* · ✅ Run as code

- [ ] The joins conflict, so SQLAlchemy loads only the first of the collections
- [ ] Each collection is loaded lazily, so 90 further queries are sent for it
- [ ] The parent is returned 90 times, so the session saves it 90 times over
- [x] The joins multiply, so the database returns 2,000 rows for that parent

**Explanation shown:** Joining both collections pairs every row of one with every row of the other. `selectinload` avoids this with one extra query per collection.

## python-async

### 34. `fetch` is defined with `async def`. What does calling `fetch()` without `await` do?

*beginner, asyncio-basics* · ✅ Run as code

- [ ] It runs the body at once, exactly like a normal function
- [x] It returns a coroutine object, and the body does not run
- [ ] It runs the body in a new thread and returns None
- [ ] It raises a SyntaxError, because `await` is required

**Explanation shown:** A coroutine runs only when awaited or scheduled as a task. Python warns that it was never awaited.

### 35. About how many seconds does `await asyncio.gather(asyncio.sleep(1), asyncio.sleep(1), asyncio.sleep(1))` take?

*intermediate, asyncio-basics* · ✅ Run as code

**Answer:** 1

**Also accepted:** `1 second`, `1s`, `one`, `one second`, `1.0`

**Explanation shown:** The three sleeps run concurrently, so the total is the longest one, not the sum.

### 36. Why do the Python docs advise keeping a reference to the result of `asyncio.create_task(job())`?

*advanced, async-pitfalls* · 📄 Found in documentation: <https://docs.python.org/3/library/asyncio-task.html>

- [x] The event loop holds only a weak reference, so the task can be garbage-collected
- [ ] The event loop starts the task only after the variable has been read at least once
- [ ] The task blocks the event loop until its result is assigned to a variable
- [ ] The task is run a second time if nothing has stored its result by the end

**Explanation shown:** Without a strong reference, a task may disappear before it finishes. Store tasks in a set, or use `asyncio.TaskGroup`.

## django-drf

### 37. Which serializer method must you call before reading `serializer.validated_data` in Django REST Framework?

*beginner, drf-serializers* · ✅ Run as code

**Answer:** is_valid

**Also accepted:** `is_valid()`, `serializer.is_valid()`, `serializer.is_valid`, `.is_valid()`

**Explanation shown:** `validated_data` is available only after `is_valid()` has run the validation.

### 38. What does registering a `ModelViewSet` with a DRF router give you?

*intermediate, drf-serializers* · ✅ Run as code

- [ ] URLs for listing and retrieving only; writes need extra views
- [x] URLs for listing, creating, retrieving, updating and deleting
- [ ] Admin pages for the model, available to staff accounts only
- [ ] Database tables for the model, without writing a migration

**Explanation shown:** `ModelViewSet` includes all the standard actions, and the router creates their URL patterns.

### 39. In what order does Django run the classes in the `MIDDLEWARE` setting?

*advanced, drf-permissions* · ✅ Run as code

- [ ] Top to bottom for the request, then top to bottom for the response
- [ ] Bottom to top for the request, then top to bottom for the response
- [x] Top to bottom for the request, then bottom to top for the response
- [ ] In alphabetical order for the request, and reversed for the response

**Explanation shown:** Each middleware wraps the next one, like layers of an onion, so the first in sees the response last.

## django-orm

### 40. When does `books = Book.objects.filter(price__lt=500)` query the database?

*beginner, django-querysets* · ✅ Run as code

- [x] Only when `books` is used, for example in a loop
- [ ] At once, when the `filter` call on that line runs
- [ ] When the server starts and first loads the model
- [ ] Only when you call `books.save()` at a later time

**Explanation shown:** QuerySets are lazy, so you can keep chaining filters without running a query.

### 41. Why use `Product.objects.filter(id=1).update(stock=F('stock') - 1)` instead of reading `stock`, subtracting 1 and saving?

*intermediate, django-querysets* · ✅ Run as code

- [ ] It checks automatically that the stock can never fall below zero
- [ ] It sends the update in the background, so the page loads faster
- [ ] It also runs the model's `save()` method and its related signals
- [x] The database does the subtraction, so simultaneous orders are not lost

**Explanation shown:** `F()` refers to the current column value inside the UPDATE. `update()` does not call `save()`, and it does not prevent negative values by itself.

### 42. You must add a required column to a large table while the old version of the app is still running. Which order is safest?

*advanced, django-migrations* · 📄 Found in documentation: <https://docs.djangoproject.com/en/5.2/howto/writing-migrations/>

- [ ] Add it as required at once, then deploy the code that fills it in
- [ ] Drop the table, create it with the column, then restore the rows
- [ ] Make it required first, then add a default, then fill in the rows
- [x] Add it as nullable, fill in existing rows, then make it required

**Explanation shown:** The old app does not set the new column, so it must stay optional until every writer fills it.

## javascript

### 43. What is the main difference between `let` and `var`?

*beginner, js-es6* · ✅ Run as code

- [ ] `let` is scoped to its function; `var` to its block
- [ ] `let` values cannot change; `var` values always can
- [x] `let` is scoped to its block; `var` to its function
- [ ] `let` holds only numbers; `var` can hold any type

**Explanation shown:** A `let` declared inside `{ }` is not visible outside it, while a `var` is visible throughout the function.

### 44. What does calling `f()` return, if `async function f() { return 5; }`?

*intermediate, js-es6* · ✅ Run as code

- [ ] The number 5, available at once
- [ ] undefined, until `f` has finished
- [x] A Promise that fulfils with 5
- [ ] A function that returns 5 when called

**Explanation shown:** An async function always returns a Promise. Use `await f()` to get 5.

### 45. What does `for (var i = 0; i < 3; i++) setTimeout(() => console.log(i));` print?

*advanced, js-closures-promises* · ✅ Run as code

- [x] 3, 3, 3
- [ ] 0, 1, 2
- [ ] 2, 2, 2
- [ ] undefined, undefined, undefined

**Explanation shown:** All three callbacks share one `i`, which is already 3 when they run. With `let`, each iteration has its own `i`.

## nodejs

### 46. The environment has `PORT=3000`. What is the type of `process.env.PORT` in Node.js?

*beginner, node-errors* · ✅ Run as code

- [ ] A number
- [ ] An object
- [ ] It is undefined
- [x] A string

**Explanation shown:** Environment variables are always strings, so convert them when you need a number.

### 47. Two files both call `require('./db')`. How many times does the code in `db.js` run?

*intermediate, node-runtime* · ✅ Run as code

- [x] Once, and both files get the same exported object
- [ ] Twice, and each file gets its own exported object
- [ ] Twice, but the second result replaces the first one
- [ ] Never, until one of the files calls a function in it

**Explanation shown:** Node caches modules after the first load, which is why a module can share one connection pool.

### 48. `stream.write(chunk)` returns `false`. Which event should you wait for before writing more?

*advanced, node-runtime* · ✅ Run as code

**Answer:** drain

**Also accepted:** `'drain'`, `"drain"`, `the drain event`, `drain event`

**Explanation shown:** `false` means the buffer is full. `drain` fires when it is safe to continue, which keeps memory use under control.

## express

### 49. What does `app.use(express.json())` do?

*beginner, express-middleware* · ✅ Run as code

- [x] Parses JSON request bodies and puts the result in `req.body`
- [ ] Turns every response into JSON, whatever the route handler sends
- [ ] Rejects any request whose `Accept` header is not for JSON
- [ ] Loads the app's settings from a JSON file when it starts up

**Explanation shown:** Without a body parser, `req.body` is not filled in.

### 50. `app.get('/users/:id')` is registered before `app.get('/users/me')`, and it sends a response. What handles `GET /users/me`?

*intermediate, express-routing* · ✅ Run as code

- [ ] The second route, because exact paths are always preferred
- [ ] Both of the routes, one after the other in that same order
- [ ] Neither of them; Express stops with a duplicate route error
- [x] The first route, with `req.params.id` set to `'me'`

**Explanation shown:** Express uses the first route that matches, so register specific paths before ones with parameters.

### 51. An error-handling middleware is registered before the routes. A route then calls `next(err)`. What happens?

*advanced, express-routing* · ✅ Run as code

- [ ] The handler runs, because Express searches the whole stack for error handlers
- [ ] The handler runs twice: once before the route and again after the error
- [ ] The app stops at startup, because error handlers must be registered last
- [x] The handler is skipped, because Express only looks further down the stack

**Explanation shown:** Middleware runs in registration order, so error handlers belong after the routes they cover.

## node-event-loop

### 52. What does `setTimeout(fn, 100)` promise about when `fn` runs?

*beginner, event-loop-phases* · ✅ Run as code

- [ ] After exactly 100 ms, even when other code is busy
- [ ] Within 100 ms, and as early as the loop has time
- [ ] After 100 ms, on a separate thread made for timers
- [x] No sooner than about 100 ms, and possibly later

**Explanation shown:** The delay is a minimum. If the main thread is busy, the callback has to wait.

### 53. How many threads does Node's libuv thread pool have by default?

*intermediate, libuv-concurrency* · 📄 Found in documentation: <https://docs.libuv.org/en/v1.x/threadpool.html>

**Answer:** 4

**Also accepted:** `four`, `4 threads`, `four threads`

**Explanation shown:** The default is 4, and `UV_THREADPOOL_SIZE` changes it. File system work, `dns.lookup` and some crypto functions share the pool.

### 54. A CommonJS script runs `setTimeout(A, 0)`, `Promise.resolve().then(B)` and `process.nextTick(C)` in that order. In what order do the callbacks run?

*advanced, event-loop-phases* · ✅ Run as code

- [ ] A, B, C
- [ ] B, C, A
- [ ] B, A, C
- [x] C, B, A

**Explanation shown:** When the script ends, Node empties the `nextTick` queue, then the promise microtasks, and only then moves on to timers.

## java

### 55. What does `new String("hi") == new String("hi")` give in Java, and why?

*beginner, java-concurrency* · 📄 Found in documentation: <https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html>

- [ ] true, because `==` compares the contents of the strings
- [ ] true, because Java keeps only one copy of each string
- [x] false, because `==` compares references, not contents
- [ ] false, because the strings are compared before creation

**Explanation shown:** Each `new` creates a separate object. Use `equals()` to compare the text.

### 56. What does the statement `names.stream().filter(n -> { System.out.println(n); return true; });` print?

*intermediate, java-collections* · 📄 Found in documentation: <https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/package-summary.html>

- [ ] Every name, because `filter` visits each element at once
- [ ] Only the first name, because `filter` stops at a match
- [ ] The names in random order, because streams are parallel
- [x] Nothing, because the stream has no terminal operation

**Explanation shown:** Intermediate operations such as `filter` are lazy. They run only when a terminal operation such as `toList()` is called.

### 57. Two threads each run `count++` 1,000 times on a `volatile int count`. Why can the result be below 2,000?

*advanced, java-concurrency* · 📄 Found in documentation: <https://docs.oracle.com/javase/tutorial/essential/concurrency/interfere.html>

- [ ] `volatile` lets each thread keep its own copy, so one thread's total is always lost
- [ ] `volatile` stops the second thread from writing until the first has finished
- [x] `count++` is a read, an add and a write, and `volatile` does not make them one step
- [ ] `volatile` values are only 16 bits long, so the count wraps around too early

**Explanation shown:** Both threads can read the same value before either writes. Use `AtomicInteger` or a lock.

## spring-boot

### 58. What is the default scope of a Spring bean?

*beginner, spring-ioc* · 📄 Found in documentation: <https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html>

**Answer:** singleton

**Also accepted:** `singleton scope`, `@Scope("singleton")`

**Explanation shown:** The container creates one instance and shares it everywhere the bean is injected.

### 59. A DTO has `@NotBlank` on `name`. The controller parameter has `@RequestBody` but no `@Valid` or `@Validated`. What happens when `name` is blank?

*intermediate, spring-web* · 📄 Found in documentation: <https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html>

- [ ] The request is rejected with 400, because constraints always run
- [ ] The request is rejected with 500, because `@Valid` is missing
- [x] The request is accepted, because the constraints are not checked
- [ ] The request is accepted, but `name` is changed to null for you

**Explanation shown:** Constraint annotations on a body are checked only when validation is requested, usually with `@Valid`.

### 60. A default-scoped `@Service` stores the current request's user in an instance field. What is wrong?

*advanced, spring-ioc* · 📄 Found in documentation: <https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html>

- [ ] Spring resets the fields after each call, so the user is always null
- [ ] Spring makes a service for each request, so memory use keeps growing
- [ ] Fields in a service must be static, so the application will not start
- [x] All requests share the service, so one user can see another's data

**Explanation shown:** Beans are singletons used by many threads at once. Pass request data as parameters instead.

## jpa-hibernate

### 61. What is the default fetch type of a `@OneToMany` relationship in JPA?

*beginner, jpa-entities* · 📄 Found in documentation: <https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/OneToMany.html>

**Answer:** LAZY

**Also accepted:** `FetchType.LAZY`, `lazy loading`, `lazy fetch`

**Explanation shown:** Collections load when first used. `@ManyToOne` and `@OneToOne` are EAGER by default.

### 62. What usually causes a `LazyInitializationException`?

*intermediate, jpa-entities* · 📄 Found in documentation: <https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/LazyInitializationException.html>

- [ ] Using a lazy association more than once inside the same transaction
- [ ] Marking an association as EAGER when the related table is empty
- [x] Using a lazy association after the persistence context has closed
- [ ] Saving an entity whose id has not been generated by the database

**Explanation shown:** Hibernate can no longer load the data. Fetch what you need inside the transaction, for example with a fetch join.

### 63. With Spring's default proxies, a non-transactional method calls `this.save()`, and `save()` in the same class is `@Transactional`. What happens?

*advanced, jpa-transactions* · 📄 Found in documentation: <https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html>

- [x] No transaction starts, because the call does not go through the proxy
- [ ] A transaction starts, because the annotation is read on every call
- [ ] Two transactions start, one for each of the methods in the class
- [ ] The application does not start, because such calls are not allowed

**Explanation shown:** Spring adds the transaction in a proxy around the bean. A call through `this` goes straight to the object.

## dsa

### 64. Which data structure removes the most recently added item first?

*beginner, dsa-structures* · 📄 Found in documentation: <https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Stack.html>

**Answer:** stack

**Also accepted:** `a stack`, `stacks`, `LIFO stack`

**Explanation shown:** A stack is last in, first out. A queue is first in, first out.

### 65. What must be true of a list before you can use binary search on it?

*beginner, dsa-algorithms* · ✅ Run as code

- [x] It must be sorted by the value you search for
- [ ] It must contain an even number of elements in total
- [ ] It must not contain the same value twice
- [ ] It must contain only positive whole numbers

**Explanation shown:** Each step discards half of the list, which is only safe when the order is known.

### 66. Which algorithm finds the path with the fewest edges in an unweighted graph?

*intermediate, dsa-algorithms* · ✅ Run as code

- [x] Breadth-first search
- [ ] Depth-first search
- [ ] Topological sort
- [ ] Binary search

**Explanation shown:** Breadth-first search visits nodes in order of distance from the start, so it first reaches each node by a shortest path.

### 67. What is the worst-case time to look up a key in a hash table that uses linked lists for collisions, and when does it happen?

*intermediate, dsa-structures* · ✅ Run as code

- [ ] O(1), since the hash always points to the exact key
- [x] O(n), when all the keys fall into the same bucket
- [ ] O(log n), when the keys were inserted in sorted order
- [ ] O(n log n), when the table has to grow during lookup

**Explanation shown:** Lookups are O(1) on average, but a bucket holding every key must be searched one by one.

### 68. What is the time complexity of `for i in range(n): j = n; while j > 0: j //= 2`, with the `while` inside the `for`?

*advanced, dsa-structures* · ✅ Run as code

- [ ] O(n)
- [ ] O(n²)
- [ ] O(log n)
- [x] O(n log n)

**Explanation shown:** The inner loop halves `j` each time, so it takes about log n steps, and it runs n times.

### 69. You need the k largest values from a stream of n numbers, where k is small and n is huge. Which approach uses O(k) memory?

*advanced, dsa-algorithms* · ✅ Run as code

- [ ] Keep a max-heap of every value seen and remove the largest from it k times over
- [x] Keep a min-heap of size k and replace its smallest value when a larger one arrives
- [ ] Store all the values in a list, sort it once at the end and take the last k
- [ ] Store all the values in a hash set and look for the maximum in it k times over

**Explanation shown:** The smallest of the current top k is always at the root, so each number costs at most O(log k).

## git

### 70. What does `git add app.py` do?

*beginner, git-history* · ✅ Run as code

- [ ] Saves the file's current content as a new local commit
- [ ] Uploads the file's current content to the remote
- [ ] Creates an empty file called `app.py` in the repo
- [x] Stages the file's current content for the next commit

**Explanation shown:** Only staged content is included in `git commit`.

### 71. What is the difference between `git fetch` and `git pull`?

*beginner, git-teamwork* · ✅ Run as code

- [ ] `fetch` brings new commits into your branch; `pull` only downloads them
- [ ] `fetch` downloads one file; `pull` downloads the whole of the repository
- [ ] `fetch` is for public repositories; `pull` is for the private ones only
- [x] `fetch` only downloads new commits; `pull` also brings them into your branch

**Explanation shown:** After a fetch you can look at the changes before merging them.

### 72. A bad commit is already on the shared `main` branch. How do you undo it without rewriting history?

*intermediate, git-teamwork* · ✅ Run as code

- [ ] `git reset --hard <commit>~1`, followed by a forced push to `main`
- [ ] `git commit --amend`, which edits the bad commit where it already is
- [x] `git revert <commit>`, which adds a commit with the opposite changes
- [ ] `git stash`, which hides the bad commit from everyone on the branch

**Explanation shown:** Reverting keeps the existing commits, so nobody else's copy of the branch breaks.

### 73. Why should you avoid rebasing commits that others have already based work on?

*intermediate, git-history* · ✅ Run as code

- [ ] Rebasing deletes the remote branch, so nobody else is able to push to it
- [ ] Rebasing joins all commits into one, so the individual messages are lost
- [x] Rebasing creates new commits with new ids, so their history no longer matches
- [ ] Rebasing locks the branch, so others must wait until you finish with it

**Explanation shown:** Their copies still contain the old commits, which leads to duplicates and confusing conflicts.

### 74. After `git reset --hard HEAD~1`, which Git command lists where HEAD has been, so that you can find the lost commit?

*advanced, git-history* · ✅ Run as code

**Answer:** git reflog

**Also accepted:** `reflog`, `git reflog show`

**Explanation shown:** The commit still exists for a while. Find its id in the reflog and create a branch there.

### 75. An API key was pushed to a public repository, then removed in the next commit. What must you do first?

*advanced, git-teamwork* · ✅ Run as code

- [ ] Nothing more, because the newest commit no longer contains the key
- [x] Revoke the key, because it is still in the history and may be copied
- [ ] Add the file to `.gitignore`, which also removes it from the history
- [ ] Make the repository private, which cancels any copies made earlier

**Explanation shown:** Old commits remain readable, so treat the key as stolen. Cleaning the history can come afterwards.

## docker

### 76. How are a Docker image and a container related?

*beginner, docker-images* · ❓ Not verified

- [ ] An image is a running or stopped instance created from a container
- [ ] A container is a compressed image that is ready to be downloaded
- [x] A container is a running or stopped instance created from an image
- [ ] They are the same thing, seen before and after it is uploaded

**Explanation shown:** One read-only image can be used to start many containers.

### 77. What does `-p 8080:80` mean in `docker run -p 8080:80 web`?

*beginner, docker-running* · 📄 Found in documentation: <https://docs.docker.com/engine/network/port-publishing/>

- [ ] Port 80 on the host goes to port 8080 in the container
- [ ] The container may use any port between 80 and 8080
- [ ] The container runs 80 copies, starting at port 8080
- [x] Port 8080 on the host goes to port 80 in the container

**Explanation shown:** The order is host first, then container.

### 78. Why do Dockerfiles often copy `requirements.txt` and install packages before copying the rest of the code?

*intermediate, docker-images* · 📄 Found in documentation: <https://docs.docker.com/build/cache/>

- [ ] So the packages can be shared with the host machine's Python
- [ ] So the code cannot be read by anyone who has the image
- [ ] So the packages are installed again on every single build
- [x] So the install step stays cached when only the code changes

**Explanation shown:** A changed layer invalidates every layer after it. Putting things that rarely change first keeps builds fast.

### 79. A Compose file defines the services `api` and `db` on the default network. Which host name should `api` use to reach the database?

*intermediate, docker-running* · 📄 Found in documentation: <https://docs.docker.com/compose/how-tos/networking/>

**Answer:** db

**Also accepted:** `'db'`, `"db"`

**Explanation shown:** Compose lets services find each other by service name. `localhost` would mean the `api` container itself.

### 80. What is the main benefit of a multi-stage Docker build?

*advanced, docker-images* · 📄 Found in documentation: <https://docs.docker.com/build/building/multi-stage/>

- [ ] Each stage runs in its own container, so the app can use several CPU cores
- [x] Build tools are left behind, so the final image is smaller and has less to attack
- [ ] Every stage is included in the final image, so that problems are easier to find
- [ ] The image is built on several machines, so it works on any operating system

**Explanation shown:** The last stage copies only the finished files from earlier stages.

### 81. PostgreSQL runs in a container whose data directory is in the container's own writable layer, with no volume. When is the data lost?

*advanced, docker-running* · 📄 Found in documentation: <https://docs.docker.com/engine/storage/>

- [ ] As soon as the container is stopped, even if it starts again
- [ ] Only when the image that the container came from is updated
- [ ] Never, because Docker keeps all container data on the host
- [x] When the container is removed, but not when it is only stopped

**Explanation shown:** The writable layer belongs to the container and is deleted with it. A volume has its own lifetime.

## ci-cd

### 82. What is the main purpose of continuous integration?

*beginner, ci-pipelines* · 📄 Found in documentation: <https://martinfowler.com/articles/continuousIntegration.html>

- [ ] To write the release notes after each version is out
- [ ] To let developers work for months without merging code
- [ ] To replace code review with a fully automatic approval
- [x] To build and test every change soon after it is pushed

**Explanation shown:** Frequent, automatically tested merges show problems while they are still small.

### 83. How does continuous delivery differ from continuous deployment?

*beginner, cd-releases* · 📄 Found in documentation: <https://martinfowler.com/bliki/ContinuousDelivery.html>

- [ ] Delivery releases changes automatically; deployment waits for a person to release them
- [ ] Delivery is for mobile apps that need a store review; deployment is only for websites
- [ ] Delivery runs the tests on every change; deployment skips them so that releases are fast
- [x] Delivery keeps changes ready and a person releases them; deployment releases them automatically

**Explanation shown:** Both depend on automated checks. The difference is the final step to production.

### 84. Where should a pipeline's production database password be kept?

*intermediate, ci-pipelines* · 📄 Found in documentation: <https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html>

- [x] In the CI system's secret store, given to the job when it runs
- [ ] In the pipeline file, so that every change to it can be reviewed
- [ ] In the Docker image, so the app always has it when it starts
- [ ] In the build log, so the team can find it when a job fails

**Explanation shown:** Anything in the repository, image or log can be read by people who should not have it.

### 85. How does a blue-green deployment allow a fast rollback?

*intermediate, cd-releases* · 📄 Found in documentation: <https://martinfowler.com/bliki/BlueGreenDeployment.html>

- [ ] The old version is rebuilt from its source whenever an error is found
- [ ] The new version is tested for so long that it never needs rollback
- [x] The old version keeps running, so traffic can be switched back to it
- [ ] The new version replaces servers one by one, each with a backup

**Explanation shown:** Two full environments exist side by side, and only one receives live traffic.

### 86. Why build an artifact once and promote that same artifact from staging to production?

*advanced, cd-releases* · 📄 Found in documentation: <https://12factor.net/build-release-run>

- [ ] So staging and production can share a single database
- [ ] So the tests in staging can be skipped when time is short
- [ ] So production can be given newer packages than staging
- [x] So what runs in production is exactly what was tested

**Explanation shown:** A second build can pick up different dependencies or tools. Only the configuration should differ.

### 87. During a rolling deployment, a migration renames a column that the old version still uses. What is the problem, and the usual fix?

*advanced, cd-releases* · 📄 Found in documentation: <https://martinfowler.com/bliki/ParallelChange.html>

- [x] Old instances break; add the new column first and drop the old one in a later release
- [ ] New instances break; run the migration again after every instance has been replaced
- [ ] Nothing breaks; the database keeps the old name working until all instances restart
- [ ] Both versions break; stop using migrations and change the columns by hand instead

**Explanation shown:** Both versions run at the same time, so each schema change must work with both. This is often called expand and contract.

## message-queues

### 88. What does putting a message queue between two services achieve?

*beginner, mq-delivery* · 📄 Found in documentation: <https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling>

- [x] The sender can carry on even if the receiver is slow or down
- [ ] The receiver replies much faster than it would to a direct call
- [ ] The two services can share the same memory and variables
- [ ] The messages can never be lost, delayed or sent two times

**Explanation shown:** The queue holds the messages until the receiver is ready. Delivery guarantees still depend on how it is set up.

### 89. When should a consumer acknowledge a message that must not be lost?

*beginner, mq-delivery* · 📄 Found in documentation: <https://www.rabbitmq.com/docs/confirms>

- [ ] As soon as it receives it, before doing any work
- [ ] Before it connects to the message broker
- [ ] Never, since the broker deletes it anyway
- [x] After it has finished processing the message

**Explanation shown:** If the consumer crashes before acknowledging, the broker can deliver the message again.

### 90. A queue promises at-least-once delivery. What must the consumer be able to handle?

*intermediate, mq-reliability* · 📄 Found in documentation: <https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html>

- [x] The same message arriving more than once
- [ ] Some of the messages never arriving at all
- [ ] Messages arriving before they are sent
- [ ] Only one message arriving in each day

**Explanation shown:** Make processing idempotent, for example by recording the ids of messages already handled.

### 91. What is the usual name for the separate queue that holds messages which failed processing too many times?

*intermediate, mq-reliability* · 📄 Found in documentation: <https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html>

**Answer:** dead-letter queue

**Also accepted:** `dead letter queue`, `dlq`, `dead-letter`, `dead letter`, `dead-letter queue (dlq)`

**Explanation shown:** It keeps bad messages from blocking the main queue, and lets people inspect them.

### 92. A Kafka topic has several partitions. How do you keep all the events of one order in sequence?

*advanced, mq-reliability* · 📄 Found in documentation: <https://kafka.apache.org/41/getting-started/introduction/>

- [ ] Add more consumers, so that all of the partitions are read at once
- [ ] Nothing is needed, because Kafka keeps order across a whole topic
- [ ] Send each event to every partition, so that all of them have a copy
- [x] Use the order id as the message key, so they go to one partition

**Explanation shown:** Kafka guarantees order only within a partition, and messages with the same key go to the same partition.

### 93. A Kafka topic has 4 partitions, and one consumer group with 6 consumers reads it. How many of the consumers receive nothing?

*advanced, mq-delivery* · 📄 Found in documentation: <https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html>

**Answer:** 2

**Also accepted:** `two`, `2 consumers`, `two consumers`

**Explanation shown:** Within a group, each partition is read by only one consumer, so two are left without a partition.
