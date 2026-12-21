# Mini-RAG architecture

[Editable Excalidraw drawing](architecture.excalidraw) · [Application](#application) · [Upload](#upload) · [Processing](#processing) · [Failure paths](#failure-paths)

Follow one example file, `notes.txt`, through the application. The client supplies `Demo1` as a project name. **MongoDB remembers the project, the filesystem holds the file, and the client carries the filename between requests.** Processing ends when the API returns chunks.

![System map with the three routes and their results](architecture-1.png)

## Application

![Application lifecycle and request dependencies](architecture-2.png)

Rows 4–7 show independent requests. Clients can call the routes in any order, but processing requires a readable file. All source links refer to the working tree under `src/`.

| Entry point | Responsibility and handoff |
|---|---|
| [main.py](../../src/main.py) | Uvicorn imports `main:app`. The module constructs FastAPI, loads settings and registers the two routers. |
| [Settings and get_settings()](../../src/helpers/config.py) | Pydantic reads environment variables and the relative file `.env.dev`. Launching from `src/` resolves that path. Settings cover app metadata, upload limits, allowed MIME types, MongoDB and a required OpenAI key. No route uses the key. Each call constructs a Settings instance. |
| `startup_db_client()` | Builds one Motor client from `MONGODB_URL` and selects `MONGODB_DATABASE` with bracket lookup. The startup hook does not ping the database. A successful startup alone cannot confirm database access. |
| [welcome()](../../src/routes/base.py) | FastAPI resolves `Depends(get_settings)` for `GET /api/v1/`. The response exposes application name, version and maintainer. No database call occurs. |
| `shutdown_db_client()` | Closes the shared Motor client when the app stops. |

### How the classes fit together

```text
BaseController                         BaseDataModel
├── DataController                     └── ProjectModel
├── ProjectController                       │
└── ProcessController                       ├── builds Project instances
                                            └── reads and writes projects
Pydantic BaseModel
├── ProcessRequest   JSON body for processing
├── Project          MongoDB project document
└── DataChunk        schema for a future chunk write
```

Inheritance shares initialization and methods. Calls connect separate objects. For example, DataController inherits filename generation from BaseController and creates a separate ProjectController to locate the directory. The [controllers package](../../src/controllers/__init__.py) re-exports the three concrete controllers. [models](../../src/models/__init__.py) exposes response and extension enums, while [db_schemes](../../src/models/db_schemes/__init__.py) exposes the document classes.

## Upload

![Eight steps in file_upload, including the existing-project branch](architecture-3.png)

### Who owns each operation?

| Class or function | Role in the request |
|---|---|
| [file_upload()](../../src/routes/data.py) | Receives a multipart `file`, URL `project_id`, injected settings and the FastAPI request. Passes `request.app.db_client` into ProjectModel. Owns the write loop and HTTP response. |
| [BaseDataModel](../../src/models/BaseDataModel.py) | Its `__init__` stores the database handle and calls `get_settings()` for `app_settings`. |
| [ProjectModel](../../src/models/ProjectModel.py) | Its `__init__` calls the base constructor and selects `projects` using [DatabaseEnums](../../src/models/enums/DatabaseEnums.py). |
| `get_project_or_create_one()` | Awaits `find_one({"project_id": "Demo1"})`. A match becomes `Project(**record)`. A miss constructs a Project and calls `create_project()`. Both paths return a Project. |
| [Project](../../src/models/db_schemes/project.py) | Requires a nonempty string. `validate_project_id()` applies `isalnum()`, so `Demo1` passes and `Demo-1` fails. Its inner Config allows BSON ObjectId values. |
| `create_project()` | Calls `model_dump(by_alias=True, exclude_unset=True)`. An omitted ID stays out of the insert payload. A supplied ID uses the alias `_id`. The driver supplies an ObjectId when omitted. The method assigns `result.inserted_id` to `project.id` in memory. |
| `get_all_projects()` | Available to Python callers only. Counts records, rounds the page count up, applies skip and limit, then converts cursor records to Project objects. Returns the list and total pages. No registered route calls it. |
| [BaseController](../../src/controllers/BaseController.py) | `__init__` stores settings and derives `src/asset/files` from the module path. `generate_random_string()` chooses 12 lowercase letters or digits by default. |
| [DataController](../../src/controllers/DataController.py) | `__init__` delegates to BaseController and sets a size multiplier of 1,048,576. `validate_file()` checks the supplied MIME type and file size against settings. It returns a status dictionary. |
| `generate_unique_filepath()` | Calls the inherited random generator, asks ProjectController for a directory, and calls `get_clean_filename()`. Repeats prefix generation while a path exists. Returns a pair of full path and file ID despite the current `str` annotation. |
| `get_clean_filename()` | Strips whitespace and removes characters other than word characters and dots. The regular expression already removes spaces before the later replacement runs. For example, `my notes.txt` becomes `mynotes.txt`. |
| [ProjectController](../../src/controllers/ProjectController.py) | `__init__` initializes BaseController. `get_project_path()` joins the files root and project string, creates the directory if missing and returns its path. Both POST routes use it. |
| [ResponseSignal](../../src/models/enums/ResponseEnums.py) | Provides the messages used by the validation checks and API responses. The route writes blocks with `aiofiles` before returning upload success. |

### Follow the identifiers

Example of a successful POST to `/api/v1/data/upload/Demo1`. The IDs below illustrate the format.

```json
{
  "file_id": "a1b2c3d4e5f6_notes.txt",
  "db_project_id": "65e0ab123456789012345678",
  "docs_project_id": "Demo1",
  "signal": "File uploaded successfully."
}
```

| Value | Where it goes |
|---|---|
| `Demo1` | URL parameter, MongoDB field `project_id`, directory name and response field `docs_project_id`. Reuse it in the processing URL. |
| `65e0ab123456789012345678` | String form of the BSON `_id`. Python reads it as `project.id`. Assigning it after insertion performs no second database write. |
| `a1b2c3d4e5f6_notes.txt` | Filename under `src/asset/files/Demo1/`. Send this exact returned value in the processing body. |

A second upload to Demo1 normally reuses the project and generates a fresh file ID. Reading an old document leaves any legacy `id: null` field untouched. The separate lookup and insert can race if two first uploads arrive together. The source does not create a unique project index.

## Processing

![ProcessRequest, loader selection and chunk generation](architecture-4.png)

Send this JSON to `POST /api/v1/data/process/Demo1` using the example upload result.

```json
{
  "file_id": "a1b2c3d4e5f6_notes.txt",
  "chunck_size": 100,
  "overlap_size": 20
}
```

| Class or function | Role in the request |
|---|---|
| [ProcessRequest](../../src/routes/schemas/data.py) | Validates the JSON body. Requires a string `file_id`. The two sizes above show the defaults. The spelling `chunck_size` is part of the current API. `do_reset` defaults to 0 and has no effect. |
| [file_process_endpoint()](../../src/routes/data.py) | Passes the URL project name into ProcessController, loads the file, then forwards the two sizes to the splitter. Returns a list on success despite its JSONResponse annotation. |
| [ProcessController](../../src/controllers/ProcessController.py) | `__init__` calls BaseController and resolves the directory through ProjectController. It does not look up a MongoDB record. |
| `get_file_extension()` | Returns the final suffix from `os.path.splitext()` without changing case. |
| `get_file_loader()` | Joins directory and file ID. [ProcessEnums](../../src/models/enums/ProcessEnums.py) maps `.txt` to TextLoader with UTF-8 and encoding detection, and `.pdf` to PyMuPDFLoader. Other suffixes return None. |
| `get_file_content()` | Awaits loader selection, then calls synchronous `loader.load()`. Each LangChain Document provides `page_content` and `metadata`. |
| `process_file_content()` | Builds parallel text and metadata lists. RecursiveCharacterTextSplitter uses `len` to measure characters and `create_documents()` to preserve source metadata in chunks. Overlap is a target. The method receives `file_id` but does not use it. |
| [DataChunk](../../src/models/db_schemes/data_chunks.py) | Defines optional BSON `_id`, nonempty `chunk_text`, dictionary `chunk_metadata`, positive `chunk_order` and BSON `chunk_project_id`. Its Config permits ObjectId. The current handler never creates this model or writes to `chunks`. |

**What crosses the boundary?** An upload block is a number of bytes read from an incoming stream. A processing chunk is a piece of decoded text with metadata. The response returns LangChain documents. No route currently performs vector indexing, retrieval or answer generation.

## Failure paths

| Condition | What the code does |
|---|---|
| Missing required request data | FastAPI normally returns 422 before calling the handler. |
| Invalid project name on upload | Project validation occurs inside ProjectModel. Its validation error has no explicit HTTP mapping and can surface as 500. |
| Disallowed MIME type or oversized file | Upload returns 400 after the project lookup or insert. File writing has not started. |
| File write raises an exception | The route logs the exception, then reads a missing `error` key from the successful validation result. A KeyError can mask the original failure. |
| Unsupported suffix or missing file | An unsupported suffix leads to `None.load()`. A missing file can raise inside the loader. Neither reaches the empty-result check. |
| Empty chunk list | Processing returns 400 with `PROCESSING_FAILED`. |

## Verification

[ProjectModelTests](../../src/tests/test_project_model.py) uses `setUp()` to substitute an asynchronous collection mock. `test_first_and_repeat_upload_use_same_database_id()` checks the insert payload and repeated lookup. `test_explicit_id_uses_mongodb_alias()` checks serialization with an existing ObjectId. These tests cover model calls only. They do not exercise HTTP, MongoDB or file loading.
