import os
import sys
from pathlib import Path

# Add src to path for Vercel
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Import the FastAPI app
from src.main import app

# Export for Vercel serverless functions
application = app
