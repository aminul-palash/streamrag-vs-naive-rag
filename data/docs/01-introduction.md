# FastAPI: Introduction and Overview

FastAPI is a modern, high-performance web framework for building APIs with Python,
based on standard Python type hints. It was created by Sebastián Ramírez (known online
as tiangolo) and first released in December 2018.

FastAPI is built on two foundational libraries:

- **Starlette** handles the web parts: routing, requests, responses, and the ASGI layer.
- **Pydantic** handles the data parts: validation, serialization, and settings management.
  FastAPI uses Pydantic v2.

Key features:

- **Fast:** performance is on par with NodeJS and Go, thanks to Starlette and Pydantic.
- **Type hints:** you declare parameter and body types with standard Python type hints,
  and FastAPI uses them for data conversion, validation, and documentation.
- **Automatic docs:** interactive API documentation is generated automatically.
- **Standards-based:** built on the open standards OpenAPI (for the API schema) and
  JSON Schema (for the data models).

A minimal FastAPI application looks like this:

```python
from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def read_root():
    return {"Hello": "World"}
```

You run this application with an ASGI server such as Uvicorn:

```bash
uvicorn main:app --reload
```

The `--reload` flag restarts the server automatically when code changes, and should only
be used during development.
