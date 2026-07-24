# Static Files, Form Data, and File Uploads

## Serving static files

To serve static assets (HTML, CSS, JS, images) directly, mount a `StaticFiles` instance on
a path.

```python
from fastapi.staticfiles import StaticFiles

app.mount("/static", StaticFiles(directory="static"), name="static")
```

Now a file at `static/style.css` is served at the URL `/static/style.css`. Mounting means
that path and everything under it is handled entirely by the sub-application.

## Form data

To receive HTML form fields (sent as `application/x-www-form-urlencoded` rather than JSON),
declare parameters with `Form`. This requires the `python-multipart` package to be
installed.

```python
from fastapi import Form

@app.post("/login/")
def login(username: str = Form(), password: str = Form()):
    return {"username": username}
```

## File uploads

For uploaded files, use `UploadFile` with a `File` default. `UploadFile` is preferred over
`bytes` because it streams the file using a spooled temporary file, so large files do not
have to be held entirely in memory.

```python
from fastapi import File, UploadFile

@app.post("/upload/")
async def upload(file: UploadFile = File(...)):
    contents = await file.read()
    return {"filename": file.filename, "size": len(contents)}
```

`UploadFile` exposes attributes like `filename` and `content_type`, and async methods such
as `read`, `write`, `seek`, and `close`. File uploads also require `python-multipart`.
