from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "create_manifest.py"
spec = importlib.util.spec_from_file_location("create_manifest", MODULE_PATH)
create_manifest = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(create_manifest)


class CreateManifestTests(unittest.TestCase):
    def test_service_debug_urls_use_gateway_host_port_override(self) -> None:
        urls = create_manifest.service_debug_urls({"GATEWAY_HOST_PORT": "18000"})

        self.assertEqual(urls["gateway"], "http://localhost:18000/debug/config")
        self.assertEqual(urls["service_a"], "http://localhost:8001/debug/config")
        self.assertEqual(urls["service_b"], "http://localhost:8002/debug/config")
