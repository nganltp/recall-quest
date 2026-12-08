"""Suggest editable icons from the application's SVG icon set."""

ICON_NAMES = ("book", "brain", "code", "network", "eye", "message", "calculator", "flask", "globe", "music", "chart", "leaf", "palette", "briefcase")


def suggest_icon(subject):
    name = subject.casefold()
    rules = (
        ("brain", ("machine learning", "artificial intelligence", "psychology", "neuroscience", " ai")),
        ("network", ("deep learning", "network", "system", "distributed")),
        ("code", ("python", "programming", "javascript", "software", "code", "java", "sql", "computer science")),
        ("eye", ("vision", "photograph")),
        ("message", ("language", "english", "writing", "communication", "nlp")),
        ("calculator", ("math", "algebra", "calculus", "statistic")),
        ("flask", ("chemistry", "physics", "science", "medicine")),
        ("leaf", ("biology", "ecology", "environment", "plant")),
        ("globe", ("geography", "history", "world", "travel")),
        ("music", ("music", "piano", "guitar")),
        ("palette", ("design", "drawing", "art")),
        ("chart", ("finance", "economics", "accounting", "data")),
        ("briefcase", ("business", "management", "marketing")),
    )
    return next((icon for icon, keywords in rules if any(word in name for word in keywords)), "book")


def validate_icon(value):
    # An empty string represents an explicitly removed icon; NULL remains legacy auto-selection.
    if value == "":
        return value
    if value not in ICON_NAMES:
        raise ValueError("Select an available subject icon.")
    return value
