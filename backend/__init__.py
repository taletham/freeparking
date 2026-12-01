#FreeParKing FastAPI backend. layered like the design doc says:
#  routes/        (controllers) receive HTTP requests and return JSON
#  services/      the rules: validation, rewards, check-ins, predictions...
#  repositories/  the only code that talks to the SQLite database
#run it with:  uvicorn backend.main:app --reload
