"""Run the Django answers. Needs Django and Django REST Framework installed."""

import json

import django
from django.conf import settings

order = []


def layer(name):
    def factory(get_response):
        def middleware(request):
            order.append(f"{name} in")
            response = get_response(request)
            order.append(f"{name} out")
            return response

        return middleware

    return factory


first, second = layer("first"), layer("second")

settings.configure(
    DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
    INSTALLED_APPS=["django.contrib.contenttypes", "django.contrib.auth"],
    MIDDLEWARE=["checks_django.first", "checks_django.second"],
    ROOT_URLCONF="checks_django",
    ALLOWED_HOSTS=["*"],
    DEBUG=True,
)

if __name__ == "__main__":
    import sys

    sys.modules["checks_django"] = sys.modules["__main__"]
    django.setup()

from django.db import connection, models  # noqa: E402
from django.http import HttpResponse  # noqa: E402
from django.urls import path  # noqa: E402

urlpatterns = [path("", lambda request: HttpResponse("ok"))]


class Product(models.Model):
    stock = models.IntegerField()
    saves = 0

    class Meta:
        app_label = "audit"

    def save(self, *args, **kwargs):
        Product.saves += 1
        super().save(*args, **kwargs)


def main() -> None:
    from django.db.models import F
    from django.test import Client
    from rest_framework import routers, serializers, viewsets

    results = {}
    with connection.schema_editor() as editor:
        editor.create_model(Product)

    class ProductSerializer(serializers.ModelSerializer):
        class Meta:
            model = Product
            fields = ["stock"]

    serializer = ProductSerializer(data={"stock": 3})
    try:
        _ = serializer.validated_data
        refused = False
    except AssertionError:
        refused = True
    results[37] = refused and serializer.is_valid() and serializer.validated_data["stock"] == 3

    class ProductViewSet(viewsets.ModelViewSet):
        queryset = Product.objects.all()
        serializer_class = ProductSerializer

    router = routers.SimpleRouter()
    router.register("products", ProductViewSet)
    actions = {a for url in router.urls for a in url.callback.actions.values()}
    results[38] = {"list", "create", "retrieve", "update", "destroy"} <= actions

    Client().get("/")
    results[39] = order == ["first in", "second in", "second out", "first out"]

    Product(id=1, stock=1).save()
    before = len(connection.queries)
    products = Product.objects.filter(stock__lt=500)
    lazy = len(connection.queries) == before
    list(products)
    results[40] = lazy and len(connection.queries) == before + 1

    Product.saves = 0
    for _ in range(2):
        Product.objects.filter(id=1).update(stock=F("stock") - 1)
    in_database = '"stock" - 1' in connection.queries[-1]["sql"]
    # Goes below zero and never calls save(), as the explanation says.
    results[41] = in_database and Product.objects.get(id=1).stock == -1 and Product.saves == 0
    print(json.dumps(results))


if __name__ == "__main__":
    main()
