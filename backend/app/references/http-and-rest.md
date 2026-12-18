# HTTP and REST
Covers: HTTP and REST APIs
Skills: HTTP and REST APIs, FastAPI, Django & DRF, Express.js, Spring Boot

## What REST means
Questions: What is REST? | What are the HTTP methods GET, POST, PUT, PATCH and DELETE for? | What makes an API RESTful? | What is a resource? | Which method do I use to read, create, change or delete?
Source: Microsoft Azure Architecture Center, Web API design | https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-design

REST stands for Representational State Transfer. It is a style for designing web APIs around resources, such as customers or orders. Each resource has its own URL. Clients use the standard HTTP methods on it: GET reads, POST creates, PUT replaces, PATCH changes a part, and DELETE removes. Requests are stateless: each one carries everything the server needs, and the server does not depend on an earlier request.

## Which HTTP methods are idempotent
Questions: What does idempotent mean? | Is POST idempotent? | Is DELETE idempotent? | Are PUT and GET idempotent? | Why can the second DELETE return 404?
Source: RFC 9110 (HTTP Semantics), section 9.2.2 | https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2

A method is idempotent if sending the same request many times has the same intended effect on the server as sending it once. GET, HEAD, OPTIONS, PUT and DELETE are idempotent. POST is not idempotent: sending the same POST twice can create two resources. PATCH is not guaranteed to be idempotent. Idempotent does not mean that every response is the same: a second DELETE can answer 404, and the resource is still gone.

## Why idempotency matters for retries
Questions: Why is idempotency useful? | Can a client retry a failed request? | What happens if the network fails during a request?
Source: RFC 9110 (HTTP Semantics), section 9.2.2 | https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2

When a connection breaks, the client may not know if its request arrived. With an idempotent method such as PUT, it can simply send the request again, because repeating it has the same intended effect. A client should not repeat a POST automatically, unless it knows that this is safe, because the first one may have worked and the second would do the work again.

## Safe HTTP methods
Questions: What is a safe method? | Can a GET request change data? | Why should GET not delete anything?
Source: RFC 9110 (HTTP Semantics), section 9.2.1 | https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1

A safe method only reads. The client does not ask for any change on the server. GET, HEAD, OPTIONS and TRACE are safe. POST, PUT, PATCH and DELETE are not safe. Every safe method is also idempotent, but an idempotent method need not be safe: DELETE changes data and is still idempotent. Never change data in a GET request, because browsers, caches and crawlers send GET requests by themselves.

## The difference between PUT and POST
Questions: When do I use PUT and when POST? | Should I use POST or PUT to create a resource?
Source: RFC 9110 (HTTP Semantics), sections 9.3.3 and 9.3.4 | https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4

PUT creates or replaces the resource at the URL that the client names. Sending the same PUT again leaves the same state, so PUT is idempotent. POST asks the resource at the URL to process the data in its own way, often by creating a new resource whose URL the server chooses. Sending the same POST again can create a second one, so POST is not idempotent. Example: `PUT /users/7` replaces user 7, and `POST /users` creates a new user.

## The difference between PUT and PATCH
Questions: When do I use PATCH instead of PUT? | Is PATCH idempotent? | How do I update only one field?
Source: RFC 5789 (PATCH Method for HTTP) | https://www.rfc-editor.org/rfc/rfc5789.html

PUT replaces the whole resource with the data that was sent. PATCH changes only a part of it, so the client sends only the changes. PUT is idempotent. PATCH is neither safe nor guaranteed to be idempotent, but a PATCH can be designed to be. "Set the price to 5" gives the same result each time. "Add 1 to the price" does not.

## Making a POST safe to repeat with an idempotency key
Questions: How can I make a POST idempotent? | How do I prevent a double payment or a duplicate order? | What is an idempotency key?
Source: IETF draft, The Idempotency-Key HTTP Header Field | https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/

POST is not idempotent by itself, so a repeated payment could be charged twice. To prevent this, the client creates a unique key for the operation and sends it in an `Idempotency-Key` header. When it repeats the request, it sends the same key. The server stores the key with the result. If the key comes again, the server returns the stored result instead of doing the work twice. Many payment APIs work this way. The header is described in an IETF draft and is not a finished standard.

## The classes of HTTP status codes
Questions: What do status codes mean? | What is the difference between 4xx and 5xx? | What does a 3xx code mean?
Source: RFC 9110 (HTTP Semantics), section 15 | https://www.rfc-editor.org/rfc/rfc9110.html#section-15

A status code has three digits, and the first one gives its class. 1xx is information: the request was received and continues. 2xx is success. 3xx is redirection: the client must do something more. 4xx is a client error: the request is wrong or cannot be fulfilled. 5xx is a server error: the request looked valid, and the server failed. A client that does not know a code treats it like the x00 code of its class.

## Success codes 200, 201, 202 and 204
Questions: Which status code do I return after creating something? | Which code fits a successful delete? | When do I use 204? | What is the difference between 200 and 201?
Source: RFC 9110 (HTTP Semantics), section 15.3 | https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3

200 OK means that the request succeeded. 201 Created means that a new resource was created, and a `Location` header can say where it is. 202 Accepted means that the request was accepted, but the work is not finished yet. 204 No Content means success without a response body, which is common after a DELETE or an update.

## The difference between 401 and 403
Questions: Which code do I send when the user is not logged in? | Which code means that the user has no permission? | What is 401 Unauthorized? | What is 403 Forbidden?
Source: RFC 9110 (HTTP Semantics), sections 15.5.2 and 15.5.4 | https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2

401 Unauthorized means that the request has no valid credentials: the server does not know who you are, or the login or token is wrong. 403 Forbidden means that the server understood the request and refuses it, for example because this user is logged in but has no permission. Signing in can solve a 401. Repeating the request with the same credentials does not solve a 403.

