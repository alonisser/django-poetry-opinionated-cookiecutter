from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.utils import timezone

from {{cookiecutter.__project_slug}}.middleware import TimezoneMiddleware


class TimezoneMiddlewareTest(SimpleTestCase):
    def _active_timezone_during_request(self):
        seen = {}

        def view(request):
            seen["name"] = timezone.get_current_timezone_name()
            return HttpResponse()

        TimezoneMiddleware(view)(RequestFactory().get("/"))
        return seen["name"]

    @override_settings(USER_TZ="America/New_York")
    def test_activates_the_configured_user_timezone(self):
        self.assertEqual(self._active_timezone_during_request(), "America/New_York")

    def test_defaults_to_jerusalem(self):
        self.assertEqual(self._active_timezone_during_request(), "Asia/Jerusalem")
