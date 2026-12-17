"""Interview questions with key points that were checked against their source.

The small model writes a usable question only about one time in four, so these come
first. They are for practice and public, so they avoid what the assessments ask.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CheckedQuestion:
    skill: str
    topic: str
    question: str
    key_points: tuple[str, str, str]
    # Where the key points can be read.
    source: str


CHECKED_QUESTIONS = (
    CheckedQuestion(
        skill="Docker",
        topic="Images & Layers",
        question="Why do teams run their apps in containers?",
        key_points=(
            "A container holds the app with everything it needs to run",
            "It runs the same way on every machine",
            "Containers are isolated from each other and from the host",
        ),
        source="https://docs.docker.com/get-started/docker-concepts/the-basics/what-is-a-container/",
    ),
    CheckedQuestion(
        skill="Docker",
        topic="Images & Layers",
        question="What is the difference between a container and a virtual machine?",
        key_points=(
            "A virtual machine has a whole operating system with its own kernel",
            "Containers share the kernel of one machine",
            "A container starts faster, because it boots no operating system",
        ),
        source="https://docs.docker.com/get-started/docker-concepts/the-basics/what-is-a-container/",
    ),
    CheckedQuestion(
        skill="Docker",
        topic="Ports, Networks & Volumes",
        question="What is Docker Compose for?",
        key_points=(
            "Compose runs an app that is made of several containers",
            "The services are described in one YAML file",
            "One command starts all the services",
        ),
        source="https://docs.docker.com/compose/",
    ),
    CheckedQuestion(
        skill="Git",
        topic="Branches & Teamwork",
        question="What is a branch in Git, and why do teams use branches?",
        key_points=(
            "A branch is a movable pointer to a commit",
            "You can work on something new without changing the main branch",
            "The finished work is merged back into the main branch",
        ),
        source="https://git-scm.com/book/en/v2/Git-Branching-Branches-in-a-Nutshell",
    ),
    CheckedQuestion(
        skill="Git",
        topic="Branches & Teamwork",
        question="What is a merge conflict, and how do you solve one?",
        key_points=(
            "It happens when two branches changed the same part of a file",
            "You open the file and choose which version to keep",
            "You mark the file as solved with git add, and then commit",
        ),
        source="https://git-scm.com/book/en/v2/Git-Branching-Basic-Branching-and-Merging",
    ),
    CheckedQuestion(
        skill="Git",
        topic="Commits & History",
        question="What makes a good commit?",
        key_points=(
            "Each commit holds one separate change",
            "The message starts with a short summary of the change",
            "The message explains why the change was made",
        ),
        source="https://git-scm.com/book/en/v2/Distributed-Git-Contributing-to-a-Project",
    ),
    CheckedQuestion(
        skill="Python",
        topic="Data Structures & Typing",
        question="What is the difference between a list and a tuple in Python?",
        key_points=(
            "A list can be changed after it is created",
            "A tuple cannot be changed",
            "A tuple of fixed values can be a dictionary key, and a list cannot",
        ),
        source="https://docs.python.org/3/tutorial/datastructures.html",
    ),
    CheckedQuestion(
        skill="Python",
        topic="Decorators, Context Managers & Exceptions",
        question="Why do people open files with a with statement in Python?",
        key_points=(
            "The file is closed automatically at the end of the block",
            "It is closed even if an error happens",
            "It is shorter than writing try and finally yourself",
        ),
        source="https://docs.python.org/3/tutorial/inputoutput.html",
    ),
    CheckedQuestion(
        skill="Python",
        topic="Decorators, Context Managers & Exceptions",
        question="How do you stop an error from crashing a Python program?",
        key_points=(
            "You put the code that can fail in a try block",
            "The except block runs when that error happens",
            "You catch a specific error, not every possible one",
        ),
        source="https://docs.python.org/3/tutorial/errors.html",
    ),
    CheckedQuestion(
        skill="FastAPI",
        topic="Pydantic & Path/Body Validation",
        question="What do type hints do for you in a FastAPI route?",
        key_points=(
            "FastAPI converts the data of the request to the declared type",
            "It checks the data and returns an error when it is wrong",
            "It builds the API documentation from the types",
        ),
        source="https://fastapi.tiangolo.com/python-types/",
    ),
    CheckedQuestion(
        skill="FastAPI",
        topic="Pydantic & Path/Body Validation",
        question="What is the difference between a path parameter and a query parameter?",
        key_points=(
            "A path parameter is a part of the URL path",
            "Query parameters come after the question mark in the URL",
            "A query parameter can be optional and have a default value",
        ),
        source="https://fastapi.tiangolo.com/tutorial/query-params/",
    ),
    CheckedQuestion(
        skill="FastAPI",
        topic="Dependency Injection & Routers",
        question="Why would you split a FastAPI app into several routers?",
        key_points=(
            "A router keeps related routes together in their own file",
            "The main app includes every router",
            "The routes of a router can share a prefix, tags and dependencies",
        ),
        source="https://fastapi.tiangolo.com/tutorial/bigger-applications/",
    ),
    CheckedQuestion(
        skill="Database Fundamentals",
        topic="SQL & Indexing",
        question="What is the difference between a primary key and a foreign key?",
        key_points=(
            "A primary key identifies each row, so it is unique",
            "A primary key cannot be null",
            "A foreign key must match a row in another table",
        ),
        source="https://www.postgresql.org/docs/current/ddl-constraints.html",
    ),
    CheckedQuestion(
        skill="Database Fundamentals",
        topic="SQL & Indexing",
        question="What does UNION do in SQL, and how is UNION ALL different?",
        key_points=(
            "UNION combines the rows of two queries into one result",
            "UNION removes duplicate rows from the result",
            "With UNION ALL every row stays, also the repeated ones",
        ),
        source="https://www.postgresql.org/docs/current/queries-union.html",
    ),
    CheckedQuestion(
        skill="Database Fundamentals",
        topic="Transactions & ACID",
        question="What do COMMIT and ROLLBACK do in a database?",
        key_points=(
            "COMMIT saves the changes of the transaction",
            "ROLLBACK cancels all the changes of the transaction",
            "Other users cannot see the changes before the commit",
        ),
        source="https://www.postgresql.org/docs/current/tutorial-transactions.html",
    ),
    CheckedQuestion(
        skill="HTTP and REST APIs",
        topic="HTTP Methods & Status Codes",
        question="What is the difference between a GET and a POST request?",
        key_points=(
            "GET only reads data and changes nothing on the server",
            "POST sends data to the server in the body of the request",
            "Sending the same POST twice can create the same thing twice",
        ),
        source="https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/POST",
    ),
    CheckedQuestion(
        skill="HTTP and REST APIs",
        topic="HTTP Methods & Status Codes",
        question="What do the status code groups 2xx, 4xx and 5xx tell a client?",
        key_points=(
            "2xx means that the request was successful",
            "4xx means an error in the request of the client",
            "5xx means an error on the server",
        ),
        source="https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status",
    ),
    CheckedQuestion(
        skill="HTTP and REST APIs",
        topic="REST API Design & Idempotency",
        question="HTTP is stateless. How does a website still know that you are logged in?",
        key_points=(
            "The server does not remember anything between two requests",
            "The browser sends a cookie with every request",
            "The cookie tells the server which session or user it is",
        ),
        source="https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies",
    ),
    CheckedQuestion(
        skill="Authentication and Authorization",
        topic="JWT & Bearer Authentication",
        question="What is inside a JSON Web Token (JWT)?",
        key_points=(
            "It has three parts: a header, a payload and a signature",
            "The payload holds claims about the user",
            "Anyone can read the payload, so it must not hold secrets",
        ),
        source="https://www.jwt.io/introduction",
    ),
    CheckedQuestion(
        skill="Authentication and Authorization",
        topic="Password Hashing & Storage",
        question="Why are passwords hashed and not encrypted?",
        key_points=(
            "Hashing goes one way, so the password cannot be read back",
            "Encrypted data can be decrypted to get the original password",
            "A thief cannot log in with a stolen hash",
        ),
        source="https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html",
    ),
    CheckedQuestion(
        skill="Authentication and Authorization",
        topic="JWT & Bearer Authentication",
        question="How does a website use a token after you log in?",
        key_points=(
            "The server checks the username and password and returns a token",
            "The client sends the token in the Authorization header of each request",
            "The token expires, and then the user has to log in again",
        ),
        source="https://fastapi.tiangolo.com/tutorial/security/first-steps/",
    ),
    CheckedQuestion(
        skill="Data Structures and Algorithms",
        topic="Data Structures & Complexity",
        question="When would you use a hash map instead of a list?",
        key_points=(
            "A hash map finds a value by its key very fast",
            "In a list you may have to look at every item to find one",
            "Each key in a hash map is unique",
        ),
        source="https://en.wikipedia.org/wiki/Associative_array",
    ),
    CheckedQuestion(
        skill="Data Structures and Algorithms",
        topic="Data Structures & Complexity",
        question="What is the difference between an array and a linked list?",
        key_points=(
            "An array gives direct access to any position",
            "In a linked list you follow the links from the start to reach an item",
            "Adding an item to a linked list does not move the other items",
        ),
        source="https://en.wikipedia.org/wiki/Linked_list",
    ),
    CheckedQuestion(
        skill="Data Structures and Algorithms",
        topic="Data Structures & Complexity",
        question="What does Big O notation tell you about an algorithm?",
        key_points=(
            "It shows how the time grows when the input gets bigger",
            "Constant factors are left out",
            "It is used to classify and compare algorithms",
        ),
        source="https://en.wikipedia.org/wiki/Big_O_notation",
    ),
)
