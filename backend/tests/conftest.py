"""Keep the offline suite away from developer databases."""
import atexit
import os
import tempfile

_test_directory = tempfile.TemporaryDirectory(prefix="kopeyka-tests-")
def cleanup():
    from backend.database.connection import engine
    engine.dispose()
    _test_directory.cleanup()

atexit.register(cleanup)
# Live MySQL runs are explicitly opt-in with TEST_DATABASE_URL.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or (
    "sqlite:///" + _test_directory.name.replace("\\", "/") + "/suite.db")
os.environ["ENVIRONMENT"] = "testing"
os.environ["JWT_SECRET"] = "test-only-key-with-more-than-thirty-two-characters"
