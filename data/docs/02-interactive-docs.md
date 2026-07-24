# Automatic Interactive API Documentation

One of FastAPI's signature features is that it generates interactive API documentation
automatically from your code, with no extra configuration.

FastAPI serves two documentation user interfaces out of the box:

- **Swagger UI** is available at the `/docs` path. It lets you explore every endpoint and
  send live requests from the browser.
- **ReDoc** is available at the `/redoc` path. It presents an alternative, read-oriented
  view of the same API.

Both interfaces are generated from the **OpenAPI schema**, which FastAPI builds
automatically and serves as JSON at the `/openapi.json` path. The OpenAPI schema is the
single source of truth: it describes your paths, parameters, request bodies, and response
models, all derived from your Python type hints and Pydantic models.

Because the documentation comes directly from your code, it stays in sync with your API
automatically. When you add a new endpoint or change a model, the docs update with no
extra work.

You can customise the documentation URLs or disable them. For example, passing
`docs_url=None` and `redoc_url=None` to the `FastAPI()` constructor disables the built-in
docs, which is common in production deployments.
