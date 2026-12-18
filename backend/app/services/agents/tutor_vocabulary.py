"""The words and technologies that tell which skill a question is about.

Written by hand on purpose: everybody can read why a question was accepted.
"""

import re

from app.services.agents.words import key_words

# Words that are common in all software questions, so they never decide anything alone.
# "Async" is in Python, JavaScript and Rust, and "method" in HTTP and Java.
WEAK = key_words(
    "api async asynchronous thread software program programming code function method "
    "class object value data system server client service memory library framework "
    "error file user work time read write run start stop core high low design model "
    "type pattern change team history storage step handle handling manage management "
    "development developer fundamentals backend frontend application app tool computer "
    "language variable string number list item name 1 2 3 4 8 11 17 21 n o x"
)

_WEB = "endpoint route router url path body request response status"
# What people write when they ask about a skill, next to its own topics.
_WORDS = {
    "HTTP and REST APIs": f"{_WEB} http rest restful api header cookie idempotent idempotency post put "
    "patch get delete verb json cors payload pagination versioning stateless retry "
    "redirect created unauthorized forbidden conflict etag timeout webhook localhost",
    "Database Fundamentals": "table row column primary foreign key constraint normalization "
    "normal denormalize isolation deadlock rollback commit lock b-tree explain schema "
    "null group having union aggregate view trigger migration connection",
    "Authentication and Authorization": "login logout token session cookie credential "
    "bcrypt argon2 salt role permission refresh signature csrf xss sso 2fa mfa secret "
    "encrypt encryption key claim",
    "Caching": "eviction evict lru lfu stampede stale warm key expire jitter cdn etag "
    "invalidate write-through write-back penetration memory",
    "System Design": "architecture monolith microservice proxy circuit breaker failover "
    "latency throughput capacity sla cap redundancy shard discovery",
    "Scalability": "vertical sharding shard replica throughput latency stateless traffic "
    "load balancer autoscaling autoscale capacity queue pool",
    "Python": "tuple dict dictionary comprehension generator iterator iterate yield "
    "lambda mutable immutable gil pip venv import module package indentation init "
    "dunder inheritance args kwargs slice slicing dataclass",
    "FastAPI": f"{_WEB} depends dependency injection pydantic basemodel uvicorn starlette "
    "openapi swagger annotated middleware cors 422 decorator testclient response_model",
    "SQLAlchemy": "flush commit rollback engine mapped column select selectinload "
    "joinedload lazy backref alembic n+1 query expire identity unit",
    "Python Asynchronous Programming": "async asynchronous asyncio gather task create_task "
    "taskgroup semaphore timeout cancel gil threadpool thread aiohttp future",
    "Django & DRF": f"{_WEB} model template queryset admin migration settings signal token "
    "apiview modelserializer permission",
    "Django ORM": "queryset filter annotate aggregate exclude q f n+1 model foreignkey "
    "lazy prefetch_related select_related query atomic",
    "JavaScript": "hoisting const var scope callback arrow prototype json array "
    "map reduce spread undefined null nan equality strict dom fetch typeof async",
    "Node.js": "npm package require buffer stream cluster worker event emitter backpressure "
    "environment express thread async",
    "Express.js": f"{_WEB} middleware next app.use static req res helmet cors session",
    "Event Loop and Asynchronous Programming": "callback promise settimeout setimmediate "
    "nexttick timer queue starvation async asynchronous await thread worker",
    "Java": "jvm jdk jre garbage collector heap hashmap arraylist interface abstract "
    "inheritance polymorphism encapsulation override overload static synchronized "
    "thread lambda string immutable equals hashcode checked",
    "Spring Boot": f"{_WEB} annotation autowired component autoconfiguration starter actuator "
    "properties restcontroller configuration singleton scope aop",
    "JPA & Hibernate": "lazy eager entitymanager repository jpql persistence persist "
    "cascade flush dirty joincolumn onetomany manytoone n+1 session cache query",
    "Data Structures and Algorithms": "array linked list stack queue heap tree hash table "
    "binary recursion dynamic greedy notation complexity traversal bfs dfs trie "
    "pointer sliding window node edge algorithm index",
    "Git": "merge rebase stash clone push pull fetch remote head checkout conflict "
    "cherry-pick reset revert tag fork repository repo staging squash diff bisect "
    "gitignore detached",
    "Docker": "dockerfile registry tag entrypoint cmd copy expose mount bind daemon "
    "hub swarm image container kernel virtual machine healthcheck prune",
    "CI/CD": "runner workflow yaml job artifact stage environment canary blue green lint "
    "staging production deploy deployment pipeline",
    "Message Queues": "topic partition offset broker exchange dead letter acknowledge ack "
    "subscriber publish publisher redelivery duplicate exactly once lag group dlq "
    "idempotent",
}

