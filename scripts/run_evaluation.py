#!/usr/bin/env python3
"""
Run Evaluation Suite for Network Observability LLM System

This script runs all evaluation metrics and ablation studies as specified
in the IISc project proposal.

Metrics (Section 5 of proposal):
1. Diagnostic Accuracy (>90%)
2. Retrieval Precision@5 (>85%)
3. Time to Resolution (<30s)
4. Hallucination Rate (<5%)
5. Tool Invocation Accuracy (>95%)

Ablation Studies:
1. Graph RAG vs Vector RAG vs Hybrid
2. Topology encoding comparison
3. Few-shot vs Fine-tuned
4. Context window size impact
5. Chunking strategies

Baselines:
1. BM25 keyword search
2. Standard Vector RAG
3. Direct LLM (no retrieval)
4. Rule-based expert system
"""
import asyncio
import argparse
import json
import sys
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.evaluation import (
    EvaluationHarness,
    AblationStudy,
    BaselineComparison,
)


async def run_metrics_evaluation(test_data_path: str = None):
    """Run all metric evaluations"""
    print("\n" + "=" * 60)
    print("RUNNING METRICS EVALUATION")
    print("=" * 60)
    
    harness = EvaluationHarness(model_name="gpt-4o")
    
    # Load test data
    if test_data_path and Path(test_data_path).exists():
        with open(test_data_path) as f:
            test_data = json.load(f)
    else:
        test_data = None  # Use default
    
    # Run evaluation
    report = await harness.run_full_evaluation(test_data=test_data)
    
    # Print results
    harness.print_report(report)
    
    # Save report
    output_dir = Path("results")
    output_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report.to_json(str(output_dir / f"eval_report_{timestamp}.json"))
    
    print(f"\nReport saved to results/eval_report_{timestamp}.json")
    
    return report


async def run_ablation_studies(test_data_path: str = None):
    """Run all ablation studies"""
    print("\n" + "=" * 60)
    print("RUNNING ABLATION STUDIES")
    print("=" * 60)
    
    study = AblationStudy()
    
    # Load test data
    if test_data_path and Path(test_data_path).exists():
        with open(test_data_path) as f:
            test_data = json.load(f)
    else:
        test_data = {"diagnostics": [], "retrieval": []}
    
    # Run each ablation study
    print("\n1. RAG Architecture Ablation (Graph vs Vector vs Hybrid)")
    print("-" * 40)
    rag_report = await study.run_rag_architecture_ablation(test_data)
    study.print_report(rag_report)
    
    print("\n2. Topology Encoding Ablation")
    print("-" * 40)
    encoding_report = await study.run_topology_encoding_ablation(test_data)
    study.print_report(encoding_report)
    
    print("\n3. Learning Strategy Ablation (Few-shot vs Fine-tuned)")
    print("-" * 40)
    learning_report = await study.run_learning_strategy_ablation(test_data)
    study.print_report(learning_report)
    
    print("\n4. Context Window Size Ablation")
    print("-" * 40)
    context_report = await study.run_context_window_ablation(test_data)
    study.print_report(context_report)
    
    print("\n5. Chunking Strategy Ablation")
    print("-" * 40)
    chunking_report = await study.run_chunking_strategy_ablation(test_data)
    study.print_report(chunking_report)
    
    return [rag_report, encoding_report, learning_report, context_report, chunking_report]


async def run_baseline_comparison(test_data_path: str = None):
    """Run baseline comparisons"""
    print("\n" + "=" * 60)
    print("RUNNING BASELINE COMPARISONS")
    print("=" * 60)
    
    comparison = BaselineComparison()
    
    # Load test data
    if test_data_path and Path(test_data_path).exists():
        with open(test_data_path) as f:
            test_data = json.load(f)
        test_cases = test_data.get("diagnostics", [])
    else:
        test_cases = [
            {"query": "Why is BGP down?", "root_cause": "BGP neighbor misconfiguration"},
            {"query": "Interface Gi0/1 down", "root_cause": "Interface shutdown"},
            {"query": "ACL blocking traffic", "root_cause": "ACL rule order issue"},
        ]
    
    # Sample runbooks for BM25 indexing
    runbooks = [
        "BGP troubleshooting: Check neighbor configuration, verify AS numbers, check TCP 179 connectivity.",
        "Interface troubleshooting: Check physical connectivity, verify no shutdown, check error counters.",
        "ACL troubleshooting: Review rule order, check implicit deny, verify hit counters.",
        "OSPF troubleshooting: Check neighbor state, verify area config, check MTU settings.",
        "Routing troubleshooting: Verify routing table, check next-hop, review protocol status.",
    ]
    
    # Run comparison
    report = await comparison.run_comparison(test_cases, runbooks)
    
    # Print results
    comparison.print_report(report)
    
    # Save report
    output_dir = Path("results")
    output_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with open(output_dir / f"baseline_comparison_{timestamp}.json", 'w') as f:
        json.dump(report.to_dict(), f, indent=2)
    
    print(f"\nReport saved to results/baseline_comparison_{timestamp}.json")
    
    return report


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Run evaluation suite for Network Observability LLM System"
    )
    parser.add_argument(
        "--mode",
        choices=["all", "metrics", "ablations", "baselines"],
        default="all",
        help="Which evaluations to run",
    )
    parser.add_argument(
        "--test-data",
        type=str,
        default="data/test_dataset.json",
        help="Path to test dataset JSON file",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="results",
        help="Directory for output reports",
    )
    
    args = parser.parse_args()
    
    # Create output directory
    Path(args.output_dir).mkdir(exist_ok=True)
    
    print("=" * 60)
    print("LLM-POWERED NETWORK OBSERVABILITY - EVALUATION SUITE")
    print("=" * 60)
    print(f"\nMode: {args.mode}")
    print(f"Test data: {args.test_data}")
    print(f"Output directory: {args.output_dir}")
    
    if args.mode in ["all", "metrics"]:
        await run_metrics_evaluation(args.test_data)
    
    if args.mode in ["all", "ablations"]:
        await run_ablation_studies(args.test_data)
    
    if args.mode in ["all", "baselines"]:
        await run_baseline_comparison(args.test_data)
    
    print("\n" + "=" * 60)
    print("EVALUATION COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
