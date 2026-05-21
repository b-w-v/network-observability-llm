"""
Evaluation Metrics as specified in Project Proposal Section 5

Metrics:
1. Diagnostic Accuracy - Correct root causes (>90%)
2. Retrieval Precision@5 - Relevant top-5 chunks (>85%)
3. Time to Resolution - Query to recommendation (<30s)
4. Hallucination Rate - Fabricated facts (<5%)
5. Tool Invocation Accuracy - Correct tool selection (>95%)
"""
import time
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional
from datetime import datetime


@dataclass
class MetricResult:
    """Result of a single metric evaluation"""
    metric_name: str
    score: float
    target: float
    passed: bool
    details: dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class BaseMetric(ABC):
    """Abstract base class for evaluation metrics"""
    
    def __init__(self, name: str, target: float):
        self.name = name
        self.target = target
    
    @abstractmethod
    def evaluate(self, **kwargs) -> MetricResult:
        """Evaluate the metric"""
        pass
    
    def _create_result(self, score: float, details: dict = None) -> MetricResult:
        """Create a metric result"""
        return MetricResult(
            metric_name=self.name,
            score=score,
            target=self.target,
            passed=score >= self.target,
            details=details or {},
        )


class DiagnosticAccuracyMetric(BaseMetric):
    """
    Diagnostic Accuracy: Percentage of correctly identified root causes
    Target: >90%
    
    Evaluates if the system correctly identifies the root cause of network issues.
    """
    
    def __init__(self, target: float = 0.90):
        super().__init__("Diagnostic Accuracy", target)
    
    def evaluate(
        self,
        predictions: list[str],
        ground_truths: list[str],
        partial_credit: bool = True,
    ) -> MetricResult:
        """
        Evaluate diagnostic accuracy.
        
        Args:
            predictions: List of predicted root causes
            ground_truths: List of actual root causes
            partial_credit: Whether to give partial credit for partially correct answers
        
        Returns:
            MetricResult with accuracy score
        """
        if len(predictions) != len(ground_truths):
            raise ValueError("Predictions and ground truths must have same length")
        
        if not predictions:
            return self._create_result(0.0, {"error": "No predictions provided"})
        
        correct = 0
        partial = 0
        results = []
        
        for pred, truth in zip(predictions, ground_truths):
            pred_lower = pred.lower()
            truth_lower = truth.lower()
            
            # Exact match
            if self._normalize(pred_lower) == self._normalize(truth_lower):
                correct += 1
                results.append({"prediction": pred, "truth": truth, "match": "exact"})
            # Partial match (key terms overlap)
            elif partial_credit and self._partial_match(pred_lower, truth_lower):
                partial += 0.5
                results.append({"prediction": pred, "truth": truth, "match": "partial"})
            else:
                results.append({"prediction": pred, "truth": truth, "match": "none"})
        
        total_score = (correct + partial) / len(predictions)
        
        return self._create_result(total_score, {
            "total_cases": len(predictions),
            "exact_matches": correct,
            "partial_matches": int(partial * 2),
            "no_matches": len(predictions) - correct - int(partial * 2),
            "detailed_results": results[:10],  # First 10 for brevity
        })
    
    def _normalize(self, text: str) -> str:
        """Normalize text for comparison"""
        # Remove punctuation and extra whitespace
        text = re.sub(r'[^\w\s]', '', text)
        return ' '.join(text.split())
    
    def _partial_match(self, pred: str, truth: str) -> bool:
        """Check for partial match based on key terms"""
        # Extract key network terms
        key_terms = [
            "acl", "route", "routing", "bgp", "ospf", "interface", "down",
            "blocked", "denied", "timeout", "mtu", "duplex", "vlan", "nat",
            "firewall", "dns", "dhcp", "spanning-tree", "loop", "broadcast",
        ]
        
        pred_terms = set(word for word in pred.split() if word in key_terms)
        truth_terms = set(word for word in truth.split() if word in key_terms)
        
        if not truth_terms:
            return False
        
        overlap = len(pred_terms & truth_terms) / len(truth_terms)
        return overlap >= 0.5


