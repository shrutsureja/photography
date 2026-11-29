"""The production image has no development packages, so nothing in the app may need one to import."""

import subprocess
import sys

_IMPORT_EVERYTHING = """
import importlib
import pkgutil
import sys

# None makes the import fail, as it does where the package is not installed.
for name in ("mypy_boto3_s3", "boto3_stubs", "pytest", "testcontainers", "httpx2", "pyright", "ruff"):
    sys.modules[name] = None

import photo_api

for module in pkgutil.walk_packages(photo_api.__path__, "photo_api."):
    importlib.import_module(module.name)
"""


def test_every_module_imports_without_development_packages() -> None:
    result = subprocess.run([sys.executable, "-c", _IMPORT_EVERYTHING], capture_output=True, text=True)

    assert result.returncode == 0, result.stderr
