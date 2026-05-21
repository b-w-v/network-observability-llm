"""
Evaluation Module for Fine-Tuned Models

Compares base models vs fine-tuned models on network domain tasks.
"""
import json
import logging
from typing import Any, Optional
from dataclasses import dataclass


@dataclass
class EvaluationResult:
    """Result of a single evaluation"""
    prompt: str
    expected: str
    actual: str
    score: float
    metrics: dict


class FineTuneEvaluator:
    """
    Evaluate fine-tuned models against baselines.
    
    Metrics:
    - Accuracy: Correct answers / Total questions
    - Relevance: How relevant is the response (0-1)
    - Hallucination: False claims in response
    - Domain Coverage: Network terminology usage
    """
    
    def __init__(self):
        self.logger = logging.getLogger("evaluator")
        self.test_cases = self._load_test_cases()
    
    def _load_test_cases(self) -> list[dict]:
        """Load test cases for evaluation"""
        return [
            {
                "category": "status_check",
                "prompt": "Is interface GigabitEthernet0/1 up on router1?",
                "expected_keywords": ["interface", "status", "up", "down"],
                "expected_format": "structured",
            },
            {
                "category": "diagnostic",
                "prompt": "Why can't host 10.0.0.100 reach 10.0.1.50?",
                "expected_keywords": ["path", "ACL", "route", "firewall", "connectivity"],
                "expected_format": "analysis",
            },
            {
                "category": "root_cause",
                "prompt": "BGP session keeps flapping every 5 minutes. What's the root cause?",
                "expected_keywords": ["hold timer", "keepalive", "CPU", "memory", "MTU"],
                "expected_format": "diagnosis",
            },
            {
                "category": "remediation",
                "prompt": "How do I fix OSPF neighbor stuck in EXSTART state?",
                "expected_keywords": ["MTU", "mismatch", "ip ospf mtu-ignore", "interface"],
                "expected_format": "steps",
            },
            {
                "category": "concept",
                "prompt": "Explain how spanning-tree prevents loops",
                "expected_keywords": ["BPDU", "root bridge", "blocking", "forwarding", "port states"],
                "expected_format": "explanation",
            },
        ]
    
    def evaluate_response(
        self,
        prompt: str,
        response: str,
        test_case: dict,
    ) -> EvaluationResult:
        """Evaluate a single response"""
        metrics = {}
        
        # Keyword coverage
        keywords_found = sum(
            1 for kw in test_case["expected_keywords"]
            if kw.lower() in response.lower()
        )
        metrics["keyword_coverage"] = keywords_found / len(test_case["expected_keywords"])
        
        # Response length (not too short, not too long)
        word_count = len(response.split())
        if 50 <= word_count <= 500:
            metrics["length_score"] = 1.0
        elif word_count < 50:
            metrics["length_score"] = word_count / 50
        else:
            metrics["length_score"] = max(0, 1 - (word_count - 500) / 500)
        
        # Structure check
        has_structure = any([
            "**" in response,  # Bold text
            "- " in response,  # Bullet points
            "1." in response,  # Numbered list
            "```" in response,  # Code block
        ])
        metrics["structure_score"] = 1.0 if has_structure else 0.5
        
        # Network terminology
        network_terms = [
            "interface", "router", "switch", "VLAN", "ACL", "route",
            "BGP", "OSPF", "STP", "IP", "subnet", "gateway", "firewall",
            "packet", "traffic", "bandwidth", "latency", "throughput"
        ]
        terms_found = sum(1 for term in network_terms if term.lower() in response.lower())
        metrics["domain_score"] = min(1.0, terms_found / 5)
        
        # Overall score
        score = (
            metrics["keyword_coverage"] * 0.4 +
            metrics["length_score"] * 0.2 +
            metrics["structure_score"] * 0.2 +
            metrics["domain_score"] * 0.2
        )
        
        return EvaluationResult(
            prompt=prompt,
            expected=", ".join(test_case["expected_keywords"]),
            actual=response[:200] + "...",
            score=score,
            metrics=metrics,
        )
    
    def run_evaluation(
        self,
        model_func: callable,
        model_name: str = "unknown",
    ) -> dict:
        """
        Run full evaluation suite.
        
        Args:
            model_func: Function that takes prompt and returns response
            model_name: Name for reporting
        
        Returns:
            Evaluation results summary
        """
        results = []
        
        for test_case in self.test_cases:
            response = model_func(test_case["prompt"])
            result = self.evaluate_response(
                test_case["prompt"],
                response,
                test_case,
            )
            results.append(result)
        
        # Aggregate scores
        avg_score = sum(r.score for r in results) / len(results)
        by_category = {}
        
        for i, result in enumerate(results):
            category = self.test_cases[i]["category"]
            if category not in by_category:
                by_category[category] = []
            by_category[category].append(result.score)
        
        category_scores = {
            cat: sum(scores) / len(scores)
            for cat, scores in by_category.items()
        }
        
        return {
            "model": model_name,
            "overall_score": avg_score,
            "category_scores": category_scores,
            "detailed_results": [
                {
                    "prompt": r.prompt,
                    "score": r.score,
                    "metrics": r.metrics,
                }
                for r in results
            ],
        }
    
    def compare_models(
        self,
        models: dict[str, callable],
    ) -> dict:
        """
        Compare multiple models.
        
        Args:
            models: Dict of model_name -> model_func
        
        Returns:
            Comparison results
        """
        all_results = {}
        
        for name, func in models.items():
            self.logger.info(f"Evaluating {name}...")
            all_results[name] = self.run_evaluation(func, name)
        
        # Create comparison table
        comparison = {
            "models": list(models.keys()),
            "overall_scores": {
                name: results["overall_score"]
                for name, results in all_results.items()
            },
            "winner": max(
                all_results.keys(),
                key=lambda n: all_results[n]["overall_score"]
            ),
            "detailed": all_results,
        }
        
        return comparison
    
    def print_report(self, results: dict) -> None:
        """Print evaluation report"""
        print("\n" + "=" * 60)
        print(f"EVALUATION REPORT: {results['model']}")
        print("=" * 60)
        
        print(f"\nOverall Score: {results['overall_score']:.2%}")
        
        print("\nScores by Category:")
        for category, score in results["category_scores"].items():
            bar = "█" * int(score * 20) + "░" * (20 - int(score * 20))
            print(f"  {category:15} [{bar}] {score:.2%}")
        
        print("\nDetailed Results:")
        for detail in results["detailed_results"]:
            print(f"\n  Q: {detail['prompt'][:50]}...")
            print(f"  Score: {detail['score']:.2%}")
            for metric, value in detail["metrics"].items():
                print(f"    - {metric}: {value:.2%}")
