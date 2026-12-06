# Lecture-to-Revision Kit Generator

**RevisionKit** turns a lecture into a study workspace: three summaries, key concepts and a glossary, flashcards, practice MCQs, exam questions and model answers, a last-minute sheet, and source-grounded lecture Q&A. Export a printable PDF or return later in the same browser to see the saved kit and latest score.

## Start on a Mac without VS Code or Terminal

1. Download the ZIP and double-click it in Finder. Move the extracted `RevisionKit` folder somewhere writable, such as Documents.
2. If needed, install Python 3.12 using the [macOS installer](https://www.python.org/downloads/macos/). Python **3.12.10** is the last 3.12 release on that page with a macOS installer. A compatible newer Python with package wheels can also work.
3. Open **Open Revision Kit.applescript** in **Script Editor**. Click the ▶ **Run** button, then choose the extracted **RevisionKit** folder when prompted.
4. On first run, the launcher downloads Python dependencies, so keep internet connected and allow a few minutes. It opens [localhost:8765](http://localhost:8765) in your browser once ready.
5. Click **Try a sample lecture → Process lecture → Generate Revision Kit**. No provider account or key is needed for this demo.

If Script Editor reports a failure, open `setup.log` and `revisionkit.log` in TextEdit. Try another run after fixing the stated error. The launcher keeps the local server running in the background; closing the tab does not delete your study data. Use Activity Monitor to quit the local Python/Uvicorn process if you need to reload changed provider settings. For legacy binary `.ppt` on a Mac, install [LibreOffice](https://www.libreoffice.org/download/download-libreoffice/) or save the deck as `.pptx`. The deployed Docker image includes LibreOffice.

## Demo versus API mode

| | Extractive demo (default) | Generative API mode |
|---|---|---|
| Revision kit | Quotes and organizes your notes; quiz templates are intentionally basic | Uses the configured chat model for structured summaries, questions and model answers |
| Ask My Lecture | Retrieves relevant excerpts using local hashed term vectors | Retrieves with model embeddings; asks the chat model to answer from that context |
| External AI requests | None | Sends extracted lecture content and questions to the configured provider |
| Setup | No AI key | Backend-only key, chat model, embeddings model |

To turn on API mode, set `AI_MODE=api` and `AI_API_KEY`. For Finder launch, duplicate `.env.example` and rename the duplicate to `.env` (Finder **Command–Shift–.** shows hidden files), then edit it as plain text. For hosting, use the service's environment variables, not an uploaded `.env`. Change `AI_BASE_URL`, `AI_CHAT_MODEL`, and `AI_EMBED_MODEL` for an OpenAI-compatible provider. It must support JSON-object Chat Completions and embeddings. A provider error is shown explicitly; the app does not silently fall back to demo mode. Never commit API keys.

## Deploy without Terminal

Use **GitHub + Railway in your browser**. The same Docker service serves the frontend and API. Keeping them on one origin makes private browser sessions simpler and avoids a separate Vercel setup.

1. [Create a GitHub repository](https://github.com/new). From the fresh unzipped project, drag the **contents** of `RevisionKit` into the repo's upload page. Verify `Dockerfile`, `railway.toml`, `backend/`, `frontend/`, and `sample/` appear at the repo root. Upload only the supplied source; never upload `.env`, `.venv`, logs or the `data/` folder.
2. In [Railway](https://railway.com/), create a project and use **Deploy from GitHub repo**. Select the repo; leave root directory at the repo root. It automatically finds the Dockerfile and the health check config.
3. Add a [persistent volume](https://docs.railway.com/volumes) mounted at **`/data`**. Use one replica; this is SQLite, not a distributed database. Confirm billing and volume availability before choosing a plan.
4. In **Variables**, set `COOKIE_SECURE=true` and a strong `ACCESS_CODE` to restrict uploads and AI calls. Start in demo mode. For real generation, only after verifying your AI provider account and budget, add `AI_MODE=api` and `AI_API_KEY`, plus any model overrides. Review and deploy the variable changes. Give the access code only to intended reviewers; never share the provider key.
5. In **Settings → Networking**, [generate the public domain](https://docs.railway.com/networking/public-networking). Open it in a private window. Confirm `/health` returns `{"status":"ok"}` and use the sample to generate a kit, ask about hard and soft attention, ask an off-topic question, finish a quiz, and download the PDF. Use the same browser session to verify the kit and quiz survive refresh. After a restart, verify the volume preserved them.

A live URL is not bundled. Hosting setup needs your GitHub/Railway accounts. See [Railway's variable instructions](https://docs.railway.com/variables) for configuration.
The ZIP includes an app-generated example PDF under `sample/`. The backend suite and a client-to-API smoke test passed. macOS Script Editor, a real AI account, legacy PPT conversion, and the hosted container were not exercised in the build environment.

## Architecture and limits

- **Frontend:** same-origin, responsive HTML, CSS and native JavaScript. No Node install or build is required. This is a deliberate alternative to the preferred React/Vite/Tailwind stack so the Finder launcher and one-service deploy have less setup.
- **Backend:** Python/FastAPI. Text extraction retains PDF page, DOCX heading, PPT/PPTX slide, or text section labels. Cap: 12 MB, 250 PDF pages, 220,000 extracted characters, and 500 chunks. Unsupported and oversized inputs are rejected rather than silently truncated. Image-only pages require external OCR; text inside figures is not extracted. Long AI generations map every included chunk in batches and refuse inputs beyond their separate chunk limit rather than silently processing only the first part.
- **RAG:** extract → clean → overlapping chunks → embeddings → SQLite vector bytes → FAISS exact cosine retrieval → relevant passages → grounded answer. A NumPy exact cosine fallback works if FAISS isn't installed locally. API answers need valid verbatim evidence from the retrieved chunks or the assistant abstains. A valid quote is useful evidence, not a guarantee that the model interpreted it correctly. Demo answers quote the source directly; the assistant handles independent questions rather than sending conversation history.
- **Storage:** SQLite persists extracted text, vectors, kits, and quiz results. An unguessable browser cookie isolates workspaces; there are no accounts and no cross-device sync. The browser chat transcript is not persisted. Delete lectures from Recent lectures to remove the workspace copy, including derived records. Avoid uploading sensitive notes to a shared deployment or external model. For internet-scale use, add user authentication, per-user quotas, malware scanning and sandboxing for documents, and migrate storage to a managed database. Restrict uploads to trusted reviewers on a college demo.
- **Quiz:** answers are withheld from the initial kit response. The server releases feedback after an individual pick and recomputes the final score on submission. Topic labels reflect only questions attempted, not general mastery. The PDF includes quiz questions but omits the answer key; exam model answers are included.
- **Export:** generated via ReportLab with a bundled DejaVu font. PDF uses the selected default summary, not a truncated copy of another version.

## Developer run and tests (optional)

From the project root:

```sh
python -m pip install -r requirements.txt -r requirements-vector.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
python -m unittest discover -s tests -v
```

Or use `docker compose up --build`. To run the optional Chromium end-to-end check, install Python Playwright, then its Chromium browser, and run `python tests/browser_smoke.py` from the root. The automated backend suite generates its own PDF, DOCX, PPTX, and TXT fixtures, tests that later sections are retrieved, verifies PDF output, and checks quiz grading, persistence, session isolation, validation, refusal, and the configured API adapter with a stub. Provider credentials are not required for tests.

The two main demo prompts are **“What is the difference between soft and hard attention?”** (should cite both sections) and **“What is the capital of France?”** (should say it was not in the lecture). Review the answers and source excerpts before using them as study material.
# Revision_Kit