class RetrievalPrecisionMetric(BaseMetric):
    """
    Retrieval Precision@5: Relevant documents in top-5 retrieved chunks
    Target: >85%
    
    Evaluates the quality of RAG retrieval.
    """
    
    def __init__(self, target: float = 0.85, k: int = 5):
        super().__init__(f"Retrieval Precision@{k}", target)
        self.k = k
    
    def evaluate(
        self,
        retrieved_docs: list[list[str]],
        relevant_docs: list[set[str]],
    ) -> MetricResult:
        """
        Evaluate retrieval precision.
        
        Args:
            retrieved_docs: List of retrieved document lists (top-k for each query)
            relevant_docs: List of relevant document sets (ground truth for each query)
        
        Returns:
            MetricResult with precision score
        """
        if len(retrieved_docs) != len(relevant_docs):
            raise ValueError("Retrieved and relevant docs must have same length")
        
        if not retrieved_docs:
            return self._create_result(0.0, {"error": "No queries provided"})
        
        precisions = []
        
        for retrieved, relevant in zip(retrieved_docs, relevant_docs):
            # Take top-k
            top_k = retrieved[:self.k]
            
            if not top_k:
                precisions.append(0.0)
                continue
            
            # Count relevant in top-k
            relevant_count = sum(1 for doc in top_k if doc in relevant)
            precision = relevant_count / len(top_k)
            precisions.append(precision)
        
        avg_precision = sum(precisions) / len(precisions)
        
        return self._create_result(avg_precision, {
            "total_queries": len(retrieved_docs),
            "k": self.k,
            "per_query_precision": precisions[:10],  # First 10
            "queries_above_target": sum(1 for p in precisions if p >= self.target),
        })


class TimeToResolutionMetric(BaseMetric):
    """
    Time to Resolution: Latency from query to actionable recommendation
    Target: <30 seconds
    
    Measures system response time.
    """
    
    def __init__(self, target: float = 30.0):
        super().__init__("Time to Resolution", target)
    
    def evaluate(
        self,
        response_times: list[float],
    ) -> MetricResult:
        """
        Evaluate response time performance.
        
        Args:
            response_times: List of response times in seconds
        
        Returns:
            MetricResult with timing metrics
        """
        if not response_times:
            return self._create_result(0.0, {"error": "No response times provided"})
        
        avg_time = sum(response_times) / len(response_times)
        min_time = min(response_times)
        max_time = max(response_times)
        
        # For time, lower is better, so we check if avg <= target
        passed = avg_time <= self.target
        
        # Calculate percentiles
        sorted_times = sorted(response_times)
        p50_idx = len(sorted_times) // 2
        p95_idx = int(len(sorted_times) * 0.95)
        p99_idx = int(len(sorted_times) * 0.99)
        
        return MetricResult(
            metric_name=self.name,
            score=avg_time,
            target=self.target,
            passed=passed,
            details={
                "total_queries": len(response_times),
                "avg_seconds": round(avg_time, 3),
                "min_seconds": round(min_time, 3),
                "max_seconds": round(max_time, 3),
                "p50_seconds": round(sorted_times[p50_idx], 3),
                "p95_seconds": round(sorted_times[p95_idx] if p95_idx < len(sorted_times) else max_time, 3),
                "p99_seconds": round(sorted_times[p99_idx] if p99_idx < len(sorted_times) else max_time, 3),
                "queries_under_target": sum(1 for t in response_times if t <= self.target),
            },
        )
    
    @staticmethod
    def measure(func):
        """Decorator to measure function execution time"""
        async def wrapper(*args, **kwargs):
            start = time.perf_counter()
            result = await func(*args, **kwargs)
            elapsed = time.perf_counter() - start
            return result, elapsed
        return wrapper


