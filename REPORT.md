# HR Help Desk: project report

Answers staff questions from Nepal's labour law

## The problem

People at work ask HR the same questions again and again. How many sick days do I get? How is overtime paid? How early must I tell them before I quit? The answers are in the Labour Act 2017 (2074), but the Act has 183 sections and is hard to read.

I wanted a tool that gives a short answer, shows the exact section, and passes the question to a person when it is not sure. A wrong answer about someone's pay or job is worse than no answer. That idea shaped most of my choices.

## 1. The law text

**What it does.** `scripts/parse_act.py` takes the PDF of the Act and turns it into 183 records. Each record has a number, a title, a chapter and the text.

**Why it is needed.** A PDF is only pages. It has page numbers and headers in the middle of sentences. The app must be able to say "Section 44", so every section has to be separate and clean.

**How.** Section numbers go up one by one. I used that as the rule. If the last section was 43, only a line starting with "44." can start the next one. This stops numbered lists inside a section from being read as new sections. The script stops with an error if it does not get exactly 1 to 183.

**What went wrong.** I compared the English translation with the official Nepali copy from the Law Commission. They were not the same.

- The Act was changed in 2075, 2081 and 2082. The retirement age is now 60. The English text still says 58.
- Section 40 in English says one day off each month. The Nepali text says each week.
- Section 54 in English says the medical insurance cost is shared "pro rata". The Nepali text says half each.

A tool that only read the English text would give wrong answers. I made `data/law_updates.json` with 12 changes and corrections. The app uses them in the answer and shows them to the reader.

I could not use the Nepali PDF as the main text. When the text is copied out of it, many letters come out wrong. The changed pages were read by eye instead.

## 2. Plain notes

**What it does.** `data/english_notes.json` and `data/nepali_notes.json` hold short notes in simple words for 68 sections that staff are likely to ask about.

**Why it is needed.** People say "quit". The law says "employment may be terminated voluntarily". The notes sit between the two. They help search, and they are also the short answer that staff see.

## 3. The topic model

**What it does.** `scripts/train_topic_model.py` trains a model that puts a question into one of 12 groups, such as leave, pay or safety. Two groups are special. "Not labour law" is for things like the weather. "Ask HR" is for office questions the Act cannot answer, like "where is my payslip?".

**Why it is needed.** Search always finds something, even for a silly question. This model is the first gate. It also gives search a small push towards the right chapter.

**How.** First each question is turned into 384 numbers by a ready-made model called multilingual-e5-small. Questions with a similar meaning get similar numbers, in English and in Nepali. Then I train logistic regression on those numbers. It is simple, trains in seconds, and is saved as a small JSON file.

**Options I compared.** All were tested on the same 129 questions that were never used in training.

| Option | Right topic |
|---|---|
| Always guess the biggest group | 10.9% |
| Counting words (TF-IDF) | 56.6% |
| Counting groups of letters (TF-IDF) | 67.4% |
| Meaning vectors with logistic regression (chosen) | 86.8% |

The 5-fold score on the training questions is lower, 0.72 on average (macro F1, which counts every group equally). I report both.

**What went wrong.** My first version had 11 groups. Questions like "how much tax will be cut from my salary?" went to "pay" and got an answer from the wrong section. I added the "ask HR" group with new examples, and those questions now go to a person.

## 4. Search

**What it does.** `src/helpdesk/search.py` finds the section that fits the question best.

**Why it is needed.** The answer comes from the section that search finds. If search picks the wrong section, everything after it is wrong too.

**How.** I cut long sections into their numbered parts, so a small detail is not lost in a long text. Then I give each part two scores. The keyword score counts matching words, and rare words count more. The meaning score compares the 384 numbers. The final score is mostly meaning, with a little keyword and a little topic.

**Options I compared.** This is how often the right section came first on 97 test questions.

