# FastAPI
Covers: FastAPI
Skills: FastAPI

## An idempotent update endpoint in FastAPI with PUT
Questions: Show me an idempotent endpoint. | How do I write a PUT endpoint? | Does FastAPI make an endpoint idempotent? | Show me code for an update.
Skills: FastAPI, HTTP and REST APIs
Source: FastAPI documentation, Body - Updates | https://fastapi.tiangolo.com/tutorial/body-updates/

Use PUT, and set the stored item to the data that was sent. Sending the same request again then leaves the same state, so the update is idempotent. FastAPI does not do this for you: no decorator, parameter or `Depends` makes an endpoint idempotent. Your own code does, by setting values instead of adding to them.

```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class Item(BaseModel):
    name: str
    price: float


app = FastAPI()
items = {1: Item(name="Pen", price=2.5)}


@app.put("/items/{item_id}")
def replace_item(item_id: int, item: Item) -> Item:
    if item_id not in items:
        raise HTTPException(status_code=404, detail="Item not found")
    items[item_id] = item
    return item
```

## A partial update endpoint in FastAPI with PATCH
Questions: How do I write a PATCH endpoint? | How do I update only the fields that were sent? | What is exclude_unset?
Skills: FastAPI, HTTP and REST APIs
Source: FastAPI documentation, Body - Updates | https://fastapi.tiangolo.com/tutorial/body-updates/

For a partial update, make every field of the input model optional. `model_dump(exclude_unset=True)` returns only the fields that the client sent, so the other stored values stay as they are. `model_copy(update=...)` makes a copy of the stored item with these changes.

```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class Item(BaseModel):
    name: str
    price: float


class ItemChanges(BaseModel):
    name: str | None = None
    price: float | None = None


app = FastAPI()
items = {1: Item(name="Pen", price=2.5)}


@app.patch("/items/{item_id}")
def change_item(item_id: int, changes: ItemChanges) -> Item:
    if item_id not in items:
        raise HTTPException(status_code=404, detail="Item not found")
    sent = changes.model_dump(exclude_unset=True)
    items[item_id] = items[item_id].model_copy(update=sent)
    return items[item_id]
```

## A FastAPI endpoint that creates a resource with POST
Questions: How do I return 201? | How do I set the status code? | How do I write a POST endpoint? | What is the default status code?
Skills: FastAPI, HTTP and REST APIs
Source: FastAPI documentation, Response Status Code | https://fastapi.tiangolo.com/tutorial/response-status-code/

Set the success status code with the `status_code` parameter of the decorator. Without it, FastAPI answers 200. An endpoint that creates something should answer 201 Created. This POST is not idempotent: each request creates one more item.

```python
from fastapi import FastAPI, status
from pydantic import BaseModel


class Item(BaseModel):
    name: str


app = FastAPI()
items: dict[int, Item] = {}


@app.post("/items", status_code=status.HTTP_201_CREATED)
def create_item(item: Item) -> dict[str, int]:
    item_id = len(items) + 1
    items[item_id] = item
    return {"id": item_id}
```

## How Depends and dependency injection work in FastAPI
Questions: What does Depends do? | How does Depends work? | What is dependency injection? | How do I get the current user in many endpoints? | How do I share code between endpoints?
Source: FastAPI documentation, Dependencies | https://fastapi.tiangolo.com/tutorial/dependencies/

A dependency is a function that prepares something an endpoint needs, such as a database session, the current user or shared query parameters. You declare it with `Depends` and pass the function without calling it. For each request FastAPI calls the function and gives its result to your endpoint. This avoids repeated code. `Depends` is a part of FastAPI and not a separate library, and it has nothing to do with idempotency.

```python
from typing import Annotated

from fastapi import Depends, FastAPI


def read_page(skip: int = 0, limit: int = 20) -> dict[str, int]:
    return {"skip": skip, "limit": limit}


app = FastAPI()


@app.get("/items")
def list_items(page: Annotated[dict[str, int], Depends(read_page)]) -> dict[str, int]:
    return page
```

## Cleaning up with a yield dependency in FastAPI
Questions: How do I close the database session after a request? | What does yield do in a dependency? | How do I open a database session for each request?
Source: FastAPI documentation, Dependencies with yield | https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/

A dependency can use `yield` instead of `return`. The yielded value is given to the endpoint, and the code after `yield` runs afterwards to clean up. Put the cleanup in `finally`, so that it also runs after an error. This is the usual way to open and close a database session for each request. Use `yield` only once in a dependency.

```python
import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, FastAPI


def open_database() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    try:
        yield connection
    finally:
        connection.close()


app = FastAPI()


@app.get("/answer")
def read_answer(
    database: Annotated[sqlite3.Connection, Depends(open_database)],
) -> dict[str, int]:
    return {"answer": database.execute("SELECT 42").fetchone()[0]}
```

## Path parameters and query parameters in FastAPI
Questions: What is the difference between path and query parameters? | How do I read a value from the URL? | How do I make a parameter optional?
Source: FastAPI documentation, Query Parameters | https://fastapi.tiangolo.com/tutorial/query-params/

