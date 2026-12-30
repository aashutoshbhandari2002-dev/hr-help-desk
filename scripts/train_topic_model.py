"""Train the model that sorts a question into an HR topic."""
import json
import sys
from pathlib import Path

import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from helpdesk.config import DATA, TOPIC_MODEL  # noqa: E402
from helpdesk.embedder import Embedder  # noqa: E402
from helpdesk.language import to_search_text  # noqa: E402

SEED = 42


def scores(true, guess):
    return {"accuracy": round(float(accuracy_score(true, guess)), 3),
            "macro_f1": round(float(f1_score(true, guess, average="macro", zero_division=0)), 3)}


def main():
    train = pd.concat([pd.read_csv(DATA / "topic_train.csv"),
                       pd.read_csv(DATA / "hr_corrections.csv")], ignore_index=True)
    # the test list is only used here at the very end, never for choosing
    test = pd.read_csv(DATA / "test_questions.csv")
    assert not set(train.question.str.lower()) & set(test.question.str.lower())

    embedder = Embedder()
    texts = {"train": train.question.map(to_search_text), "test": test.question.map(to_search_text)}
    vectors = {k: embedder.questions(v) for k, v in texts.items()}
    folds = StratifiedKFold(5, shuffle=True, random_state=SEED)

    options = {
        "always the biggest topic": (DummyClassifier(), "words"),
        "keyword counts (TF-IDF)": (make_pipeline(
            TfidfVectorizer(ngram_range=(1, 2), token_pattern=r"\S+"),
            LogisticRegression(alpha=0.1, max_iter=2000, class_weight="balanced")), "words"),
        "letter groups (TF-IDF)": (make_pipeline(
            TfidfVectorizer(ngram_range=(2, 5), analyzer="char_wb"),
            LogisticRegression(alpha=0.1, max_iter=2000, class_weight="balanced")), "words"),
    }
    for a in (100, 30, 10, 3):
        options[f"meaning vectors, alpha={a}"] = (make_pipeline(
            StandardScaler(),
            LogisticRegression(alpha=a, max_iter=3000, class_weight="balanced")), "vectors")

    results, best, best_score = {}, None, 0
    for name, (model, kind) in options.items():
        x = {k: (texts if kind == "words" else vectors)[k] for k in texts}
        cv = cross_val_score(model, x["train"], train.topic, cv=folds, scoring="f1_macro").mean()
        model.fit(x["train"], train.topic)
        guess = model.predict(x["test"])
        results[name] = {"cv_macro_f1": round(float(cv), 3), **scores(test.topic, guess)}
        print(f"{name:28}", results[name])
        if kind == "vectors" and cv > best_score:
            best, best_score, best_name, best_guess = model, cv, name, guess

    scaler, lr = best.steps[0][1], best.steps[1][1]
    TOPIC_MODEL.parent.mkdir(exist_ok=True)
    TOPIC_MODEL.write_text(json.dumps({
        "topics": lr.classes_.tolist(),
        "mean": scaler.mean_.round(6).tolist(), "scale": scaler.scale_.round(6).tolist(),
        "weights": lr.coef_.round(6).tolist(), "bias": lr.intercept_.round(6).tolist()}))

    by_language = {l: scores(test.topic[test.language == l], best_guess[test.language == l])
                   for l in ("en", "ne", "rom")}
    report = {"train_questions": len(train), "test_questions": len(test), "chosen": best_name,
              "models": results, "chosen_by_language": by_language,
              "per_topic": classification_report(test.topic, best_guess, output_dict=True, zero_division=0),
              "labels": lr.classes_.tolist(),
              "confusion": confusion_matrix(test.topic, best_guess, labels=lr.classes_).tolist()}
    (ROOT / "docs" / "topic_results.json").write_text(json.dumps(report, indent=1))
    print("\nChosen:", best_name, by_language)
    print(classification_report(test.topic, best_guess, zero_division=0))


if __name__ == "__main__":
    main()
