from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import time
import uuid
import re

app = FastAPI()

ALLOWED_ORIGIN = "https://dash-nkxtvj.example.com"
YOUR_EMAIL = "gopiksree2005@gmail.com"

# Use FastAPI's built-in CORS middleware — this is the standard way
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ALLOWED_ORIGIN],
    allow_credentials=False,
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def add_headers(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    response.headers["X-Request-ID"] = str(uuid.uuid4())
    response.headers["X-Process-Time"] = f"{time.time() - start:.6f}"
    return response


def extract_numbers(values_str):
    return [int(x) for x in re.findall(r'-?\d+', values_str)]


@app.get("/stats")
async def stats(values: str):
    nums = extract_numbers(values)

    if not nums:
        return JSONResponse(content={"error": "no valid numbers"}, status_code=400)

    return JSONResponse(content={
        "email": YOUR_EMAIL,
        "count": len(nums),
        "sum": sum(nums),
        "min": min(nums),
        "max": max(nums),
        "mean": sum(nums) / len(nums)
    })