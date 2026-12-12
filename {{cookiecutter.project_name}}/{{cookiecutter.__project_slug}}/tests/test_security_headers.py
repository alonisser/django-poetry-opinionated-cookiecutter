from django.test import SimpleTestCase
from django.urls import reverse


class ContentSecurityPolicyTests(SimpleTestCase):
    def test_policy_is_reported_not_enforced(self):
        response = self.client.get(reverse("healthcheck"))

        self.assertEqual(
            response.headers["Content-Security-Policy-Report-Only"],
            "default-src 'self'",
        )
        self.assertNotIn("Content-Security-Policy", response.headers)
