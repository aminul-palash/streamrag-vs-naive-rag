# Path Parameters

You declare path parameters using the same syntax as Python format strings, inside the
route decorator. The value from the URL is passed to your function argument of the same
name.

```python
@app.get("/items/{item_id}")
def read_item(item_id: int):
    return {"item_id": item_id}
```

By adding the type hint `item_id: int`, FastAPI does two things:

1. **Conversion:** the string from the URL is parsed into a Python `int`. A request to
   `/items/3` gives you the integer `3`, not the string `"3"`.
2. **Validation:** if the value cannot be parsed as an `int` (for example `/items/foo`),
   FastAPI returns an HTTP **422 Unprocessable Entity** error with a clear JSON message,
   automatically. You do not write any validation code.

**Order matters.** Because paths are evaluated in order, a fixed path must be declared
before a variable one that could also match it. Declare `/users/me` before
`/users/{user_id}`; otherwise `/users/me` would be captured by the variable route with
`user_id = "me"`.

For a fixed set of allowed values, use a Python `Enum` as the type. FastAPI validates that
the incoming value is one of the enum members and documents the allowed values.

To capture a path that itself contains slashes (like a file path), use the `:path`
converter: `@app.get("/files/{file_path:path}")`.
