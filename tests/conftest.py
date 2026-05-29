import pytest
import os
from dotenv import load_dotenv

@pytest.fixture(scope="session", autouse=True)
def load_env_vars():
    """Load .env once for entire session"""
    load_dotenv()

@pytest.fixture(scope="function")
def memory_manager_token():
    """Provide token for each test"""
    load_dotenv()
    token = os.getenv("MEMORY_MANAGER_TOKEN")
    if not token:
        raise ValueError("MEMORY_MANAGER_TOKEN not set in .env")
    return token