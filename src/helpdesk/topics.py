"""Use the trained topic model. The weights are plain numbers in a JSON file."""
import json

import numpy as np

from .config import TOPIC_MODEL

# which chapters of the Act belong to each topic
CHAPTERS = {
    "leave": {9}, "maternity": {9}, "working_hours": {7}, "pay": {8, 16}, "benefits": {10},
    "contract": {2, 3, 4, 5, 6, 17}, "leaving": {21}, "conduct": {2, 20}, "safety": {12},
    "disputes": {2, 18, 19, 22, 23},
}


def topic_of(section, chapter):
    """The topic of a section. Section 0 means only HR can answer."""
    if not section:
        return "ask_hr"
    if section in (45, 46, 47, 81):
        return "maternity"
    if section in (3, 9):
        return "contract"
    if section in (4, 5, 6, 7):
        return "pay" if section == 7 else "conduct"
    if section == 8:
        return "disputes"
    for topic, chapters in CHAPTERS.items():
        if chapter in chapters:
            return topic
    return "contract"


class TopicModel:
    def __init__(self, path=TOPIC_MODEL):
        data = json.loads(path.read_text())
        self.topics = data["topics"]
        self.mean, self.scale, self.weights, self.bias = (
            np.array(data[k]) for k in ("mean", "scale", "weights", "bias"))

    def predict(self, vector):
        """Return {topic: chance}, biggest first."""
        score = self.weights @ ((vector - self.mean) / self.scale) + self.bias
        chance = np.exp(score - score.max())
        chance /= chance.sum()
        order = np.argsort(-chance)
        return {self.topics[i]: float(chance[i]) for i in order}
