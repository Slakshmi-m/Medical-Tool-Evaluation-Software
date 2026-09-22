"""Tests for app.controllers.health_controller."""

import unittest

from app import create_app


class TestHealthController(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_health_returns_200(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)

    def test_health_returns_status_ok(self):
        response = self.client.get("/health")
        self.assertEqual(response.get_json(), {"status": "ok"})


if __name__ == "__main__":
    unittest.main()
