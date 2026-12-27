from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

import starter
import utils


class DbPoolAndMiddlewareTests(unittest.TestCase):
    def tearDown(self) -> None:
        utils.close_db_pool()

    def test_health_endpoint_sets_observability_headers_and_pool_status(self) -> None:
        client = TestClient(starter.app)
        response = client.get("/health", headers={"X-Request-ID": "req-test-123"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("X-Request-ID"), "req-test-123")
        self.assertIn("X-Process-Time-Ms", response.headers)
        body = response.json()
        self.assertIn("db_pool", body)
        self.assertIn("retrieval_cache", body)
        # /health 不应触发数据库连接池或模型初始化
        self.assertFalse(body["db_pool"]["initialized"])
        self.assertFalse(body["resources_loaded"]["embeddings"])

    def test_db_pool_rolls_back_and_discards_broken_connection(self) -> None:
        fake_conn = MagicMock()
        fake_conn.closed = 0
        fake_conn.status = 2  # non-ready status
        fake_pool = MagicMock()
        fake_pool.getconn.return_value = fake_conn

        with patch.object(utils, "_get_pool", return_value=fake_pool):
            with self.assertRaises(RuntimeError):
                with utils.get_db_connection() as conn:
                    conn.cursor()
                    raise RuntimeError("query failed")

        fake_conn.rollback.assert_called_once()
        fake_pool.putconn.assert_called_once_with(fake_conn, close=False)

        # 连接意外断开时，putconn 应传 close=True 防止坏连接回池
        fake_pool.reset_mock()
        broken_conn = MagicMock()
        broken_conn.closed = 1
        fake_pool.getconn.return_value = broken_conn

        with patch.object(utils, "_get_pool", return_value=fake_pool):
            with utils.get_db_connection():
                pass

        fake_pool.putconn.assert_called_once_with(broken_conn, close=True)


if __name__ == "__main__":
    unittest.main()
