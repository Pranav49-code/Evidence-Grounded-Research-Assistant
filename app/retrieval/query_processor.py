import re


class QueryProcessor:
    """
    Conservative academic query normalizer.
    """

    NORMALIZATION_RULES = [
        (re.compile(r"\bcompare\b", re.IGNORECASE), "evaluate"),
        (re.compile(r"\bcomparing\b", re.IGNORECASE), "evaluating"),
        (re.compile(r"\bcomparison\b", re.IGNORECASE), "evaluation"),
    ]

    def process(self, query: str) -> str:
        """
        Clean, normalize whitespace, and apply academic domain normalization.
        """
        if not query:
            return ""

        processed = query.strip()
        processed = re.sub(r"\s+", " ", processed)

        for pattern, replacement in self.NORMALIZATION_RULES:
            processed = pattern.sub(
                lambda match: replacement.capitalize()
                if match.group(0)[:1].isupper()
                else replacement,
                processed,
            )

        return processed
