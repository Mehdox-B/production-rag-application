# mini-rag

This is a full implementation of the RAG model for question answering in a real production application.

## Requirements

- Python 3.8 or later

#### Install Python using MiniConda

1) Download and install MiniConda from [here](https://docs.anaconda.com/free/miniconda/#quick-command-line-install)
2) Create a new environment using the following command:
```bash
$ conda create -n mini-rag python=3.8
```
3) Activate the environment:
```bash
$ conda activate mini-rag
```
## Installation

### Install the required packages

```bash
$ pip install -r requirements.txt
```

### Setup the environment variables

```bash
$ cp .env.example .env.dev
```

Set your environment variables in the `.env` file. Like `OPENAI_API_KEY` value.

## Run the FastAPI server

```bash
$ uvicorn main:app --reload --host 0.0.0.0 --port 5000
```

## Demonstrate the upload error logger (Linux)

This exercise explains the role of this line in `src/routes/data.py`:

```python
logger.error(f"Error while uploading file : {e}")
```

Upload a valid, small text file into a dedicated project directory that is readable but not writable. The file passes validation and receives a generated filename, but the server cannot open the destination for writing. This raises `PermissionError` inside the upload handler's `try` block and runs the logger in `except Exception as e`.

Use a local development server running as your normal Linux user. Run both terminals as that same user, without `sudo`; a server running as root may bypass the permission restriction. This exercise only changes permissions on a new, empty demo directory.

### 1. Start the server and keep its terminal visible

From the repository root, in terminal A:

```bash
conda activate mini-rag
cd src
uvicorn main:app --reload --host 127.0.0.1 --port 5000 --log-level info
```

Ensure `src/.env.dev` already contains the required settings and that `FILE_ALLOWED_EXTENSIONS_TYPES` includes `"text/plain"`. The tiny file below must also fit within `FILE_MAX_SIZE_MB`. Running from `src` lets the existing configuration find `.env.dev`.

The handler uses `logging.getLogger(name='uvicorn.error')`. Uvicorn configures that logger, so its error messages appear in terminal A. `--log-level info` includes ERROR messages; debug logging is not required. This line does not configure a persistent log file.

### 2. Create a valid input and a dedicated project folder

In terminal B, activate the same environment and change into the repository's `src` directory. Keep this terminal open: later commands use its variables.

```bash
conda activate mini-rag
cd /path/to/mini-rag/src

UPLOAD_DEMO_INPUT_DIR=$(mktemp -d /tmp/mini-rag-upload-log.XXXXXX)
printf 'A small valid file for the upload logger demo.\n' > "$UPLOAD_DEMO_INPUT_DIR/upload-log-demo.txt"

UPLOAD_DEMO_PROJECT_ID="upload-log-demo-$(python -c 'import uuid; print(uuid.uuid4().hex)')"
UPLOAD_DEMO_PROJECT_DIR="$PWD/asset/files/$UPLOAD_DEMO_PROJECT_ID"
mkdir -p "$PWD/asset/files"
mkdir "$UPLOAD_DEMO_PROJECT_DIR"
printf 'Demo project: %s\n' "$UPLOAD_DEMO_PROJECT_ID"
```

Replace `/path/to/mini-rag/src` with your checkout's location. The unique project ID keeps this demo separate from existing uploaded files.

### 3. Make only the demo project folder read-only

```bash
chmod 500 "$UPLOAD_DEMO_PROJECT_DIR"
ls -ld "$UPLOAD_DEMO_PROJECT_DIR"
```

The permissions should begin with `dr-x------`: the owner can read and traverse the folder but cannot create files in it.

Creating the folder *before* the request matters. `generate_filename()` calls `ProjectController.get_project_path()` **before** the upload handler enters `try`. If directory creation itself fails, this particular `except` block and logger will not run. Here, the folder already exists, so filename generation can complete, and the failure occurs later at `aiofiles.open(..., "wb")` inside `try`.

### 4. Send the upload request

```bash
curl -i --max-time 15 \
  -F "file=@$UPLOAD_DEMO_INPUT_DIR/upload-log-demo.txt;type=text/plain" \
  "http://127.0.0.1:5000/api/v1/data/upload/$UPLOAD_DEMO_PROJECT_ID"
```

