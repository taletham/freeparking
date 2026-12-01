#starts the FreeParKing backend.
#
#  run it (from the project folder):   uvicorn backend.main:app --reload
#  then open http://127.0.0.1:8000/docs to see and try every endpoint

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.errors import ServiceError
from backend.routes import (
    admin_routes, auth_routes, demo_routes, event_routes, lot_routes, reward_routes, user_routes
)
from database.database import init_db


@asynccontextmanager
async def lifespan(app):
    init_db() #create the database (with starting data) if it doesn't exist yet

    try:
        from prediction.model import load_model
        load_model() #load the random forest now so the first prediction is fast
    except (ImportError, FileNotFoundError) as error:
        print(f"[prediction] model not loaded: {error}")

    yield


app = FastAPI(
    title="FreeParKing API",
    description="Backend for the FreeParKing interactive parking system.",
    version="1.0",
    lifespan=lifespan,
)


@app.exception_handler(ServiceError)
async def handle_service_error(request: Request, error: ServiceError):
    #{"detail": "message for the user"} with the right status code
    return JSONResponse(status_code=error.status_code, content={"detail": error.message})


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, error: RequestValidationError):
    #wrong types in a request (like text where a number goes). keep the message simple for users
    return JSONResponse(status_code=422, content={"detail": "Please check the values you entered."})


for module in [auth_routes, user_routes, lot_routes, event_routes, reward_routes, admin_routes, demo_routes]:
    app.include_router(module.router)


@app.get("/", tags=["status"])
def status():
    return {"status": "ok", "docs": "/docs"}
