from fastapi.testclient import TestClient
from src.main import app
import traceback

client = TestClient(app)
try:
    response = client.post('/api/v1/auth/login', data={'username': 'admin', 'password': 'secret'})
    print(response.status_code)
    print(response.text)
except Exception:
    traceback.print_exc()
