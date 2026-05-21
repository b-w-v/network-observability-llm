"""
OpenAI Fine-Tuning for Network Domain

This module handles fine-tuning GPT models on network troubleshooting data.
"""
import json
import logging
import time
from pathlib import Path
from typing import Optional

from openai import OpenAI


class OpenAIFineTuner:
    """
    Fine-tune OpenAI models on network domain data.
    
    Supported Models:
    - gpt-4o-mini-2024-07-18 (recommended for fine-tuning)
    - gpt-3.5-turbo-0125
    """
    
    def __init__(self, api_key: Optional[str] = None):
        self.client = OpenAI(api_key=api_key)
        self.logger = logging.getLogger("openai_finetuner")
        
    def upload_training_file(self, file_path: str) -> str:
        """Upload training data file to OpenAI"""
        self.logger.info(f"Uploading training file: {file_path}")
        
        with open(file_path, "rb") as f:
            response = self.client.files.create(
                file=f,
                purpose="fine-tune"
            )
        
        file_id = response.id
        self.logger.info(f"Uploaded file ID: {file_id}")
        return file_id
    
    def create_fine_tune_job(
        self,
        training_file_id: str,
        model: str = "gpt-4o-mini-2024-07-18",
        suffix: str = "network-observability",
        n_epochs: int = 3,
        learning_rate_multiplier: float = 1.0,
    ) -> str:
        """
        Create a fine-tuning job.
        
        Args:
            training_file_id: ID of uploaded training file
            model: Base model to fine-tune
            suffix: Suffix for the fine-tuned model name
            n_epochs: Number of training epochs
            learning_rate_multiplier: Learning rate adjustment
        
        Returns:
            Fine-tuning job ID
        """
        self.logger.info(f"Creating fine-tune job with model: {model}")
        
        response = self.client.fine_tuning.jobs.create(
            training_file=training_file_id,
            model=model,
            suffix=suffix,
            hyperparameters={
                "n_epochs": n_epochs,
                "learning_rate_multiplier": learning_rate_multiplier,
            }
        )
        
        job_id = response.id
        self.logger.info(f"Created fine-tune job: {job_id}")
        return job_id
    
    def check_job_status(self, job_id: str) -> dict:
        """Check the status of a fine-tuning job"""
        response = self.client.fine_tuning.jobs.retrieve(job_id)
        
        return {
            "id": response.id,
            "status": response.status,
            "model": response.model,
            "fine_tuned_model": response.fine_tuned_model,
            "created_at": response.created_at,
            "finished_at": response.finished_at,
            "error": response.error,
        }
    
    def wait_for_completion(self, job_id: str, poll_interval: int = 60) -> str:
        """Wait for fine-tuning job to complete"""
        self.logger.info(f"Waiting for job {job_id} to complete...")
        
        while True:
            status = self.check_job_status(job_id)
            
            if status["status"] == "succeeded":
                self.logger.info(f"Fine-tuning complete! Model: {status['fine_tuned_model']}")
                return status["fine_tuned_model"]
            
            elif status["status"] == "failed":
                error = status.get("error", "Unknown error")
                raise Exception(f"Fine-tuning failed: {error}")
            
            elif status["status"] == "cancelled":
                raise Exception("Fine-tuning was cancelled")
            
            else:
                self.logger.info(f"Status: {status['status']}. Waiting...")
                time.sleep(poll_interval)
    
    def list_fine_tuned_models(self) -> list[dict]:
        """List all fine-tuned models"""
        response = self.client.fine_tuning.jobs.list()
        
        models = []
        for job in response.data:
            if job.fine_tuned_model:
                models.append({
                    "job_id": job.id,
                    "model_name": job.fine_tuned_model,
                    "base_model": job.model,
                    "status": job.status,
                    "created_at": job.created_at,
                })
        
        return models
    
    def test_fine_tuned_model(self, model_name: str, test_prompt: str) -> str:
        """Test a fine-tuned model with a prompt"""
        response = self.client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "You are a network troubleshooting expert."},
                {"role": "user", "content": test_prompt}
            ],
            max_tokens=500,
        )
        
        return response.choices[0].message.content
    
    def compare_models(
        self,
        base_model: str,
        fine_tuned_model: str,
        test_prompts: list[str],
    ) -> list[dict]:
        """Compare base model vs fine-tuned model responses"""
        results = []
        
        for prompt in test_prompts:
            # Base model response
            base_response = self.client.chat.completions.create(
                model=base_model,
                messages=[
                    {"role": "system", "content": "You are a network troubleshooting expert."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=500,
            )
            
            # Fine-tuned model response
            ft_response = self.client.chat.completions.create(
                model=fine_tuned_model,
                messages=[
                    {"role": "system", "content": "You are a network troubleshooting expert."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=500,
            )
            
            results.append({
                "prompt": prompt,
                "base_response": base_response.choices[0].message.content,
                "fine_tuned_response": ft_response.choices[0].message.content,
            })
        
        return results


def run_fine_tuning_pipeline(data_dir: str = "data"):
    """
    Complete fine-tuning pipeline.
    
    Steps:
    1. Prepare training data
    2. Upload to OpenAI
    3. Create fine-tuning job
    4. Wait for completion
    5. Test the model
    """
    from .data_preparation import DatasetPreparer
    
    print("=" * 60)
    print("Network Observability - Fine-Tuning Pipeline")
    print("=" * 60)
    
    # Step 1: Prepare data
    print("\n1. Preparing training data...")
    preparer = DatasetPreparer(data_dir)
    stats = preparer.get_statistics()
    print(f"   Found: {stats['runbooks']} runbooks, {stats['incidents']} incidents")
    print(f"   Estimated training examples: {stats['total_examples']}")
    
    training_file = preparer.prepare_openai_format("training_data.jsonl")
    print(f"   Created: {training_file}")
    
    # Step 2: Upload and fine-tune
    print("\n2. To fine-tune, run:")
    print("""
    from src.fine_tuning import OpenAIFineTuner
    
    tuner = OpenAIFineTuner()
    file_id = tuner.upload_training_file("training_data.jsonl")
    job_id = tuner.create_fine_tune_job(file_id)
    model_name = tuner.wait_for_completion(job_id)
    
    # Test the model
    response = tuner.test_fine_tuned_model(
        model_name,
        "Why is my BGP neighbor down?"
    )
    print(response)
    """)
    
    print("\n" + "=" * 60)
    print("Training data prepared! See above for fine-tuning commands.")
    print("=" * 60)
