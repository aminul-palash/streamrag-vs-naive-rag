# Request Body with Pydantic Models

To receive data in a request body — typically for POST, PUT, and PATCH requests — you
declare a **Pydantic model** and use it as a type hint on a function parameter.

```python
from pydantic import BaseModel
from fastapi import FastAPI

class Item(BaseModel):
    name: str
    price: float
    description: str | None = None
    is_offer: bool = False

app = FastAPI()

@app.post("/items/")
def create_item(item: Item):
    return {"name": item.name, "total": item.price}
```

FastAPI does all of the following from that single model declaration:

- **Reads** the request body as JSON.
- **Validates** the data — checking required fields and types. `name` and `price` are
  required because they have no default; `description` and `is_offer` are optional.
- **Converts** JSON types into Python types, giving you a fully typed `item` object with
  editor autocompletion.
- **Returns a 422** error with precise details if validation fails.
- **Documents** the model as a JSON Schema in the OpenAPI docs.

How FastAPI decides where a parameter comes from: if the type is a **singular type**
(`int`, `str`, `float`, `bool`), it is treated as a query parameter. If it is a **Pydantic
model**, it is treated as the request body. If the name is declared in the path, it is a
path parameter.

You can combine path parameters, query parameters, and a body in a single function, and
FastAPI recognises each one correctly.
