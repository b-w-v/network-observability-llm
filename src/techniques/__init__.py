"""
Advanced LLM Techniques Module

Implements various LLM techniques used in the project:
- Prompt Engineering
- Few-Shot Learning
- Chain-of-Thought
- Self-Consistency
- RAG Optimization
"""
from .prompt_engineering import PromptTemplates, PromptOptimizer
from .few_shot import FewShotLearner
from .chain_of_thought import ChainOfThoughtReasoner
from .self_consistency import SelfConsistencyChecker

__all__ = [
    "PromptTemplates",
    "PromptOptimizer", 
    "FewShotLearner",
    "ChainOfThoughtReasoner",
    "SelfConsistencyChecker",
]
