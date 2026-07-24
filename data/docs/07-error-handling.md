# Handling Errors

To return an HTTP error response to the client, you raise an `HTTPException`.

```python
from fastapi import FastAPI, HTTPException

app = FastAPI()
items = {"foo": "The Foo Wrestlers"}

@app.get("/items/{item_id}")
def read_item(item_id: str):
    if item_id not in items:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"item": items[item_id]}
```

Important points:

- You **raise** `HTTPException` (with the `raise` keyword); you do not return it.
- `status_code` sets the HTTP status of the error response — for example `404` for
  "not found".
- `detail` is the message sent back to the client. It can be a string, or any JSON-
  serialisable object such as a dict or list.
- You can add custom response headers with the optional `headers` parameter.

For validation errors on incoming data, you do **not** raise anything yourself. FastAPI
catches invalid request data automatically and returns a **422 Unprocessable Entity**
response describing exactly which field failed and why.

You can also define **custom exception handlers** with the `@app.exception_handler(...)`
decorator to control how a given exception type is turned into a response — for example,
to convert a domain-specific exception into a consistent JSON error shape.
