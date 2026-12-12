"""A small architecture spec that meets the architecture standard's computed checks, and its viewer and plan."""

import copy
from typing import Any

BACKOFF = "exponential, jitter, cap 200 ms"

SPEC: dict[str, Any] = {
    "context": {"purpose": "Notes for consultants. It answers R-01.", "requirements": ["R-01"], "external": [],
                "actors": [{"id": "user", "kind": "person"}]},
    "quality": [
        {"id": "Q-lat", "attribute": "latency", "target": 300, "unit": "ms", "percentile": 95,
         "path": ["web", "api", "db"]},
        {"id": "Q-av", "attribute": "availability", "target": 99.9, "path": ["web", "api", "db"]},
        {"id": "Q-rec", "attribute": "recovery", "rpo_minutes": 15, "rto_minutes": 60},
    ],
    "components": [
        {"id": "web", "kind": "frontend", "item": "web", "build": "built", "adr": "ADR-1", "actors": ["user"],
         "latency_budget_ms": 90, "availability": {"value": 99.95, "source": "R-01"}},
        {"id": "api", "kind": "service", "item": "api", "build": "built", "adr": "ADR-1", "latency_budget_ms": 80,
         "availability": {"value": 99.95, "assumption": "two instances"}},
        {"id": "db", "kind": "store", "item": "db", "build": "managed", "adr": "ADR-2", "latency_budget_ms": 10,
         "availability": {"value": 99.99, "source": "AWS SLA"},
         "backup": {"interval_minutes": 5, "restore_minutes": 30, "restore_source": "snapshots"}},
    ],
    "interfaces": [
        {"id": "I-web-api", "from": "web", "to": "api", "style": "sync", "timeout_ms": 40, "retries": 1,
         "backoff": BACKOFF, "authz": "roles", "writes": False, "errors": "glyphh error shape"},
        {"id": "I-api-db", "from": "api", "to": "db", "style": "sync", "timeout_ms": 20, "retries": 1,
         "backoff": BACKOFF, "authz": "db role", "writes": True, "entities": ["D-note"]},
    ],
    "data": [{"id": "D-note", "owner": "db", "classification": "confidential"}],
    "boundaries": [{"id": "B-edge", "components": ["web"]}, {"id": "B-core", "components": ["api", "db"]}],
    "controls": [{"id": "C-1", "text": "OIDC", "standard": "ASVS"}],
    "threats": [
        {"id": "T-1", "interface": "I-web-api", "category": "spoofing", "threat": "x", "mitigation": "C-1"},
        {"id": "T-2", "interface": "I-web-api", "category": "tampering", "threat": "x", "accepted_risk": "R-1"},
    ],
    "failures": [
        {"id": f"F-{c}-{m}", "component": c, "mode": m, "detection": "alert", "effect": "slow", "mitigation": "retry",
         "recovery": "restart"} for c, m in (("web", "crash"), ("api", "crash"), ("db", "unavailable"),
                                             ("db", "data-lost"), ("db", "replica-lag"))
    ],
    "deployment": [
        {"component": "web", "environment": "production", "instances": {"min": 2, "max": 4}},
        {"component": "api", "environment": "production", "instances": {"min": 2, "max": 4}},
        {"component": "db", "environment": "production", "instances": {"min": 1}},
    ],
    "observability": {"traces": {"tool": "OpenTelemetry", "propagation": "w3c"}},
    "decisions": [
        {"id": "ADR-1", "title": "Python services", "alternatives": [{"option": "Go"}, {"option": "Node"}],
         "affects": ["Q-lat"]},
        {"id": "ADR-2", "title": "Managed Postgres", "alternatives": [{"option": "self-run"}, {"option": "Aurora"}],
         "affects": ["R-1"]},
    ],
    "trace": [{"requirement": "R-01", "met_by": ["web", "api"]}],
    "cost": {"currency": "GBP", "lines": [
        {"id": "L-1", "environment": "production", "component": "api", "quantity": 2, "unit_price": 10, "monthly": 20,
         "source": "fly.io/pricing", "read_at": "2026-12-11"}], "total_monthly": {"production": 20}},
    "risks": [{"id": "R-1", "description": "db is one instance", "likelihood": 4, "impact": 4, "mitigation": "PITR",
               "acceptance": "", "owner": "ops"}],
    "patterns": [{
        "pattern": "glyphh/pattern/postgres@^1", "as": "db", "components": ["db"], "adr": "ADR-2",
        "schemas": [{"name": "app", "owner": "api"}],
        "roles": [{"kind": "app", "owner": "api", "component": "api", "statement_timeout_ms": 20,
                   "idle_in_transaction_timeout_ms": 1000}],
        "connections": {"max_connections": 100, "pools": {"api": 8}, "migration": 2, "operator": 2,
                        "pooler": {"kind": "pgbouncer", "server_pool": 50}},
        "pitr_days": 7, "drill": {"restore_minutes": 30}}],
    "dismiss": [],
}

VIEWER = {"layers": [{"id": "app", "zones": [{"items": [{"id": "web"}, {"id": "api"}, {"id": "db"}]}]},
                     {"id": "outside", "zones": [{"items": [{"id": "user"}]}]}]}

PLAN = {"phases": [{"id": "p1", "name": "First", "steps": [
    {"id": "s1", "title": "Database", "components": ["db"], "files": ["migrations/*.sql"]},
    {"id": "s2", "title": "API", "components": ["api"], "after": ["s1"]}]}]}


def spec() -> dict[str, Any]:
    return copy.deepcopy(SPEC)