## Client error codes 400, 404, 405, 409, 422 and 429
Questions: Which code fits invalid input? | Which code fits a duplicate that already exists? | What does 404 mean? | What is the difference between 400 and 422? | Which code is for rate limiting?
Source: RFC 9110 (HTTP Semantics), section 15.5, and RFC 6585 for 429 | https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5

400 Bad Request: the request itself is wrong, for example broken JSON. 404 Not Found: there is nothing at this URL, or the server does not want to say so. 405 Method Not Allowed: the URL exists but does not support this method. 409 Conflict: the request conflicts with the current state, for example an email that is already registered. 422 Unprocessable Content: the syntax is right, but the values cannot be processed. 429 Too Many Requests: the client sent too many requests in a given time.

## Server error codes 500, 502, 503 and 504
Questions: What does 500 mean? | Which code do I send when the server is down or overloaded? | What is a bad gateway?
Source: RFC 9110 (HTTP Semantics), section 15.6 | https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6

500 Internal Server Error means that something unexpected went wrong in the server. 502 Bad Gateway means that a proxy got an invalid response from the server behind it. 503 Service Unavailable means that the server is overloaded or in maintenance for now, and a `Retry-After` header can say when to try again. 504 Gateway Timeout means that a proxy got no answer in time from the server behind it.

## Naming URLs in a REST API
Questions: How do I name endpoints? | Should a URL contain verbs? | Singular or plural in URLs? | How do I write URLs for nested resources?
Source: Microsoft Azure Architecture Center, Web API design | https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-design

Name resources with nouns and not with verbs, because the HTTP method already says what to do. Use `POST /orders` and not `/create-order`. Use plural nouns for collections: `/customers` is the collection, and `/customers/5` is one customer. Nested URLs show a relationship: `/customers/5/orders` holds the orders of customer 5. Avoid deeper nesting, because it is hard to maintain when relationships change.

## Pagination and filtering of lists
Questions: How do I return only a few results at a time? | How do I return a long list? | What are limit and offset? | How do I filter a list?
Source: Microsoft Azure Architecture Center, Web API design | https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-design

A list endpoint should not return every row at once. With pagination the client asks for one page in the query parameters, as in `GET /orders?limit=25&offset=50`. `limit` is the number of items, and `offset` says how many to skip. Give both a default, and set a highest allowed `limit`, so that one request cannot overload the server. Filters go into the query string too, as in `GET /orders?status=shipped`.

## API versioning
Questions: How do I change an API without breaking old clients? | How do I version an API? | What is a breaking change?
Source: Microsoft Azure Architecture Center, Web API design | https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-design

An API changes over time, and old clients must keep working. With versioning the client says which version it expects. The version can be in the URL, as in `/v2/customers/3`, in a query parameter, or in a header. A new optional field is usually not a breaking change, because clients can ignore it. Removing or renaming a field is one, and needs a new version.

## Request and response headers
Questions: What are HTTP headers? | What is Content-Type? | What is the Accept header for? | Where does the token go in a request?
Source: RFC 9110 (HTTP Semantics), sections 8.3, 11.6.2 and 12.5.1 | https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3

Headers carry information about a request or a response, next to its body. `Content-Type` says what format the body has, such as `application/json`. `Accept` says which formats the client would like to get. `Authorization` carries the client's credentials, such as a token. `Location` gives the URL of a new resource or the target of a redirect.

## HTTP is stateless
Questions: What does stateless mean? | Does the server remember earlier requests? | Why is the cookie sent every time?
Source: RFC 9110 (HTTP Semantics), section 3.3 | https://www.rfc-editor.org/rfc/rfc9110.html#section-3.3

HTTP is a stateless protocol: each request can be understood by itself, and the server need not remember earlier requests. This is why a client sends its token or its session cookie with every request. It also makes it easier to run many servers, because any of them can answer any request.

## HTTP caching with Cache-Control and ETag
Questions: How do browsers cache responses? | What is an ETag? | What does 304 Not Modified mean? | What is the difference between no-cache and no-store?
Skills: HTTP and REST APIs, Caching, FastAPI, Express.js, Spring Boot, Django & DRF
Source: RFC 9111 (HTTP Caching) and RFC 9110, section 13.1.2 | https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2

`Cache-Control: max-age=60` says that a response counts as fresh for 60 seconds. `no-store` forbids caches to store it. `no-cache` allows storing it, but the cache must ask the server before each reuse. An `ETag` is a label for one version of a resource. The client sends it back in `If-None-Match`. If nothing has changed, the server answers 304 Not Modified without a body, which saves data.

## Preventing lost updates with ETag and If-Match
Questions: What if two people edit the same record at the same time? | What is the lost update problem? | What does 412 mean?
Source: RFC 9110 (HTTP Semantics), section 13.1.1 | https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1

Two clients can read the same resource and then both save it, so that the second one overwrites the first. This is the lost update problem. To prevent it, the client sends the `ETag` it has read in an `If-Match` header of its PUT, PATCH or DELETE. If the resource has changed since then, the server does not apply the request and can answer 412 Precondition Failed.

## Cross-origin requests and CORS
Questions: What is CORS? | Why does the browser block my request to the API? | What is an origin?
Source: FastAPI documentation, CORS | https://fastapi.tiangolo.com/tutorial/cors/

An origin is the protocol, the domain and the port together, so `http://localhost:5173` and `http://localhost:8000` are different origins. CORS stands for Cross-Origin Resource Sharing. It is how a backend tells the browser which other origins may read its responses. For some requests the browser first asks with an OPTIONS request. CORS is enforced by browsers, so it does not protect an API from other programs.
