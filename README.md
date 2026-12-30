# HR Help Desk

Answers staff questions from Nepal's labour law

Staff ask a question in English or Nepali about leave, overtime, pay, notice, maternity and more. The app finds the right section of the Labour Act 2017 (2074), gives a short answer and shows the law text. When it is not sure, it says so and sends the question to a person in HR.

![Staff page with an answer and the law section](docs/staff.png)

## Results

Measured on 129 test questions that were not used for training or settings. 97 can be answered from the Act and 32 should not be answered.

| | Plain notes (default) | Small language model |
|---|---|---|
| Right answers, of 97 | 74 (76%) | 60 (62%) |
| Answered from the wrong section | 13 | 11 |
| Sent to HR | 9 | 18 |
| Right section but weak answer | 0 | 7 |
| Wrongly told "not a work question" | 1 | 1 |
| Correctly not answered, of 32 | 31 (97%) | 32 (100%) |

An answer counts as right when the section is right and the key fact is in it. The small language model made answers worse, so it is turned off by default.

The topic model that I trained picks the right topic 87% of the time. Counting words gets 57%. Search puts the right section first 82% of the time, and in the top three 99% of the time.

The questions were written for this project. They are not real staff questions, so real use may give lower scores. [REPORT.md](REPORT.md) explains each part, what I tried and what went wrong.

## How it works

1. A topic model that I trained decides if the question is about labour law, about the office, or about something else.
2. Search looks for the closest section, using both matching words and meaning.
3. The app shows a short note in plain words for that section, with the law text under it.
4. If the score is low, it goes to HR.
5. HR replies on their own page and can type the right section, so the app can learn from it.

Nepali questions get a Nepali note. A small language model on the same computer can also write the answer in English. It gets only the section that was found, and an answer with a number that is not in the law is thrown away.

![HR page with waiting questions and numbers](docs/hr.png)

The questions in the pictures are test questions.

## Run it

With Docker:

```
cp .env.example .env
docker compose up --build
```

Two passwords must be set in `.env` first. The staff page is at http://localhost:8000 and the HR page is at http://localhost:8000/hr (any user name, and the HR password). The first start downloads 135 MB. The language model is optional, 533 MB more, and is turned on in `.env` and with `docker compose --profile llm up`.

Without Docker, using Python 3.13:

```
pip install -r requirements-dev.txt
python scripts/download_models.py
uvicorn helpdesk.app:app --app-dir src
```

Tests and scores:

```
pytest
python scripts/train_topic_model.py
python scripts/evaluate.py search test
python scripts/evaluate.py answers test
```

## Tools

Python, scikit-learn, ONNX Runtime, multilingual-e5-small, Qwen3.5 0.8B with llama.cpp, FastAPI, PostgreSQL with pgvector, Docker, GitHub Actions, pytest.

## Data

| File | What it is |
|---|---|
| `data/sections.json` | 183 sections from the [English translation](https://faolex.fao.org/docs/pdf/NEP225978.pdf) of the Act |
| `data/law_updates.json` | 12 changes and corrections, read from the [official Nepali copy](https://lawcommission.gov.np/content/13309/) |
| `data/english_notes.json`, `data/nepali_notes.json` | Short notes in plain words, written for this project |
| `data/topic_train.csv` | Training questions with their topic and section, written for this project |
| `data/dev_questions.csv`, `data/test_questions.csv` | Questions for settings, and questions for the final score |
| `data/round2_*_questions.csv`, `data/hr_corrections.csv` | A second set of questions, and the corrections learned from half of them |

## Limits

- This is not legal advice. The law may have been changed since this translation, and nobody with legal training has checked the updates.
- It knows only the Labour Act. The Labour Rules, the Bonus Act, tax law and the Safe Motherhood Act are not included, and some of them may give better benefits.
- It does not know the office's own rules, such as working from home.
- Nepali typed in English letters works less well.