_PYTHON = {
    "Python",
    "FastAPI",
    "SQLAlchemy",
    "Python Asynchronous Programming",
    "Django & DRF",
    "Django ORM",
}
_SCRIPT = {"JavaScript", "Node.js", "Express.js", "Event Loop and Asynchronous Programming"}
_JAVA = {"Java", "Spring Boot", "JPA & Hibernate"}
_STORES = {
    "Database Fundamentals", "SQLAlchemy", "Django ORM", "JPA & Hibernate", "Caching",
    "System Design", "Scalability",
}
_OPERATE = {"Docker", "CI/CD", "System Design", "Scalability"}

# Named technologies, and the skills they belong to. Any other skill needs one of its
# own words next to them: "What is a Docker volume?" is not about HTTP.
_TECHNOLOGIES: list[tuple[str, set[str]]] = [
    (r"rust|tokio|borrow checker|unpin", set()),
    (r"golang|goroutines?", set()),
    (r"c\+\+|c#|\.net|kotlin|swift|php|laravel|ruby|rails|scala|haskell|elixir", set()),
    (r"react|angular|vue|svelte|next\.?js|css|html|tailwind|usestate|useeffect", set()),
    (r"flutter|android|ios|unity|excel|photoshop", set()),
    (r"pandas|numpy|tensorflow|pytorch", {"Python"}),
    (r"python|flask|celery", _PYTHON),
    (r"fastapi|pydantic|starlette", {"FastAPI"}),
    (r"django|drf", {"Django & DRF", "Django ORM"}),
    (r"sqlalchemy|alembic", {"SQLAlchemy", "FastAPI"}),
    (r"javascript|typescript", _SCRIPT),
    (r"node(?:\.?js)?(?= |\?|$)", _SCRIPT | {"Data Structures and Algorithms"}),
    (r"express(?:\.?js)?", {"Express.js", "Node.js"}),
    (r"java|jvm", _JAVA),
    (r"spring|hibernate|jpa", {"Spring Boot", "JPA & Hibernate"}),
    (r"docker|dockerfile", _OPERATE),
    (r"kubernetes|k8s|terraform|ansible", _OPERATE),
    (r"git|github|gitlab|jenkins", {"Git", "CI/CD"}),
    (r"kafka|rabbitmq|sqs", {"Message Queues", "System Design", "Scalability"}),
    (r"redis|memcached", {"Caching", "Message Queues", "System Design", "Scalability"}),
    (r"postgres(?:ql)?|mysql|sqlite|mongodb|oracle", _STORES),
]
_NAMED = [
    (re.compile(rf"(?<![\w.]){'(?:' + names + ')'}(?!\w)", re.I), skills)
    for names, skills in _TECHNOLOGIES
]
# The only one that is an everyday word in small letters.
_NAMED.append((re.compile(r"\b(?:in|with|for|from|and|use) Go\b(?! )|\bGo (?:channel|routine)"), set()))

# Skills that people use from any language, so "in Go" does not change the subject.
_ANY_LANGUAGE = {
    "HTTP and REST APIs", "Database Fundamentals", "Authentication and Authorization",
    "Data Structures and Algorithms", "Git", "Docker", "CI/CD", "Message Queues",
} | _STORES - {"SQLAlchemy", "Django ORM", "JPA & Hibernate"}


def own_words(skill: str, topics: str) -> set[str]:
    """Return the words that show that a question is about the skill.

    Its name alone proves nothing: Java is an island and Python a snake.
    """
    written = key_words(_WORDS.get(skill, ""))
    # A weak word counts only where it is written down for the skill itself.
    return written | (key_words(topics) - key_words(skill) - WEAK)


def names_technology(question: str, skill: str) -> bool:
    """Say whether the question names the skill, or a technology that belongs to it."""
    if re.search(rf"(?<!\w){re.escape(skill)}(?!\w)", question, re.I):
        return True
    return any(skill in skills and name.search(question) for name, skills in _NAMED)


def is_about_another_technology(question: str, skill: str, words: set[str]) -> bool:
    """Say whether the question names a technology that the skill has nothing to do with.

    `words` are the skill's own words in the question.
    """
    if names_technology(question, skill):
        return False
    if not any(name.search(question) for name, _ in _NAMED):
        return False
    return skill not in _ANY_LANGUAGE or not words - WEAK
