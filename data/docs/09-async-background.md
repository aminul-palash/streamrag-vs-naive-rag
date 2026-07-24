# Async, Concurrency, and Background Tasks

## async def vs def

FastAPI supports both `async def` and plain `def` path operation functions.

- If you write `async def`, your function runs directly on the main asynchronous event
  loop. Use this when you call libraries with `await`.
- If you write a plain `def`, FastAPI runs it in an **external threadpool** so that a
  blocking call inside it does not block the event loop.

The practical rule: if a library you call requires `await`, use `async def`. If you are
using a traditional blocking library (like many database drivers), a normal `def` is safe
and correct because FastAPI moves it off the event loop for you.

## Background tasks

A background task is work that should run **after** the response has been returned to the
client — for example sending a notification email or writing a log. You declare a
`BackgroundTasks` parameter and add work to it.

```python
from fastapi import BackgroundTasks, FastAPI

app = FastAPI()

def write_log(message: str):
    with open("log.txt", "a") as f:
        f.write(message)

@app.post("/send/")
def send(email: str, background_tasks: BackgroundTasks):
    background_tasks.add_task(write_log, f"sent to {email}\n")
    return {"message": "queued"}
```

The response is sent immediately, and `write_log` runs afterwards. Background tasks are
best for small, in-process work. For heavy or distributed jobs, use a dedicated task queue
such as Celery.
