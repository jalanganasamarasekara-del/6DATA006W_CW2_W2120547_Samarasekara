"""Phase 4.3 - Azure AI Content Safety wrapper (Hate, Violence, Sexual, SelfHarm)."""
import os

CATEGORIES = ["Hate", "Violence", "Sexual", "SelfHarm"]
DEFAULT_THRESHOLD = 2  # FourSeverityLevels returns 0, 2, 4, 6 -> block Low(2) and above


def is_blocked(severities, threshold=DEFAULT_THRESHOLD):
    """Pure function (unit-tested): block if ANY category reaches the threshold."""
    return any(sev >= threshold for sev in severities.values())


def analyse(text):
    from azure.ai.contentsafety import ContentSafetyClient
    from azure.ai.contentsafety.models import AnalyzeTextOptions
    from azure.core.credentials import AzureKeyCredential

    client = ContentSafetyClient(
        os.environ["CONTENT_SAFETY_ENDPOINT"], AzureKeyCredential(os.environ["CONTENT_SAFETY_KEY"])
    )
    result = client.analyze_text(
        AnalyzeTextOptions(text=text[:10000], categories=CATEGORIES, output_type="FourSeverityLevels")
    )
    return {
        str(getattr(item.category, "value", item.category)): int(item.severity or 0)
        for item in result.categories_analysis
    }


def check_text(text, threshold=DEFAULT_THRESHOLD):
    severities = analyse(text)
    return {"severities": severities, "blocked": is_blocked(severities, threshold)}
