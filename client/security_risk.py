"""SEC-001-D2: deterministic review signals from one trusted D1 snapshot.

No actor attribution, probability, external input, network I/O or enforcement.
A co-occurrence is only multiple decision codes within a shared time window.
"""
from types import MappingProxyType

POLICY_VERSION = "SEC-001-D2-v1"
# Review priorities are operational policy, not exploitability ratings.
GROUPS = MappingProxyType({
    "CONFIG_INTEGRITY": ("configuration", "HIGH", ("CONFIG_REJECTED",)),
    "AUTH_PRESSURE": ("security", "MEDIUM", ("AUTH_DENIED", "AUTH_RATE_LIMIT")),
    "REQUEST_BOUNDARY": ("security", "MEDIUM", (
        "BODY_LIMIT", "CROSS_SITE", "FORM_REJECTED", "CSRF_REJECTED",
        "SIM_SOURCE_DENIED", "SIM_OPERATION_DENIED", "SIM_INPUT_DENIED")),
    "ACCESS_PRESSURE": ("security", "MEDIUM", ("ACCESS_DENIED", "DEVELOPER_DENIED")),
    "SERVICE_AVAILABILITY": ("availability", "MEDIUM", (
        "AUTH_BUSY", "AUTH_BACKEND_ERROR", "SESSION_CAPACITY", "SIM_TRANSPORT_ERROR")),
    "SESSION_CONTENTION": ("availability", "LOW", ("AUTH_DUPLICATE", "SESSION_CONFLICT")),
})
# Require two observations per code and two distinct codes. A pair of
# isolated observations is not a correlated-review trigger.
MIN_PER_CODE = 2
MIN_DISTINCT_CODES = 2


def assess(rules):
    """Pure projection of fixed internal D1 rules, not an external API.

    D1 counts are capped at their individual thresholds, sufficient for
    these comparisons. No new history or actor identifiers are retained.
    """
    groups = {}
    reviews = {"configuration": [], "security": [], "availability": []}
    observed = False
    for name, (domain, priority, codes) in GROUPS.items():
        present = [code for code in codes if rules[code]["recent_count_capped"] > 0]
        individual = [code for code in codes if rules[code]["alert"]]
        repeated = [code for code in codes
                    if rules[code]["recent_count_capped"] >= MIN_PER_CODE]
        correlated = len(repeated) >= MIN_DISTINCT_CODES
        observed = observed or bool(present)
        if individual and correlated:
            trigger = "BOTH"
        elif individual:
            trigger = "RULE_THRESHOLD"
        elif correlated:
            trigger = "MULTI_CODE_WINDOW"
        else:
            trigger = "NONE"
        if trigger != "NONE":
            reviews[domain].append(name)
        groups[name] = {
            "domain": domain,
            "review_priority": priority,
            "observed_codes": present,
            "threshold_codes": individual,
            "repeated_codes": repeated,
            "trigger": trigger,
            "review_required": trigger != "NONE",
        }
    if reviews["configuration"]:
        status = "URGENT_REVIEW"
    elif any(reviews.values()):
        status = "REVIEW"
    elif observed:
        status = "OBSERVED"
    else:
        status = "QUIET"
    return {
        "schema_version": 1,
        "policy_version": POLICY_VERSION,
        "status": status,
        "mode": "observe_only",
        "attribution": "not_assessed",
        "enforcement": "none",
        "correlation": {
            "min_per_code": MIN_PER_CODE,
            "min_distinct_codes": MIN_DISTINCT_CODES,
            "scope": "same_instance_same_window",
        },
        "reviews": reviews,
        "groups": groups,
    }