| What is searched | Keyword | Meaning | Both |
|---|---|---|---|
| Law text only | 19.6% | 54.6% | 63.9% |
| Law and plain notes | 49.5% | 66.0% | 78.4% |
| Law, plain notes and past questions (chosen) | 60.8% | 74.2% | 82.5% |

The right section was in the top three 99% of the time with the last option. "Past questions" came later, and part 9 explains them.

**What went wrong.** A test showed that "leaves" and "leave" did not match in keyword search, because my code cut the word endings in the wrong order. I fixed the order. Nepali typed in English letters, like "birami bida kati din", also did badly. I added a small word list that changes those words to Nepali letters first.

## 5. Writing the answer

**What it does.** `src/helpdesk/engine.py` joins the steps. It shows the plain note of the section that was found. `src/helpdesk/llm.py` can also ask a small language model, Qwen3.5 0.8B, to write one short sentence from that section. This is called RAG: find first, then write only from what was found. The language model is off by default, and part 8 shows why.

**Why it is needed.** The law text is long and formal. A few simple words are easier for staff.

**Why this model.** My laptop has 8 GB of memory and no graphics card. This model is a 533 MB file and uses about 1.3 GB of memory. It runs on the laptop, so no question leaves the computer and there is no API cost. It can be swapped by changing one address in the settings.

**Safety checks.**

- If the topic model says the question is not about work, the app does not answer.
- If the search score is under 0.90, the question goes to HR.
- If the language model is on and says the section does not answer the question, it goes to HR.
- If its answer has a number that is not in the law text, the answer is thrown away and the plain note is shown.

**What went wrong.** At first the model said "not found" for easy questions, even when the answer was right there. It also copied the word "NEWEST" from my instructions into its answers. Long rules confuse a model this small. I made the rules shorter and showed it two examples. On the 48 tuning questions, right answers went from 18 to 25 of 34. The number check also did its job: once the model said a committee must be made "within 5 days", which is not in the law, and the answer was blocked.

I also tried letting it read the second-best section when the first one did not help. It fixed one question. But it also answered "how much tax will be cut from my salary?" with the provident fund rule. I took it out, because a wrong answer is worse than no answer.

The model can still pick the wrong fact from the right section. It once told a new father "14 weeks" when his leave is 15 days. So the page also shows the plain note under its sentence.

## 6. The API and database

**What it does.** `src/helpdesk/app.py` is a FastAPI service. `src/helpdesk/db.py` has two tables: questions and tickets. Every question is saved with its answer, score, time taken and feedback. A ticket is a question waiting for HR.

**Why it is needed.** Without a database nobody could see which questions fail. HR would also have no list to work from.

PostgreSQL also keeps the search numbers, using an add-on called pgvector (`src/helpdesk/vectors.py`). SQLite is used for tests and for a quick start.

The HR page needs a password. The person who asked gets a random code, kept in their browser, to read the reply. The log has only the page address and time, never the question.

## 7. The web pages

**What it does.** Staff type a question and see the section number, a short answer and the full law text. They can say if it helped, or ask for a person. HR sees the waiting questions, replies, and can type the right section number. HR also sees the main numbers: how many were answered, how many were sent to HR, and which topics come up most.

**Why it is needed.** People in an office will not use an API. HR needs one place to see the questions the app could not answer.

## 8. Testing the answers

**What it does.** `scripts/evaluate.py` runs a list of questions with known answers and counts what happened.

**Why it is needed.** A few good answers prove nothing. I wanted to know how often it is right, how often it is wrong, and how often it says "I don't know" when it should.

I kept three lists apart. Training questions teach the topic model and serve as past questions in search. The 48 tuning questions help me choose settings. The 129 test questions are only for the final score.

An answer is right when the section is right and the key fact is in the text, such as "12" for sick leave.

| Test questions | Plain notes | Small language model |
|---|---|---|
| Right answers, of 97 | 74 (76%) | 60 (62%) |
| Right section but weak answer | 0 | 7 |
| Answered from the wrong section | 13 | 11 |
| Sent to HR | 9 | 18 |
| Wrongly told "not a work question" | 1 | 1 |
| Correctly not answered, of 32 | 31 (97%) | 32 (100%) |
| When it answers, it is right | 84% | 77% |

