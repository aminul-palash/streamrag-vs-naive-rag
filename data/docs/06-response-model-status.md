# Response Models and Status Codes

## Response model

You can declare the shape of the response using the `response_model` parameter on the path
operation decorator, or as the function's return type annotation.

```python
@app.post("/items/", response_model=Item)
def create_item(item: Item):
    return item
```

The response model is used to **validate and filter** the outgoing data. A key use is
security: if you accept a `UserIn` model that contains a password but declare
`response_model=UserOut` (which has no password field), FastAPI strips the password from
the response automatically. Any field in the returned object that is not in the response
model is removed.

## Status codes

By default, FastAPI returns HTTP **200 OK** for a successful response. You can change this
with the `status_code` parameter:

```python
from fastapi import status

@app.post("/items/", status_code=status.HTTP_201_CREATED)
def create_item(item: Item):
    return item
```

The `fastapi.status` module provides named constants such as `HTTP_201_CREATED`,
`HTTP_204_NO_CONTENT`, and `HTTP_404_NOT_FOUND`, so you do not have to remember the raw
numbers. Using `201 Created` for successful resource creation is a common convention.
