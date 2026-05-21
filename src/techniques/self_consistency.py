"""
Self-Consistency Technique for Improved Accuracy

Generates multiple reasoning paths and selects the most consistent answer.
Particularly useful for complex diagnostic questions.
"""
from collections import Counter
from typing import Any, Optional
import asyncio


class SelfConsistencyChecker:
    """
    Implements self-consistency checking for network diagnostics.
    
    Generates multiple answers and selects the most common one,
    improving reliability on complex questions.
    """
    
    def __init__(self, n_samples: int = 5, temperature: float = 0.7):
        """
        Args:
            n_samples: Number of reasoning paths to generate
            temperature: LLM temperature for diversity (higher = more diverse)
        """
        self.n_samples = n_samples
        self.temperature = temperature
    
    async def generate_samples(
        self,
        prompt: str,
        llm_func: callable,
    ) -> list[str]:
        """Generate multiple reasoning samples"""
        tasks = [
            llm_func(prompt, temperature=self.temperature)
            for _ in range(self.n_samples)
        ]
        
        # Run all samples in parallel
        responses = await asyncio.gather(*tasks)
        return responses
    
    def extract_answer(self, response: str) -> Optional[str]:
        """Extract the final answer/root cause from a response"""
        # Look for common answer patterns
        patterns = [
            "root cause:",
            "root cause is",
            "the cause is",
            "problem is",
            "issue is",
            "answer:",
        ]
        
        response_lower = response.lower()
        
        for pattern in patterns:
            if pattern in response_lower:
                idx = response_lower.index(pattern)
                # Extract the sentence containing the answer
                end_idx = response.find('.', idx)
                if end_idx == -1:
                    end_idx = response.find('\n', idx)
                if end_idx == -1:
                    end_idx = min(idx + 200, len(response))
                
                answer = response[idx:end_idx].strip()
                return answer
        
        # If no pattern found, return first 100 chars
        return response[:100].strip()
    
    def find_consensus(self, answers: list[str]) -> tuple[str, float]:
        """
        Find the consensus answer among multiple samples.
        
        Returns:
            Tuple of (consensus_answer, confidence_score)
        """
        if not answers:
            return "No answers generated", 0.0
        
        # Normalize answers for comparison
        normalized = []
        for ans in answers:
            # Simple normalization: lowercase, remove extra whitespace
            norm = ' '.join(ans.lower().split())
            normalized.append(norm)
        
        # Count occurrences
        counter = Counter(normalized)
        most_common, count = counter.most_common(1)[0]
        
        # Find original (non-normalized) answer
        for i, norm in enumerate(normalized):
            if norm == most_common:
                consensus = answers[i]
                break
        
        confidence = count / len(answers)
        
        return consensus, confidence
    
    async def check_consistency(
        self,
        prompt: str,
        llm_func: callable,
    ) -> dict:
        """
        Run self-consistency check on a prompt.
        
        Returns:
            Dict with consensus answer, confidence, and all samples
        """
        # Generate samples
        responses = await self.generate_samples(prompt, llm_func)
        
        # Extract answers from each
        answers = [self.extract_answer(r) for r in responses]
        answers = [a for a in answers if a]  # Remove None
        
        # Find consensus
        consensus, confidence = self.find_consensus(answers)
        
        return {
            "consensus_answer": consensus,
            "confidence": confidence,
            "n_samples": len(responses),
            "unique_answers": len(set(answers)),
            "all_answers": answers,
            "all_responses": responses,
        }
    
    def format_result(self, result: dict) -> str:
        """Format the consistency check result for display"""
        output = []
        output.append("=" * 50)
        output.append("SELF-CONSISTENCY CHECK RESULT")
        output.append("=" * 50)
        output.append(f"\nConsensus Answer: {result['consensus_answer']}")
        output.append(f"Confidence: {result['confidence']:.0%}")
        output.append(f"Samples Generated: {result['n_samples']}")
        output.append(f"Unique Answers: {result['unique_answers']}")
        
        if result['confidence'] >= 0.8:
            output.append("\n✓ HIGH CONFIDENCE - Answer is reliable")
        elif result['confidence'] >= 0.6:
            output.append("\n⚠ MEDIUM CONFIDENCE - Consider verification")
        else:
            output.append("\n✗ LOW CONFIDENCE - Multiple possible causes")
        
        output.append("\nAll Answers:")
        for i, ans in enumerate(result['all_answers'], 1):
            output.append(f"  {i}. {ans[:80]}...")
        
        return '\n'.join(output)


class MajorityVoting:
    """
    Simpler majority voting for multiple model outputs.
    
    Useful when comparing outputs from different models
    or prompting strategies.
    """
    
    @staticmethod
    def vote(answers: list[str], categories: list[str] = None) -> dict:
        """
        Perform majority voting on answers.
        
        Args:
            answers: List of answer strings
            categories: Optional list of valid categories
        
        Returns:
            Voting result with winner and distribution
        """
        if not answers:
            return {"winner": None, "votes": {}, "confidence": 0}
        
        # If categories provided, classify each answer
        if categories:
            classified = []
            for ans in answers:
                ans_lower = ans.lower()
                for cat in categories:
                    if cat.lower() in ans_lower:
                        classified.append(cat)
                        break
                else:
                    classified.append("other")
            answers = classified
        
        # Count votes
        counter = Counter(answers)
        total = len(answers)
        
        votes = {k: v / total for k, v in counter.items()}
        winner, count = counter.most_common(1)[0]
        
        return {
            "winner": winner,
            "votes": votes,
            "confidence": count / total,
            "total_votes": total,
        }


# Demonstration
def demonstrate_self_consistency():
    """Demonstrate self-consistency technique"""
    
    print("=" * 60)
    print("SELF-CONSISTENCY DEMONSTRATION")
    print("=" * 60)
    
    # Simulated multiple responses to same question
    simulated_responses = [
        "The root cause is: ACL blocking traffic on the core router interface.",
        "Root cause: ACL misconfiguration blocking the traffic flow.",
        "The problem is caused by an ACL rule denying the traffic.",
        "Root cause is: NAT configuration missing on the interface.",
        "The root cause is: ACL on core-rtr-01 blocking port 443.",
    ]
    
    checker = SelfConsistencyChecker(n_samples=5)
    
    # Extract answers
    answers = [checker.extract_answer(r) for r in simulated_responses]
    
    print("\nExtracted Answers:")
    for i, ans in enumerate(answers, 1):
        print(f"  {i}. {ans}")
    
    # Find consensus
    consensus, confidence = checker.find_consensus(answers)
    
    print(f"\nConsensus: {consensus}")
    print(f"Confidence: {confidence:.0%}")
    
    # Majority voting example
    print("\n" + "-" * 40)
    print("MAJORITY VOTING (Categorized)")
    
    categories = ["ACL", "NAT", "Routing", "Hardware"]
    vote_result = MajorityVoting.vote(answers, categories)
    
    print(f"\nWinner: {vote_result['winner']}")
    print("Vote Distribution:")
    for cat, pct in vote_result['votes'].items():
        bar = "█" * int(pct * 20)
        print(f"  {cat:10} [{bar:20}] {pct:.0%}")


if __name__ == "__main__":
    demonstrate_self_consistency()
