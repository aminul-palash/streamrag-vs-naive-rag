# Query Parameters

When you declare function parameters that are **not** part of the path, FastAPI
interprets them as **query parameters** — the key-value pairs after the `?` in a URL.

```python
@app.get("/items/")
def read_items(skip: int = 0, limit: int = 10):
    return {"skip": skip, "limit": limit}
```

A request to `/items/?skip=20&limit=5` gives `skip=20` and `limit=5`.

- **Defaults make a parameter optional.** Because `skip` and `limit` have default values,
  the client can omit them. `/items/` uses `skip=0` and `limit=10`.
- **A parameter with no default is required.** If the client omits a required query
  parameter, FastAPI returns a **422** error explaining that the field is required.
- **Types are converted and validated** exactly like path parameters. `skip: int` means a
  non-numeric value produces a 422.
- **Optional with no default value:** declare the type as `str | None = None` to allow the
  parameter to be absent, defaulting to `None`.

For richer validation and metadata, wrap the parameter with `Query`:

```python
from fastapi import Query

@app.get("/items/")
def read_items(q: str | None = Query(default=None, max_length=50)):
    return {"q": q}
```

`Query` lets you set constraints such as `min_length`, `max_length`, and `pattern`, and
add a `title` and `description` that appear in the generated documentation.
