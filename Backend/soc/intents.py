from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


IntentName = Literal[
    "log_management",
    "alert_triage",
    "threat_lookup",
    "case_scheduling",
    "playbook_guidance",
    "security_profile",
]


@dataclass(frozen=True)
class ActionModule:
    name: IntentName
    label: str
    description: str
    examples: tuple[str, ...]


SOC_ACTION_MODULES: tuple[ActionModule, ...] = (
    ActionModule(
        name="log_management",
        label="Log File Management",
        description="Summarizes log files, extracts indicators, and organizes investigation notes.",
        examples=(
            "summarize failed login logs",
            "parse firewall deny events",
            "extract ips from authentication logs",
        ),
    ),
    ActionModule(
        name="alert_triage",
        label="Alert Categorization",
        description="Classifies alert intent, priority, and analyst next steps for SOC triage.",
        examples=(
            "classify this suspicious powershell alert",
            "triage brute force activity",
            "categorize endpoint detection",
        ),
    ),
    ActionModule(
        name="threat_lookup",
        label="Threat Intelligence Lookup",
        description="Routes indicator, CVE, hash, IP, and domain questions to intelligence workflows.",
        examples=(
            "lookup reputation for this domain",
            "check cve impact",
            "investigate suspicious hash",
        ),
    ),
    ActionModule(
        name="case_scheduling",
        label="SOC Scheduling",
        description="Plans analyst follow-ups, escalations, reminders, and handoff checklists.",
        examples=(
            "schedule a follow up for this incident",
            "create shift handoff notes",
            "remind me to review containment",
        ),
    ),
    ActionModule(
        name="playbook_guidance",
        label="Playbook Automation",
        description="Maps analyst requests to containment, eradication, and recovery playbook actions.",
        examples=(
            "what playbook applies to phishing",
            "contain suspected malware host",
            "steps for credential compromise",
        ),
    ),
    ActionModule(
        name="security_profile",
        label="Project Profile Search",
        description="Answers questions about Ayush's security assistant project, skills, and architecture.",
        examples=(
            "what did Ayush build",
            "explain the SOC assistant architecture",
            "which technologies are used",
        ),
    ),
)


_TRAINING_EXAMPLES: list[tuple[str, IntentName]] = [
    (example, module.name)
    for module in SOC_ACTION_MODULES
    for example in module.examples
]

_KEYWORDS: dict[IntentName, tuple[str, ...]] = {
    "log_management": ("log", "logs", "syslog", "firewall", "failed login", "event"),
    "alert_triage": ("alert", "triage", "severity", "categorize", "incident", "edr"),
    "threat_lookup": ("threat", "lookup", "ioc", "cve", "hash", "domain", "ip", "reputation"),
    "case_scheduling": ("schedule", "remind", "handoff", "follow up", "shift", "calendar"),
    "playbook_guidance": ("playbook", "contain", "eradicate", "recover", "phishing", "malware"),
    "security_profile": ("ayush", "project", "architecture", "skills", "accuracy", "solid"),
}


_classifier = None


def _get_classifier():
    global _classifier
    if _classifier is not None:
        return _classifier

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import Pipeline
    except Exception:
        _classifier = False
        return None

    texts = [text for text, _intent in _TRAINING_EXAMPLES]
    labels = [intent for _text, intent in _TRAINING_EXAMPLES]
    model = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), stop_words="english")),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )
    model.fit(texts, labels)
    _classifier = model
    return model


def _keyword_classify(query: str) -> tuple[IntentName, float]:
    normalized = query.lower()
    scores = {
        intent: sum(1 for keyword in keywords if keyword in normalized)
        for intent, keywords in _KEYWORDS.items()
    }
    best_intent = max(scores, key=scores.get)
    best_score = scores[best_intent]
    if best_score == 0:
        return "security_profile", 0.42
    return best_intent, min(0.62 + (best_score * 0.08), 0.89)


def classify_intent(query: str) -> dict:
    """
    Classify SOC analyst requests into action modules.

    Uses scikit-learn when available and falls back to deterministic keyword
    routing so the API stays usable in minimal local environments.
    """
    model = _get_classifier()
    if model:
        intent = model.predict([query])[0]
        confidence = 0.89
    else:
        intent, confidence = _keyword_classify(query)

    module = next(item for item in SOC_ACTION_MODULES if item.name == intent)
    return {
        "intent": intent,
        "label": module.label,
        "confidence": confidence,
        "module": {
            "name": module.name,
            "label": module.label,
            "description": module.description,
        },
    }
