# Multi-User RAG Q&A

A Flask app where each user gets their own private document library. You
register, log in, upload PDFs, DOCX or TXT files, and ask questions that are
answered only from **your** uploads. Every user has a separate FAISS index on
disk, so one account's documents never leak into another account's answers.

## Stack

| Layer         | Choice                                            |
| ------------- | ------------------------------------------------- |
| Web           | Flask + Jinja templates                           |
| Auth          | Flask-Login, passwords hashed with Werkzeug       |
| Database      | SQLAlchemy over SQLite (`users.db`)               |
| Orchestration | LangChain community loaders and splitters         |
| Embeddings    | `sentence-transformers/all-MiniLM-L6-v2`, run locally |
| LLM           | `google/flan-t5-base` via Hugging Face Hub        |
| Vector store  | FAISS, one index per user                         |
| Parsing       | `pypdf`, `docx2txt`                               |

## Running it

```bash
pip install -r requirements.txt
```

Create a `.env` file next to `app.py`:

```
SECRET_KEY=any-long-random-string
HUGGINGFACEHUB_API_TOKEN=hf_...
```

`SECRET_KEY` signs the Flask session. The Hugging Face token is what the
`HuggingFaceHub` LLM authenticates with; embeddings run locally and need no
credentials.

```bash
python app.py
```

Open `http://127.0.0.1:5000`. The SQLite tables are created on startup, so
there is no migration step.

## Routes

| Route       | Auth      | Does                                                |
| ----------- | --------- | --------------------------------------------------- |
| `/`         | public    | Redirects to login.                                 |
| `/register` | public    | Creates an account with a hashed password.           |
| `/login`    | public    | Signs in and redirects to upload.                    |
| `/upload`   | protected | Uploads a file and indexes it into your vector store. |
| `/qa`       | protected | Asks a question against your own documents.          |
| `/logout`   | protected | Ends the session.                                    |

## How isolation works

Uploads land in `uploads/<user_id>/` and the index lives in
`vectorstores/<user_id>/`. Filenames pass through `secure_filename` before they
touch the filesystem. On upload the file is loaded by extension, split into
1000-character chunks, embedded with MiniLM, and either appended to that user's
existing FAISS index or used to create a new one. If processing throws, the
uploaded file is deleted again so a broken document is never left behind.

At question time only that user's index is loaded, and the prompt tells the
model to answer from the retrieved context and to say "I don't know" when the
context does not cover the question. Uploading nothing yet gives an explicit
"No documents uploaded yet." rather than a hallucinated answer.

## Layout

```
app.py                  Auth, upload, indexing and the Q&A route
templates/
  login.html
  register.html
  upload.html
  qa.html
static/css/style.css
requirements.txt
```

## Known gaps

- Registration does not check whether the username is already taken; the unique
  constraint on the column surfaces as a 500 rather than a form error.
- `FAISS.load_local(..., allow_dangerous_deserialization=True)` is required to
  reload an index. That is safe here because the app only ever loads indexes it
  wrote itself, but do not point it at an index from an untrusted source.
- The app runs with `debug=True`. Turn that off before exposing it anywhere.
