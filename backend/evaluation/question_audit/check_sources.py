"""Look for each documented answer on an official or well-known page.

Prints JSON: question number -> whether the page still contains the statement.
Only a pattern is kept here, not the page's text. A match shows that the page
says it. A person should still read the page.
"""

import html
import json
import re
import sys
import urllib.request

# Ids starting with O are the original questions.
SOURCES: dict[str, list[tuple[str, str]]] = {
    "1": [("https://www.rfc-editor.org/rfc/rfc9110.html", r"204 \(No Content\) status code if the action has been enacted")],
    "2": [("https://www.rfc-editor.org/rfc/rfc9110.html", r"If-Match is most often used .{0,80}state-changing methods.{0,200}lost update")],
    "3": [("https://docs.stripe.com/api/idempotent_requests", r"safely retry(ing)? requests without accidentally performing the same operation twice")],
    "7": [("https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html", r"Authorization .{0,80}distinct from authentication")],
    "8": [("https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html", r"salt.{0,400}(rainbow tables|pre-?comput)")],
    "11": [("https://learn.microsoft.com/en-us/azure/architecture/patterns/cache-aside", r"invalidat\w+ the (corresponding )?(item|entry|data).{0,40}cache")],
    "13": [("https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html", r"routes? requests only to (the )?healthy targets")],
    "14": [("https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/", r"jitter.{0,200}(random|spread)")],
    "15": [("https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker", r"Open.{0,60}request from the application fails immediately")],
    "16": [("https://learn.microsoft.com/en-us/azure/architecture/best-practices/auto-scaling", r"Horizontal scaling.{0,80}adding or removing instances")],
    "17": [("https://www.postgresql.org/docs/current/runtime-config-connection.html", r"maximum number of concurrent connections.{0,80}default is typically 100")],
    "18": [("https://learn.microsoft.com/en-us/azure/architecture/patterns/sharding", r"(sequential|most recent|current|recent).{0,300}hot ?spot|hot ?spot.{0,300}(recent|sequential|date)")],
    "36": [("https://docs.python.org/3/library/asyncio-task.html", r"event loop only keeps weak references to tasks")],
    "42": [("https://docs.djangoproject.com/en/5.2/howto/writing-migrations/", r"null=True.{0,1500}(populate|unique)")],
    "53": [("https://docs.libuv.org/en/v1.x/threadpool.html", r"default size is 4")],
    "55": [("https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html", r"== may be used to compare references of type String.{0,120}same String object")],
    "56": [("https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/package-summary.html", r"[Ii]ntermediate operations.{0,200}always lazy")],
    "57": [("https://docs.oracle.com/javase/tutorial/essential/concurrency/interfere.html", r"c\+\+ can be decomposed into three steps"), ("https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html", r"volatile")],
    "58": [("https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html", r"singleton.{0,20}\(Default\)")],
    "59": [("https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html", r"@RequestBody in combination with jakarta\.validation\.Valid")],
    "60": [("https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html", r"singleton scope for stateless beans")],
    "61": [("https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/OneToMany.html", r"Default: *jakarta\.persistence\.FetchType\.LAZY")],
    "62": [("https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/LazyInitializationException.html", r"access unfetched data outside (of )?a session context|outside the context of an open")],
    "63": [("https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html", r"self-invocation.{0,200}does not lead to an actual transaction")],
    "64": [("https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Stack.html", r"last-in-first-out")],
    "77": [("https://docs.docker.com/engine/network/port-publishing/", r"-p 8080:80.{0,60}Map port 8080 on the Docker host to TCP port 80")],
    "78": [("https://docs.docker.com/build/cache/", r"layer changes.{0,120}(all other layers that come after|layers that come after)")],
    "79": [("https://docs.docker.com/compose/how-tos/networking/", r"(discoverable|reachable).{0,120}(service('s)? name|hostname)")],
    "80": [("https://docs.docker.com/build/building/multi-stage/", r"leaving behind everything you don.t want in the final image")],
    "81": [("https://docs.docker.com/engine/storage/", r"doesn.t persist when (that|the) container (no longer exists|is destroyed|is removed)|(deleted|lost) when the container is (deleted|removed|destroyed)")],
    "82": [("https://martinfowler.com/articles/continuousIntegration.html", r"verified by an automated build")],
    "83": [("https://martinfowler.com/bliki/ContinuousDelivery.html", r"Continuous Deployment means that every change.{0,120}automatically")],
    "84": [("https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html", r"[Ss]ecrets should never be hardcoded")],
    "85": [("https://martinfowler.com/bliki/BlueGreenDeployment.html", r"rapid way to rollback|switch the router back")],
    "86": [("https://12factor.net/build-release-run", r"strict separation between the build, release, and run stages")],
    "87": [("https://martinfowler.com/bliki/ParallelChange.html", r"expand.{0,40}migrate.{0,40}contract")],
    "88": [("https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling", r"(even when|even if|whether or not) the service (isn.t|is not|is) .{0,40}available")],
    "89": [("https://www.rabbitmq.com/docs/confirms", r"any delivery \(message\) that was not acked is automatically requeued|not acked is automatically requeued")],
    "90": [("https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html", r"[Dd]esign your applications to be idempotent")],
    "91": [("https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html", r"maxReceiveCount.{0,200}dead-letter queue|dead-letter queue.{0,200}(aren.t|not) (processed|consumed) successfully")],
    "92": [("https://kafka.apache.org/41/getting-started/introduction/", r"same event key.{0,120}same partition"), ("https://kafka.apache.org/intro", r"same event key.{0,120}same partition")],
    "93": [("https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html", r"each partition is assigned to exactly one consumer in the group"), ("https://kafka.apache.org/40/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html", r"each partition is assigned to exactly one consumer in the group")],
    "9": [("https://www.rfc-editor.org/rfc/rfc7009.html", r"short-lived access tokens.{0,250}refresh tokens")],
    "76": [("https://docs.docker.com/reference/cli/docker/container/create/", r"creates a new container from the specified image")],
    "O1": [("https://www.rfc-editor.org/rfc/rfc9110.html", r"201 \(Created\) status code indicates that the request has been fulfilled and has resulted in one or more new resources being created")],
    "O2": [("https://www.rfc-editor.org/rfc/rfc9110.html", r"PUT, DELETE, and safe request methods are idempotent")],
    "O3": [("https://www.rfc-editor.org/rfc/rfc9110.html", r"403 \(Forbidden\) status code indicates that the server understood the request but refuses to fulfill it")],
    "O7": [("https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html", r"slow hashing algorithms such as Argon2id, bcrypt")],
    "O10": [("https://learn.microsoft.com/en-us/azure/architecture/patterns/cache-aside", r"isn.t in the cache, the application retrieves it from the data store and adds it to the cache")],
    "O11": [("https://learn.microsoft.com/en-us/azure/architecture/patterns/cache-aside", r"don.t make the expiration period so long that the cached data becomes stale")],
    "O12": [("https://en.wikipedia.org/wiki/Cache_stampede", r"cascading failure that can occur when massively parallel computing systems with caching")],
    "O13": [("https://nginx.org/en/docs/http/load_balancing.html", r"Load balancing across multiple application instances")],
    "O14": [("https://www.rfc-editor.org/rfc/rfc6585.html", r"429 status code indicates that the user has sent too many requests in a given amount of time")],
    "O15": [("https://learn.microsoft.com/en-us/azure/architecture/best-practices/background-jobs", r"minimizes load on the application UI, which improves availability and reduces interactive response times")],
    "O16": [("https://12factor.net/processes", r"processes are stateless and share-nothing")],
    "O17": [("https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ReadRepl.html", r"read-heavy")],
    "O18": [("https://www.postgresql.org/docs/current/hot-standby.html", r"eventually consistent")],
    "O45": [("https://expressjs.com/en/guide/migrating-5.html", r"handlers that return rejected promises are now handled")],
    "O49": [("https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HashSet.html", r"constant time performance for the basic operations")],
    "O50": [("https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Object.html", r"If two objects are equal according to the equals method, then calling the hashCode method on each of the two objects must produce the same integer result")],
    "O51": [("https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html", r"retrieval operations do not entail locking")],
    "O52": [("https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/bind/annotation/RestController.html", r"itself annotated with @Controller and @ResponseBody")],
    "O53": [("https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-collaborators.html", r"generally advocates constructor injection.{0,90}immutable objects")],
    "O54": [("https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/bind/annotation/RestControllerAdvice.html", r"combines @ControllerAdvice with @ResponseBody.{0,120}exception handler methods")],
    "O55": [("https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/Entity.html", r"Specifies that the class is an entity")],
    "O56": [("https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html", r"rollback only in the case of runtime, unchecked exceptions")],
    "O57": [("https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/ManyToOne.html", r"Default: *jakarta\.persistence\.FetchType\.EAGER")],
}  # fmt: skip


def read(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    page = urllib.request.urlopen(request, timeout=30).read().decode("utf-8", "replace")
    page = re.sub(r"(?s)<(script|style).*?</\1>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))


def main() -> None:
    show = "--show" in sys.argv
    found = {}
    for number, sources in SOURCES.items():
        found[number] = None
        for url, pattern in sources:
            try:
                match = re.search(pattern, re.sub(r" ([.,;)])", r"\1", read(url)))
            except Exception as exc:  # A page that moved is simply not evidence.
                print(number, url, exc, file=sys.stderr)
                continue
            if match:
                found[number] = url
                if show:
                    print(number, "|", match.group()[:200], file=sys.stderr)
                break
    print(json.dumps(found))


if __name__ == "__main__":
    main()