A path parameter is a part of the URL path and is named in braces, as in `/items/{item_id}`. It says which resource you mean. Function parameters that are not in the path become query parameters, which come after the `?`, as in `/items/3?short=true`. A query parameter with a default value is optional. FastAPI converts both to the declared type.

```python
from fastapi import FastAPI

app = FastAPI()


@app.get("/items/{item_id}")
def read_item(item_id: int, short: bool = False) -> dict[str, int | bool]:
    return {"item_id": item_id, "short": short}
```

## The order of routes in FastAPI
Questions: Why does the wrong endpoint answer? | Does the order of endpoints matter? | Why is /users/me read as an id?
Source: FastAPI documentation, Path Parameters | https://fastapi.tiangolo.com/tutorial/path-params/

FastAPI checks the routes in the order in which you declare them, and the first one that matches is used. Declare a fixed path such as `/users/me` before `/users/{user_id}`. Otherwise `/users/me` matches the second one, with the value "me" as the user id.

## Request bodies and validation with Pydantic in FastAPI
Questions: How do I read JSON from the request? | What happens if a field is missing or has the wrong type? | Why do I get a 422 error? | How do I check input values?
Source: FastAPI documentation, Request Body | https://fastapi.tiangolo.com/tutorial/body/

Declare the body as a Pydantic model. FastAPI reads the JSON, converts and checks the values, and gives your function a ready object. If a field is missing or has the wrong type, FastAPI answers 422 with the details, and your function is not called. A parameter whose type is a Pydantic model is taken from the request body. `Field` adds rules, such as a lowest value.

```python
from fastapi import FastAPI
from pydantic import BaseModel, Field


class Order(BaseModel):
    product: str = Field(min_length=1)
    quantity: int = Field(ge=1)


app = FastAPI()


@app.post("/orders", status_code=201)
def create_order(order: Order) -> Order:
    return order
```

## Returning errors with HTTPException in FastAPI
Questions: How do I return a 404? | How do I send an error to the client? | Do I raise or return HTTPException?
Source: FastAPI documentation, Handling Errors | https://fastapi.tiangolo.com/tutorial/handling-errors/

Raise `HTTPException` to answer with an error. Use `raise` and not `return`: the rest of the function then does not run, and the client gets the status code with the `detail` as JSON. This also works in a helper function or a dependency that your endpoint uses.

```python
from fastapi import FastAPI, HTTPException

app = FastAPI()
users = {1: "Asha"}


@app.get("/users/{user_id}")
def read_user(user_id: int) -> dict[str, str]:
    if user_id not in users:
        raise HTTPException(status_code=404, detail="User not found")
    return {"name": users[user_id]}
```

## Hiding fields with a response model in FastAPI
Questions: How do I leave the password out of the response? | What is response_model? | How do I choose which fields are returned?
Source: FastAPI documentation, Response Model | https://fastapi.tiangolo.com/tutorial/response-model/

`response_model` says what a response contains. FastAPI validates and documents the response, and leaves out every field that is not in the model. Use a separate output model without the password, so that it can never be sent by mistake.

```python
from fastapi import FastAPI
from pydantic import BaseModel


class UserIn(BaseModel):
    name: str
    password: str


class UserOut(BaseModel):
    name: str


app = FastAPI()


@app.post("/users", response_model=UserOut, status_code=201)
def create_user(user: UserIn) -> UserIn:
    return user
```

## Splitting an app into files with APIRouter in FastAPI
Questions: How do I organise a bigger project? | What is a router? | How do I put endpoints in separate files? | What does include_router do?
Source: FastAPI documentation, Bigger Applications | https://fastapi.tiangolo.com/tutorial/bigger-applications/

An `APIRouter` groups endpoints that belong together, usually in their own file. `prefix` is put before each of their paths, and it must not end with a slash. The main app adds the router with `include_router`. A router can also have dependencies for all of its endpoints, such as a login check.

```python
from fastapi import APIRouter, FastAPI

router = APIRouter(prefix="/items", tags=["items"])


@router.get("/{item_id}")
def read_item(item_id: int) -> dict[str, int]:
    return {"item_id": item_id}


app = FastAPI()
app.include_router(router)
```

## When to use async def or def in FastAPI
Questions: Should my endpoint be async? | What happens if I block in an async endpoint? | Does a normal def endpoint block the server?
Skills: FastAPI, Python Asynchronous Programming
Source: FastAPI documentation, Concurrency and async / await | https://fastapi.tiangolo.com/async/

Use `async def` for an endpoint when the libraries in it are called with `await`. Use normal `def` when they block, like most database drivers without async support. FastAPI runs a `def` endpoint in a thread pool, so it does not block the server. A blocking call inside an `async def` endpoint stops the event loop, and every other request waits.

## Testing a FastAPI endpoint with TestClient
Questions: How do I test an endpoint? | How do I write a unit test for my API?
Source: FastAPI documentation, Testing | https://fastapi.tiangolo.com/tutorial/testing/

`TestClient` sends requests to your app without starting a server. Create it with your app, call it like an HTTP client, and check the status code and the JSON with `assert`. Write the test as a normal `def` function, and run it with pytest.

```python
from fastapi import FastAPI
from fastapi.testclient import TestClient

app = FastAPI()


@app.get("/health")
def read_health() -> dict[str, str]:
    return {"status": "ok"}


def test_health() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```