Use the multipart field name `file`. The explicit `type=text/plain` lets this request reach the disk-write stage when that MIME type is allowed. An unsupported MIME type or an oversized upload returns early during validation and does not exercise this logger.

### 5. Find the error message in terminal A

Expect a line similar to:

```text
ERROR:    Error while uploading file : [Errno 13] Permission denied: '/path/to/mini-rag/src/asset/files/upload-log-demo-<id>/<random_key>_uploadlogdemo.txt'
```

The actual absolute path, project ID, and random prefix vary. The current filename cleaner removes hyphens, and the generator adds a random prefix.

What happened:

1. `validate_file()` accepted the MIME type and size.
2. `generate_filename()` returned a path in the existing demo directory.
3. `aiofiles.open(file_storage_path, "wb")` tried to create the destination file.
4. Linux rejected the write and raised `PermissionError`.
5. `except Exception as e` caught it; `e` is that exception object.
6. The f-string inserted the exception's message into the log record, and `logger.error(...)` emitted an ERROR-level diagnostic to the server terminal.

The logging call records what went wrong. It does not retry the upload, change permissions, or send the HTTP response. On its own, this call logs the message without a traceback. A later framework traceback is a separate log event; `logger.exception(...)` inside an `except` block would include the original traceback.

### 6. Understand the current HTTP 500 and the suggested correction

With the code currently in this repository, terminal B is expected to receive **HTTP 500 Internal Server Error**. Terminal A should show the permission-error log followed by a separate traceback ending in:

```text
KeyError: 'error'
```

This second exception comes from the existing error-response construction:

```python
"signal": uploaded_file_status["error"]
```

Validation succeeded earlier, so `uploaded_file_status` contains `file_validation_status` and `file_upload_status`, but no `error` key. The logger runs first, then the handler raises `KeyError` while trying to build its intended HTTP 400 response. The permission-error log is still useful even though response construction fails.

To make this exception path return a deliberate response, the suggested replacement for the existing `except` block is:

```python
except Exception as e:
    logger.error(f"Error while uploading file : {e}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "project_id": project_id,
            "file_name": file.filename,
            "file_content_type": file.content_type,
            "signal": ResponseSignal.FILE_UPLOAD_FAILED.value,
        },
    )
```

This is a suggested code change; documenting this demo does not modify the handler. If you apply it, repeat step 4. Expect the same permission-error log and HTTP 500, now with a JSON body whose `signal` is `"File upload failed."`, and no secondary `KeyError`. The storage error is a server failure, so this example uses HTTP 500.

### 7. Restore write permission and retry successfully

In terminal B:

```bash
chmod 700 "$UPLOAD_DEMO_PROJECT_DIR"

curl -i --max-time 15 \
  -F "file=@$UPLOAD_DEMO_INPUT_DIR/upload-log-demo.txt;type=text/plain" \
  "http://127.0.0.1:5000/api/v1/data/upload/$UPLOAD_DEMO_PROJECT_ID"

ls -l "$UPLOAD_DEMO_PROJECT_DIR"
```

Expect HTTP 200 and:

```json
{"signal":"File uploaded successfully."}
```

A file with a generated name should now exist in the demo project folder. This successful request should not produce the `Error while uploading file` log. The difference demonstrates that validation can succeed while saving the same file fails because of filesystem permissions.

### 8. Remove only the demo artifacts

After restoring permissions, run this in the same terminal B. It removes the uniquely named demo directory and the temporary input directory, including the successful test upload:

```bash
python - "$UPLOAD_DEMO_PROJECT_DIR" "$UPLOAD_DEMO_INPUT_DIR" <<'PY_CLEANUP'
from pathlib import Path
import shutil
import sys

project = Path(sys.argv[1]).resolve()
input_dir = Path(sys.argv[2]).resolve()
assert project.parent == (Path.cwd() / "asset/files").resolve()
assert project.name.startswith("upload-log-demo-")
assert input_dir.parent == Path("/tmp")
assert input_dir.name.startswith("mini-rag-upload-log.")
if project.exists():
    project.chmod(0o700)
    shutil.rmtree(project)
if input_dir.exists():
    shutil.rmtree(input_dir)
print("Removed the demo project and temporary input files.")
PY_CLEANUP
```

If you stop the exercise early, run `chmod 700 "$UPLOAD_DEMO_PROJECT_DIR"` before cleanup. Do not change permissions on the shared `asset/files` directory or on existing project folders.

