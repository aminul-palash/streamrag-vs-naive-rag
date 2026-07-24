# Middleware and CORS

## Middleware

Middleware is code that runs for **every** request before it reaches your path operation,
and again for every response before it is sent. It is the right place for cross-cutting
concerns such as timing, logging, or adding a header to all responses.

```python
import time
from fastapi import FastAPI, Request

app = FastAPI()

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time"] = str(time.perf_counter() - start)
    return response
```

`call_next` passes the request onward and returns the response.

## CORS (Cross-Origin Resource Sharing)

A browser blocks JavaScript on one origin from calling an API on a different origin unless
the API opts in with CORS headers. An **origin** is the combination of protocol, domain,
and port, so `http://localhost:3000` and `http://localhost:8000` are different origins.

Enable CORS with `CORSMiddleware`:

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

`allow_origins` is the list of origins permitted to make cross-origin requests. Use
specific origins in production rather than `["*"]`, especially when
`allow_credentials=True`.