**What I learned.** The language model was meant to help, but it made the answers worse. It sent easy questions to HR, and sometimes it said the opposite of the law. When asked "are employees allowed to start a trade union?" it said no. The law says yes. The tuning questions showed the same thing: 28 of 34 right with plain notes, and 25 at best with the model. So I turned it off by default. It can be turned on, and a bigger model may do better.

The English answers were also read one by one, because a simple check can be fooled. Four answers that counted as right were wrong or said two opposite things. Three that counted as weak were fine. So 62% is close, but it is not exact. The check is also a bit kind to the notes, because a note lists several facts and the key fact only has to be one of them.

By language, the plain notes got 49 of 64 right in English, 19 of 25 in Nepali and 6 of 8 in Nepali typed in English letters.

## 9. Learning from HR

**What it does.** When HR replies to a question, they can type the right section number, or 0 if the Act has no answer. `scripts/learn_from_hr.py` copies those corrections into `data/hr_corrections.csv`. The next training and search use them.

**Why it is needed.** Staff will always find new ways to ask. A help desk that never learns will keep making the same mistakes.

**Trying it out.** I had no real staff, so I wrote 80 new questions in a more chatty style, like "My stomach was bad for five days. Do I have to show something from the hospital?". I split them by chance into two halves. I looked at the mistakes only in the first half. The second half stayed hidden and was used only for measuring.

1. The first half showed 16 mistakes. I saved the right section for each one, the way HR would.
2. I trained again and measured the hidden half. It got worse. Right answers fell from 23 to 21 of 36.
3. The reason was simple. Chatty questions look like each other more than they look like law text. With only 16 saved questions, new questions were pulled to those few sections.
4. I gave the training questions a section number too, so every common section had saved examples. I also set a stricter limit for the score, from 0.87 to 0.90. I chose these with the tuning questions.
5. I measured the hidden half again.

| Hidden questions (36 with an answer in the Act) | Before | After |
|---|---|---|
| Right section came first in search | 63.9% | 77.8% |
| Right answers | 23 | 20 |
| Answers from the wrong section | 11 | 4 |
| Sent to HR | 1 | 11 |
| Wrongly told "not a work question" | 1 | 1 |

The app now gives fewer wrong answers and asks a person more often. When it does answer, it is right 83% of the time, up from 68%. Three fewer right answers is the price. For questions about pay and jobs I think that is a fair trade.

These numbers are without the language model, so they show only search and the topic model.

## 10. Tests, Docker and GitHub Actions

**What it does.** The `tests` folder checks the law data, the search, the safety checks, the API and the password. Docker Compose starts the database and the app together. GitHub Actions runs the tests on every push, with a real PostgreSQL.

**Why it is needed.** When I change one thing, the tests tell me if I broke another. Docker makes it run the same on another computer.

**Trying it out.** The app and PostgreSQL were started with Docker Compose on my laptop. Questions were answered in under 0.1 seconds and were still there after a restart. The HR page did not open without the password. The first start took 65 seconds, because the app changes all the law text into numbers and saves them. After that it starts in a few seconds. The app uses about 565 MB of memory.

**What went wrong.** The app could not start at first, because another project on my laptop was already using port 8000. The port is now a setting in `.env`.

GitHub Actions passed on the first push. It ran the tests with PostgreSQL and built the Docker image.

## Limits

- The questions were written for this project. They are not from real staff, so real use may give lower scores.
- The plain notes and the questions come from the same hand, which makes the test easier than real life.
- Only the Labour Act is covered. The Labour Rules, the Bonus Act, tax law and the Safe Motherhood Act are not. Maternity pay may be better under another law.
- The updates were read by eye from the official Nepali copy. A lawyer has not checked them.
- Nepali answers are fixed notes, not written for each question.
