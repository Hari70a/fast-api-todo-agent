import time

from fastapi import FastAPI, Request
# from fastapi.exceptions import RequestValidationError
# from starlette.responses import JSONResponse

from database.db_engine import engine, Base
from routers.auth import auth_router
from routers.chat import chat_router
from routers.todos import todo_router
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from core.limiter import limiter

app = FastAPI()

app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "https://todo-assistant-ui.onrender.com"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)

@app.middleware("http")
async def measure_request_time(request: Request, call_next):
    start_time = time.perf_counter()

    response = await call_next(request)

    process_time = time.perf_counter() - start_time

    print(f"Request took {process_time:.4f} seconds")

    response.headers["X-Process-Time"] = str(process_time)

    return response

# Using the below handler, we can customize the JSONResponse
# @app.exception_handler(RequestValidationError)
# async def validation_exception_handler(
#     request: Request,
#     exc: RequestValidationError
# ):
#     return JSONResponse(
#         status_code=422,
#         content={
#             "success": False,
#             "message": "Validation failed",
#             "errors": exc.errors()
#         }
#     )

@app.get("/healthy")
def health_check():
    return { "status": "healthy" }

app.include_router(auth_router.router)
app.include_router(todo_router.router)
app.include_router(chat_router.router)