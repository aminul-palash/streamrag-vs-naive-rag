# Structuring Larger Apps with APIRouter

As an application grows, keeping every endpoint in one file becomes unwieldy. FastAPI
provides `APIRouter` to split your path operations across multiple modules, like a
"mini FastAPI" you can include in the main app.

```python
# routers/users.py
from fastapi import APIRouter

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/")
def list_users():
    return [{"username": "alice"}]

@router.get("/{username}")
def get_user(username: str):
    return {"username": username}
```

```python
# main.py
from fastapi import FastAPI
from routers import users

app = FastAPI()
app.include_router(users.router)
```

- **`prefix`** is prepended to every path in the router, so the routes above become
  `/users/` and `/users/{username}`. The prefix must not end with a slash.
- **`tags`** group the router's endpoints together in the interactive documentation.
- You can also pass shared `dependencies` to the router so every route in it enforces, for
  example, the same authentication.

This keeps each domain (users, items, orders) in its own file while the main application
simply includes each router.