class HallucinationRateMetric(BaseMetric):
    """
    Hallucination Rate: Percentage of responses containing fabricated network facts
    Target: <5%
    
    Detects when the LLM makes up information not grounded in context.
    """
    
    def __init__(self, target: float = 0.05):
        super().__init__("Hallucination Rate", target)
        
        # Known valid network entities for validation
        self.valid_protocols = {
            "bgp", "ospf", "eigrp", "rip", "isis", "static",
            "tcp", "udp", "icmp", "ip", "arp", "dhcp", "dns",
            "http", "https", "ssh", "telnet", "snmp", "ntp",
            "stp", "rstp", "mstp", "lacp", "vrrp", "hsrp", "glbp",
        }
    
    def evaluate(
        self,
        responses: list[str],
        contexts: list[str],
        known_entities: Optional[set[str]] = None,
    ) -> MetricResult:
        """
        Evaluate hallucination rate.
        
        Args:
            responses: List of LLM responses
            contexts: List of context/retrieved docs for each response
            known_entities: Set of valid entity names (devices, IPs, etc.)
        
        Returns:
            MetricResult with hallucination rate
        """
        if not responses:
            return self._create_result(0.0, {"error": "No responses provided"})
        
        hallucination_count = 0
        flagged_responses = []
        
        for i, (response, context) in enumerate(zip(responses, contexts)):
            hallucinations = self._detect_hallucinations(
                response, context, known_entities
            )
            
            if hallucinations:
                hallucination_count += 1
                flagged_responses.append({
                    "index": i,
                    "hallucinations": hallucinations[:5],  # First 5
                })
        
        rate = hallucination_count / len(responses)
        
        # For hallucination rate, lower is better
        passed = rate <= self.target
        
        return MetricResult(
            metric_name=self.name,
            score=rate,
            target=self.target,
            passed=passed,
            details={
                "total_responses": len(responses),
                "responses_with_hallucinations": hallucination_count,
                "hallucination_rate": round(rate * 100, 2),
                "flagged_responses": flagged_responses[:5],
            },
        )
    
    def _detect_hallucinations(
        self,
        response: str,
        context: str,
        known_entities: Optional[set[str]],
    ) -> list[str]:
        """Detect potential hallucinations in a response"""
        hallucinations = []
        response_lower = response.lower()
        context_lower = context.lower()
        
        # 1. Check for fabricated IP addresses not in context
        ip_pattern = r'\b(?:\d{1,3}\.){3}\d{1,3}\b'
        response_ips = set(re.findall(ip_pattern, response))
        context_ips = set(re.findall(ip_pattern, context))
        
        fabricated_ips = response_ips - context_ips
        # Filter out common/generic IPs
        generic_ips = {"0.0.0.0", "255.255.255.255", "127.0.0.1", "255.255.255.0"}
        fabricated_ips = fabricated_ips - generic_ips
        
        for ip in fabricated_ips:
            hallucinations.append(f"Fabricated IP: {ip}")
        
        # 2. Check for fabricated device names
        if known_entities:
            device_pattern = r'\b([a-z]+-(?:rtr|sw|fw|lb|ap)-\d+)\b'
            response_devices = set(re.findall(device_pattern, response_lower))
            fabricated_devices = response_devices - {e.lower() for e in known_entities}
            
            for device in fabricated_devices:
                hallucinations.append(f"Unknown device: {device}")
        
        # 3. Check for made-up interface names with impossible numbers
        interface_pattern = r'(?:gigabit|fast|ten)?ethernet\s*\d+/\d+/(\d+)'
        for match in re.finditer(interface_pattern, response_lower):
            port_num = int(match.group(1))
            if port_num > 48:  # Most switches have max 48 ports
                hallucinations.append(f"Impossible interface: {match.group(0)}")
        
        # 4. Check for fabricated VLAN IDs (>4094 is invalid)
        vlan_pattern = r'vlan\s*(\d+)'
        for match in re.finditer(vlan_pattern, response_lower):
            vlan_id = int(match.group(1))
            if vlan_id > 4094:
                hallucinations.append(f"Invalid VLAN: {vlan_id}")
        
        return hallucinations


class ToolAccuracyMetric(BaseMetric):
    """
    Tool Invocation Accuracy: Correct tool selection and parameter extraction
    Target: >95%
    
    Evaluates if the LLM selects the right tools with correct parameters.
    """
    
    def __init__(self, target: float = 0.95):
        super().__init__("Tool Invocation Accuracy", target)
    
    def evaluate(
        self,
        predicted_tools: list[dict],
        expected_tools: list[dict],
    ) -> MetricResult:
        """
        Evaluate tool invocation accuracy.
        
        Args:
            predicted_tools: List of predicted tool calls
                [{"tool": "device_status", "params": {"device": "router1"}}]
            expected_tools: List of expected tool calls
        
        Returns:
            MetricResult with accuracy score
        """
        if len(predicted_tools) != len(expected_tools):
            raise ValueError("Predicted and expected tools must have same length")
        
        if not predicted_tools:
            return self._create_result(0.0, {"error": "No tool calls provided"})
        
        correct_tool = 0
        correct_params = 0
        fully_correct = 0
        results = []
        
        for pred, expected in zip(predicted_tools, expected_tools):
            tool_match = pred.get("tool") == expected.get("tool")
            param_match = self._compare_params(
                pred.get("params", {}),
                expected.get("params", {}),
            )
            
            if tool_match:
                correct_tool += 1
            if param_match:
                correct_params += 1
            if tool_match and param_match:
                fully_correct += 1
            
            results.append({
                "predicted": pred,
                "expected": expected,
                "tool_correct": tool_match,
                "params_correct": param_match,
            })
        
        # Overall accuracy is fully correct / total
        accuracy = fully_correct / len(predicted_tools)
        
        return self._create_result(accuracy, {
            "total_invocations": len(predicted_tools),
            "fully_correct": fully_correct,
            "tool_name_correct": correct_tool,
            "params_correct": correct_params,
            "tool_accuracy": round(correct_tool / len(predicted_tools), 3),
            "param_accuracy": round(correct_params / len(predicted_tools), 3),
            "detailed_results": results[:10],
        })
    
    def _compare_params(self, pred_params: dict, expected_params: dict) -> bool:
        """Compare predicted parameters with expected"""
        if not expected_params:
            return True
        
        for key, expected_val in expected_params.items():
            pred_val = pred_params.get(key)
            
            if pred_val is None:
                return False
            
            # Normalize and compare
            if isinstance(expected_val, str) and isinstance(pred_val, str):
                if expected_val.lower() != pred_val.lower():
                    return False
            elif pred_val != expected_val:
                return False
        
        return True
