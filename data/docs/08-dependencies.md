# Dependency Injection with Depends

FastAPI has a powerful, simple dependency injection system. A **dependency** is just a
function (or other callable) whose result FastAPI computes and injects into your path
operation. You declare it with `Depends`.

```python
from fastapi import Depends, FastAPI

app = FastAPI()

def common_parameters(q: str | None = None, skip: int = 0, limit: int = 100):
    return {"q": q, "skip": skip, "limit": limit}

@app.get("/items/")
def read_items(commons: dict = Depends(common_parameters)):
    return commons
```

FastAPI calls `common_parameters` for you, resolves its own parameters (here, query
parameters), and passes the returned value in as `commons`.

Why this matters:

- **Shared logic:** authentication, pagination, and database sessions can be written once
  and reused across many endpoints.
- **Nested dependencies:** a dependency can itself depend on other dependencies, and
  FastAPI resolves the whole graph, caching each dependency once per request by default.
- **Documentation and validation:** parameters declared inside a dependency still appear in
  the OpenAPI docs and are validated normally.

## Dependencies with yield (setup and teardown)

A dependency can `yield` instead of `return`. Code before the `yield` runs as setup; code
after it runs as teardown after the response is sent. This is the standard pattern for
opening and reliably closing a database session:

```python
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```
