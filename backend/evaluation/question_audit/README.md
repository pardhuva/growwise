# Checking the questions

The result is in [QUESTION_AUDIT.md](../../../QUESTION_AUDIT.md). To repeat the checks:

| Script | Needs |
|---|---|
| `checks_python.py`, `checks_original.py` | The backend environment, and a **disposable** PostgreSQL database in `AUDIT_DATABASE_URL` |
| `checks_django.py` | Django and Django REST Framework, in a separate environment |
| `checks_node.cjs` | Node.js, and Express installed next to a copy of the script |
| `check_sources.py` | Internet access |

Each prints JSON. Merge the output of the `checks_*` scripts into one file. Then run `python -m evaluation.question_audit.build ran.json sources.json` from `backend`. It stops if the code disagrees with an answer key.

Last run on 2026-12-16 with Python 3.11.2, PostgreSQL 19, Django 5.2.20, DRF 3.18.3, Node.js 22.15.1 and Express 5.3.0. `review.py` holds the concerns found by reading every question.
