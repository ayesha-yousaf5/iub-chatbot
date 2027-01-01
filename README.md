# IUB Chatbot

**[Try it live](https://iub-student-chatbot.streamlit.app)** (if it is asleep, press the button to wake it and wait a moment)

An offline question-answering assistant for **The Islamia University of Bahawalpur (IUB)**. It answers student questions about admissions, fees, programs, faculty, campuses, scholarships, and hostels. All answers come from official university documents.

There are two versions. The original one, described first, runs completely on your own machine: the LLM runs through Ollama, the embedding model is stored locally, and the vector database is ChromaDB. No cloud APIs are used.

## How it works

Each question goes through two stages:

1. **Structured knowledge base (fast path).** Facts such as fees, admission criteria, people and their roles, and scholarships are parsed into JSON files in `app/knowledge_base/`. When a question matches one of these facts, the answer comes straight from the JSON without calling the LLM. This gives exact, repeatable answers in milliseconds.
2. **Hybrid RAG (fallback).** Broader questions go to a retrieval pipeline:
   - **Query expansion:** abbreviations are expanded (e.g. *VC → Vice Chancellor*, *CS → Computer Science*).
   - **Intent detection:** the topic (fees, hostels, scholarships, ...) is detected, and the search is limited to matching document categories.
   - **Three searches combined:** BM25, keyword, and vector search (BGE-small embeddings in ChromaDB).
   - **Reranking:** results are reranked by intent, and the top 5 chunks are kept.
   - **Context check:** if a question asks about a specific program and the retrieved text doesn't cover that program, the bot says so instead of guessing.
   - **Answering:** the local Ollama model answers **only from the retrieved context**. If the answer isn't there, it replies *"Sorry, I could not find official information about this."*

Every answer returns its source documents, and the terminal client remembers the previous question for follow-ups (e.g. *"What is the fee of CS?"* → *"and what about Group-B?"*).

## Retrieval evaluation

Retrieval was tested on 467 generated questions across 9 categories (`app/evaluate_retrieval.py`):

| Metric | Result |
|---|---|
| Correct category in top 5 results | 98.9% |
| Correct keyword in top 5 results | 97.9% |
| Top-1 result is the correct category | 93.6% |
| Strict pass (top-1 correct category **and** keyword) | 89.5% |

These numbers measure **retrieval**: whether the right document is found. They do not grade the wording of the final answers. Weakest areas: *campuses* and *about university*, which have few test questions.

## Tech stack

| Part | Tool |
|---|---|
| API | FastAPI |
| LLM | Ollama (local) via LangChain |
| Embeddings | `BAAI/bge-small-en-v1.5` (stored locally) |
| Vector store | ChromaDB |
| Keyword search | BM25 (`rank-bm25`) |
| Document parsing | `python-docx`, PyMuPDF |

## Project structure

```text
iub-chatbot/
├── data/raw/                  source documents by topic (not published)
└── app/
    ├── app.py                 FastAPI server (POST /chat)
    ├── terminal_chat.py       command-line chat with follow-up memory
    ├── download_embedding_model.py
    ├── evaluate_retrieval.py  retrieval evaluation script
    ├── knowledge_base/        structured JSON facts (not published)
    ├── scripts/
    │   └── build_knowledge_base.py
    └── rag/
        ├── ingest.py          extract → clean → chunk → embed into ChromaDB
        ├── retrieval.py       intent detection, hybrid search, reranking
        ├── bm25_retriever.py
        ├── query_processor.py abbreviation expansion
        ├── kb_answer.py       structured knowledge-base answers
        ├── context_validator.py
        └── prompts.py
```

## Running it locally

**Requirements:** Python 3.10+ and [Ollama](https://ollama.com).

```powershell
cd app
pip install -r requirements.txt
python download_embedding_model.py   # saves bge-small-en-v1.5 to app/local_models/
python -m rag.ingest                 # builds app/chroma_db/ from data/raw/
```

The code calls an Ollama model named `iub-rag-fast`. Create it from any local model you have pulled, for example:

```powershell
ollama create iub-rag-fast -f Modelfile   # Modelfile: FROM <your-base-model>
```

Then start one of the two clients:

```powershell
python terminal_chat.py              # chat in the terminal
uvicorn app:app --reload             # or run the API at http://127.0.0.1:8000
```

Example API request:

```bash
curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" -d '{"question": "What is the fee of BS Computer Science?"}'
```

## Online version

`online/` holds a version for free hosting on [Streamlit Community Cloud](https://share.streamlit.io) (main file: `online/streamlit_app.py`, Python 3.12). It uses the same knowledge base and the same retrieval code, with three differences:

| Part | Original | Online |
|---|---|---|
| Vector search | ChromaDB and PyTorch | the same `bge-small-en-v1.5` model through FastEmbed, with NumPy |
| Written answers | Ollama on your machine | Groq (`GROQ_API_KEY` in the secrets). Without it, the best passages are shown |
| Staff contacts | as in the documents | private mobile numbers and private email addresses are taken out |

On the 467 test questions, the online search gets the same category and keyword scores as the original.

The online version is a small website, the IUB Student Guide (`online/web/`), with a fee finder for 88 programmes, the steps to apply, scholarships and campuses. The chatbot opens from a button in the corner. `online/server.py` answers its questions, and Streamlit only hosts it.

It also shows where each answer comes from, turns down questions that are not about IUB, understands follow-ups such as *"and what about Group-B?"*, and gives a name only if the post matches the question.

```powershell
pip install -r online/requirements.txt
python online/test_engine.py                    # tests, need KNOWLEDGE_KEY
streamlit run online/streamlit_app.py
```

After changing the documents, run `python -m rag.ingest` in `app/`, then `python online/prepare.py`.

## Data

The documents and the facts made from them were collected for this project and are not published here. The online chatbot reads them from one encrypted file, `online/knowledge.locked`, which only the website can open with the key in its secrets.

To build your own version, put your documents in `data/raw/<topic>/` and follow the steps above.

## Example questions

- Who is the Vice Chancellor of IUB?
- What campuses does IUB have?
- What is the admission criteria for BS Computer Science?
- What is the fee of CS? → *and what about Group-B?*
- What scholarships are available at IUB?
- What hostel facilities are available?

## Limitations

- The data is a snapshot of IUB documents. Fees and admission dates change every semester, so check them on the official IUB website.
- The Ollama model and the embedding model are not included in the repository; set them up with the steps above.
- The documents are in English. The online version can also answer in the language of the question when Groq writes the answer.

## Photo

[Boys Study Park, IUB](https://commons.wikimedia.org/wiki/File:Boys_Study_Park_IUB_2.jpg) by AkramRahi194, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), cropped.

## Disclaimer

This is a student project. It is not an official IUB service.
