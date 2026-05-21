"""
Evaluation Module for Network Observability LLM System

Implements all metrics from the project proposal:
- Diagnostic Accuracy (>90%)
- Retrieval Precision@5 (>85%)
- Time to Resolution (<30s)
- Hallucination Rate (<5%)
- Tool Invocation Accuracy (>95%)
"""
from .metrics import (
    DiagnosticAccuracyMetric,
    RetrievalPrecisionMetric,
    TimeToResolutionMetric,
    HallucinationRateMetric,
    ToolAccuracyMetric,
)
from .harness import EvaluationHarness
from .ablations import AblationStudy
from .baselines import BaselineComparison

__all__ = [
    "DiagnosticAccuracyMetric",
    "RetrievalPrecisionMetric", 
    "TimeToResolutionMetric",
    "HallucinationRateMetric",
    "ToolAccuracyMetric",
    "EvaluationHarness",
    "AblationStudy",
    "BaselineComparison",
]
