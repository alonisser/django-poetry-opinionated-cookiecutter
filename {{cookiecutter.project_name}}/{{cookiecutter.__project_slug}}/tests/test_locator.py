from django.test import SimpleTestCase, override_settings

from {{cookiecutter.__project_slug}}.locator import ServiceLocator


class ServiceLocatorEnvironmentTest(SimpleTestCase):
    def test_tests_run_in_the_testing_environment(self):
        self.assertTrue(ServiceLocator.is_testing())

    @override_settings(ENVIRONMENT_NAME="Production")
    def test_other_environments_are_not_testing(self):
        self.assertFalse(ServiceLocator.is_testing())
