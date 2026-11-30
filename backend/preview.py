"""Start direct simulation preview. API keys are isolated per browser session."""

from pathlib import Path
import os

root = Path(__file__).resolve().parent.parent
os.environ["DEVICE_MODE"] = "simulation"
os.environ["DIRECT_GROQ_SETUP"] = "1"
os.environ["OPERATOR_TOKEN"] = ""
os.chdir(root)
os.execvpe(
    "python",
    [
        "python",
        "-m",
        "uvicorn",
        "backend.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
    ],
    os.environ,
)
