#starts the FreeParKing backend.
#
#  run it (from the project folder):   uvicorn backend.main:app --reload
#  then open http://127.0.0.1:8000/docs to see and try every endpoint

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from backend import config
from backend.errors import ServiceError
from backend.routes import (
    admin_routes, auth_routes, demo_routes, event_routes, lot_routes, reward_routes, sensor_routes, user_routes
)
from backend.services import scheduler
from database.database import init_db


@asynccontextmanager
async def lifespan(app):
    init_db() #create the database (with starting data) if it doesn't exist yet

    try:
        from prediction.model import load_model
        load_model() #load the random forest now so the first prediction is fast
    except (ImportError, FileNotFoundError) as error:
        print(f"[prediction] model not loaded: {error}")

    print(f"[freeparking] {'DEMO mode: simulated traffic' if config.DEMO_MODE else 'live mode: counts come from sensors'}, "
          f"sensor input {'on' if config.SENSOR_KEY else 'off (set FREEPARKING_SENSOR_KEY)'}")

    scheduler.start() #hourly backups, model retraining, session cleanup
    yield
    scheduler.stop()


app = FastAPI(
    title="FreeParKing API",
    description="Backend for the FreeParKing interactive parking system.",
    version="2.0",
    lifespan=lifespan,
)

#compress bigger responses: the app should still work on a throttled Fast 3G network (NFR-3.1.2)
app.add_middleware(GZipMiddleware, minimum_size=500)


@app.exception_handler(ServiceError)
async def handle_service_error(request: Request, error: ServiceError):
    #{"detail": "message for the user"} with the right status code
    return JSONResponse(status_code=error.status_code, content={"detail": error.message})


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, error: RequestValidationError):
    #wrong types in a request (like text where a number goes). keep the message simple for users
    return JSONResponse(status_code=422, content={"detail": "Please check the values you entered."})


for module in [auth_routes, user_routes, lot_routes, event_routes, reward_routes, admin_routes, sensor_routes]:
    app.include_router(module.router)

if config.DEMO_MODE:
    app.include_router(demo_routes.router)


@app.get("/", tags=["status"])
def status():
    #the app reads "demo" to know whether to show the demo account hint on the login page
    return {"status": "ok", "demo": config.DEMO_MODE, "docs": "/docs"}
