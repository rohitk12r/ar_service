from dotenv import load_dotenv
from fastapi import FastAPI
import uvicorn
from starlette.middleware.cors import CORSMiddleware

from src.api.ar_process_api import router as ar_process_api

app = FastAPI(
    title="AR Automation API",
    description="Backend API for AR Automation",
    version="1.0.0"
)
load_dotenv()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -- Include Routes for API --
app.include_router(ar_process_api)

if __name__ == "__main__":
    uvicorn.run(app, host = "0.0.0.0", port = 8001, log_level = "info")