"""Isolated cloud packaging and credential-boundary checks; no Azure calls."""
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

AZURE = Path(__file__).resolve().parents[1] / "deployment/azure"


def load(name):
    spec = importlib.util.spec_from_file_location(name, AZURE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AzureDemoTests(unittest.TestCase):
    def test_portal_host_boundary(self):
        import os
        spec = importlib.util.spec_from_file_location("portal_security", AZURE.parents[1] / "booking_portal/security.py")
        security = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, {"PORTAL_SECRETS_FILE": str(AZURE / "nonexistent_test_secrets")}):
            spec.loader.exec_module(security)
        host = "rahhal.belgiumcentral.cloudapp.azure.com"
        self.assertTrue(security.is_allowed_host("localhost:8090", 8090))
        self.assertTrue(security.is_allowed_host("127.0.0.1:8090", 8090))
        self.assertFalse(security.is_allowed_host(host, 8090))
        self.assertTrue(security.is_allowed_host(host, 8090, host))
        for invalid in ("", host + ".evil.example", "evil.example", host + ":1234"):
            self.assertFalse(security.is_allowed_host(invalid, 8090, host))
        self.assertFalse(security.is_allowed_host("", 8090))

    def test_stop_guard_thresholds(self):
        from datetime import datetime, timezone
        module = load("stop_guard")
        before = datetime(2026, 12, 7, 20, 59, tzinfo=timezone.utc)
        at_daily_stop = datetime(2026, 12, 7, 21, 4, tzinfo=timezone.utc)
        after_window = datetime(2026, 12, 7, 21, 5, tzinfo=timezone.utc)
        self.assertFalse(module.should_stop(14399, before))
        self.assertTrue(module.should_stop(14400, before))
        self.assertTrue(module.should_stop(1, at_daily_stop))
        self.assertFalse(module.should_stop(1, after_window))

    def test_credentials_are_not_logged_or_overwritten(self):
        module = load("configure_demo")
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            with patch.object(module.subprocess, "run") as docker, redirect_stdout(io.StringIO()) as log:
                docker.return_value.stdout = "$2a$14$testhash"
                module.configure("rahhal.westeurope.cloudapp.azure.com", target)
            access = (target / "demo_access.txt").read_bytes()
            env = (target / "azure.env").read_bytes()
            self.assertIn(b"DEMO_PASSWORD_HASH='$2a$14$testhash'", env)
            self.assertNotIn("testhash", log.getvalue())
            for line in access.decode().splitlines():
                if "password:" in line.lower():
                    self.assertNotIn(line.split(": ", 1)[1], log.getvalue())
            with patch.object(module.subprocess, "run") as docker:
                with self.assertRaises(FileExistsError):
                    module.configure("rahhal.westeurope.cloudapp.azure.com", target)
                docker.assert_not_called()
            self.assertEqual(access, (target / "demo_access.txt").read_bytes())
            self.assertEqual(env, (target / "azure.env").read_bytes())

    def test_invalid_host_is_rejected_before_running_docker(self):
        module = load("configure_demo")
        with patch.object(module.subprocess, "run") as docker:
            for host in ("localhost", "http://example.com", "x.azure.com\nmalicious", "x.cloudapp.azure.com;id"):
                with self.assertRaises(ValueError):
                    module.configure(host, Path("unused"))
            docker.assert_not_called()

    def test_bundle_boundary_and_manifest(self):
        module = load("prepare_bundle")
        # Real source selection; Talend export is deliberately required for deployment.
        if not (module.COMPONENT / "outputs/talend_build/lib/routines.jar").is_file():
            self.skipTest("Actual Studio export unavailable; cannot verify deployment bundle")
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "demo.tar.gz"
            with redirect_stdout(io.StringIO()):
                module.build_bundle(output)
            with tarfile.open(output) as archive:
                names = archive.getnames()
                self.assertIn("booking_portal/server.py", names)
                self.assertIn("deployment/azure/compose.azure.yml", names)
                self.assertIn("outputs/talend_build/lib/routines.jar", names)
                for name in names:
                    self.assertFalse(Path(name).is_absolute())
                    self.assertNotIn("..", Path(name).parts)
                    self.assertNotIn(".env", Path(name).name)
                    self.assertNotIn("demo_access", name)
                    self.assertFalse(name.startswith("airflow/logs/"))
                    if name.startswith("outputs/"):
                        self.assertTrue(name.startswith("outputs/talend_build/"))
                        self.assertTrue(name.endswith(".jar"))
                manifest = json.load(archive.extractfile("deployment_manifest.json"))
                import hashlib
                for entry in manifest:
                    data = archive.extractfile(entry["path"]).read()
                    self.assertEqual(entry["sha256"], hashlib.sha256(data).hexdigest())
                    self.assertEqual(entry["bytes"], len(data))
                    if entry["path"].endswith(".sh"):
                        self.assertNotIn(b"\r\n", data)
            original = output.read_bytes()
            with self.assertRaises(FileExistsError):
                module.build_bundle(output)
            self.assertEqual(original, output.read_bytes())


if __name__ == "__main__":
    unittest.main()
