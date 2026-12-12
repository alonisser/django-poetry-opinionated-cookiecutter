from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import path, reverse
from rest_framework.response import Response
from rest_framework.views import APIView

from {{cookiecutter.__project_slug}}.urls import urlpatterns as project_urlpatterns


class WhoAmIView(APIView):
    """An API view with the project's default authentication and permissions."""

    def get(self, request):
        return Response({"username": request.user.get_username()})


urlpatterns = [
    *project_urlpatterns,
    path("whoami/", WhoAmIView.as_view(), name="whoami"),
]

PASSWORD = "correct-horse-battery-staple"


# LoginRequiredMiddleware guards every non-API view; API views authenticate with JWT instead.
@override_settings(ROOT_URLCONF=__name__)
class JwtAuthenticationTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_user(username="api-user", password=PASSWORD)

    def test_a_token_from_the_token_endpoint_authenticates_api_requests(self):
        token = self.client.post(
            reverse("api-token-obtain-pair"),
            {"username": "api-user", "password": PASSWORD},
        ).json()["access"]

        response = self.client.get(
            reverse("whoami"), headers={"Authorization": f"Bearer {token}"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"username": "api-user"})

    def test_an_api_request_without_a_token_gets_401_not_a_login_redirect(self):
        response = self.client.get(reverse("whoami"))

        self.assertEqual(response.status_code, 401)
