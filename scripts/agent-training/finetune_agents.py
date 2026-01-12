#!/usr/bin/env python3
"""
Agent Fine-tuning Script
Fine-tunes agents using banking-specific data
"""
import os
import json
import argparse
from pathlib import Path
from typing import Dict, List, Any
import pandas as pd
import torch
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    TrainingArguments,
    Trainer,
    DataCollatorForLanguageModeling
)
from datasets import Dataset, DatasetDict
import yaml
from azureml.core import Workspace, Experiment, Environment, ScriptRunConfig
import openai

class AgentFineTuner:
    """Fine-tunes agents for banking domain"""
    
    def __init__(self, config_path: str):
        self.config = self.load_config(config_path)
        self.setup_azure_ml()
        
    def load_config(self, config_path: str) -> Dict:
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def setup_azure_ml(self):
        """Setup Azure ML workspace"""
        if self.config.get('azure_ml', {}).get('enabled', False):
            self.ws = Workspace.from_config()
            print(f"Connected to Azure ML workspace: {self.ws.name}")
        else:
            self.ws = None
    
    def prepare_training_data(self, data_dir: Path) -> Dict[str, Any]:
        """Prepare training data from banking conversations"""
        print("Preparing training data...")
        
        training_data = {
            'conversations': [],
            'queries': [],
            'responses': []
        }
        
        # Load conversation data
        conversations_file = data_dir / "banking_conversations.json"
        if conversations_file.exists():
            with open(conversations_file, 'r') as f:
                conversations = json.load(f)
            
            for conv in conversations:
                training_data['conversations'].append({
                    'messages': conv['messages'],
                    'customer_profile': conv.get('customer_profile', {}),
                    'intent': conv.get('intent', 'unknown')
                })
        
        # Load Q&A pairs
        qa_file = data_dir / "banking_qa_pairs.csv"
        if qa_file.exists():
            qa_df = pd.read_csv(qa_file)
            for _, row in qa_df.iterrows():
                training_data['queries'].append(row['question'])
                training_data['responses'].append(row['answer'])
        
        return training_data
    
    def format_for_training(self, training_data: Dict) -> List[str]:
        """Format training data for LLM fine-tuning"""
        formatted_examples = []
        
        # Format conversations
        for conv in training_data['conversations']:
            messages = conv['messages']
            formatted_conv = self.format_conversation(messages)
            formatted_examples.append(formatted_conv)
        
        # Format Q&A pairs
        for query, response in zip(training_data['queries'], 
                                 training_data['responses']):
            formatted_qa = f"Customer: {query}\n\nBank Assistant: {response}\n\n"
            formatted_examples.append(formatted_qa)
        
        return formatted_examples
    
    def format_conversation(self, messages: List[Dict]) -> str:
        """Format conversation for training"""
        formatted = ""
        
        for msg in messages:
            if msg['role'] == 'user':
                formatted += f"Customer: {msg['content']}\n\n"
            elif msg['role'] == 'assistant':
                formatted += f"Bank Assistant: {msg['content']}\n\n"
            elif msg['role'] == 'system':
                formatted += f"System: {msg['content']}\n\n"
        
        return formatted
    
    def create_huggingface_dataset(self, examples: List[str], 
                                 tokenizer: AutoTokenizer,
                                 max_length: int = 512) -> Dataset:
        """Create HuggingFace dataset from examples"""
        
        def tokenize_function(examples):
            return tokenizer(
                examples['text'],
                truncation=True,
                padding='max_length',
                max_length=max_length
            )
        
        # Create dataset
        dataset_dict = {'text': examples}
        dataset = Dataset.from_dict(dataset_dict)
        
        # Tokenize
        tokenized_dataset = dataset.map(
            tokenize_function,
            batched=True,
            remove_columns=['text']
        )
        
        return tokenized_dataset
    
    def fine_tune_local(self, model_name: str, 
                       training_data: Dict,
                       output_dir: str):
        """Fine-tune model locally using HuggingFace"""
        print(f"Fine-tuning {model_name} locally...")
        
        # Load tokenizer and model
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModelForCausalLM.from_pretrained(model_name)
        
        # Add padding token if needed
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        
        # Prepare data
        examples = self.format_for_training(training_data)
        dataset = self.create_huggingface_dataset(examples, tokenizer)
        
        # Split dataset
        train_test_split = dataset.train_test_split(test_size=0.1)
        
        # Training arguments
        training_args = TrainingArguments(
            output_dir=output_dir,
            overwrite_output_dir=True,
            num_train_epochs=3,
            per_device_train_batch_size=4,
            per_device_eval_batch_size=4,
            warmup_steps=100,
            weight_decay=0.01,
            logging_dir=f'{output_dir}/logs',
            logging_steps=10,
            evaluation_strategy="steps",
            eval_steps=50,
            save_steps=100,
            save_total_limit=2,
            load_best_model_at_end=True,
            metric_for_best_model="eval_loss",
            greater_is_better=False,
            push_to_hub=False
        )
        
        # Data collator
        data_collator = DataCollatorForLanguageModeling(
            tokenizer=tokenizer,
            mlm=False
        )
        
        # Trainer
        trainer = Trainer(
            model=model,
            args=training_args,
            train_dataset=train_test_split['train'],
            eval_dataset=train_test_split['test'],
            data_collator=data_collator,
            tokenizer=tokenizer
        )
        
        # Train
        print("Starting training...")
        trainer.train()
        
        # Save model
        trainer.save_model()
        tokenizer.save_pretrained(output_dir)
        
        print(f"✅ Model saved to: {output_dir}")
        
        return {
            'model_path': output_dir,
            'training_loss': trainer.state.log_history[-1]['loss'],
            'eval_loss': trainer.state.log_history[-1]['eval_loss']
        }
    
    def fine_tune_azure_ml(self, model_name: str, 
                          training_data: Dict,
                          experiment_name: str):
        """Fine-tune model using Azure ML"""
        if not self.ws:
            raise ValueError("Azure ML workspace not configured")
        
        print(f"Fine-tuning {model_name} on Azure ML...")
        
        # Save training data
        data_dir = Path("training_data")
        data_dir.mkdir(exist_ok=True)
        
        examples = self.format_for_training(training_data)
        with open(data_dir / "training_data.txt", 'w') as f:
            for example in examples:
                f.write(example + "\n---\n")
        
        # Create experiment
        experiment = Experiment(workspace=self.ws, name=experiment_name)
        
        # Create environment
        env = Environment(name="huggingface-finetuning")
        env.docker.enabled = True
        env.python.user_managed_dependencies = False
        env.python.conda_dependencies = {
            'channels': ['conda-forge'],
            'dependencies': [
                'python=3.9',
                'pip',
                {'pip': [
                    'torch',
                    'transformers',
                    'datasets',
                    'accelerate',
                    'azureml-core'
                ]}
            ]
        }
        
        # Create script config
        src = ScriptRunConfig(
            source_directory=str(Path.cwd()),
            script='finetune_script.py',
            arguments=[
                '--model_name', model_name,
                '--data_dir', str(data_dir),
                '--output_dir', './outputs'
            ],
            environment=env,
            compute_target=self.config['azure_ml']['compute_target']
        )
        
        # Submit run
        run = experiment.submit(src)
        print(f"Submitted run: {run.id}")
        
        # Wait for completion
        run.wait_for_completion(show_output=True)
        
        # Register model
        model = run.register_model(
            model_name=f"{model_name}-finetuned",
            model_path='outputs'
        )
        
        print(f"✅ Model registered: {model.name}")
        
        return {
            'run_id': run.id,
            'model_name': model.name,
            'status': run.get_status()
        }
    
    def fine_tune_openai(self, training_data: Dict,
                        model_name: str = "gpt-3.5-turbo"):
        """Fine-tune OpenAI model using their API"""
        print(f"Fine-tuning OpenAI {model_name}...")
        
        # Prepare training file
        examples = self.format_for_training(training_data)
        
        # Format for OpenAI fine-tuning (JSONL format)
        training_lines = []
        for example in examples:
            # Split into prompt and completion
            # This is simplified - actual implementation would need proper formatting
            training_lines.append({
                "messages": [
                    {"role": "system", "content": "You are a helpful banking assistant."},
                    {"role": "user", "content": "Extract prompt from example"},
                    {"role": "assistant", "content": "Extract completion from example"}
                ]
            })
        
        # Save training file
        training_file = Path("openai_training.jsonl")
        with open(training_file, 'w') as f:
            for line in training_lines:
                f.write(json.dumps(line) + "\n")
        
        # Upload file to OpenAI
        try:
            # This would use the OpenAI API to upload and fine-tune
            # Actual implementation requires proper authentication and setup
            print("Training file prepared. Upload and fine-tuning would proceed here.")
            
            # Placeholder for actual OpenAI fine-tuning API calls
            return {
                'status': 'prepared',
                'training_file': str(training_file),
                'examples_count': len(examples)
            }
            
        except Exception as e:
            print(f"Error in OpenAI fine-tuning: {e}")
            return {'error': str(e)}
    
    def run_fine_tuning(self, data_dir: str, 
                       method: str = 'local',
                       model_name: str = 'microsoft/DialoGPT-small'):
        """Run fine-tuning with specified method"""
        
        # Prepare data
        training_data = self.prepare_training_data(Path(data_dir))
        
        if not training_data['conversations'] and not training_data['queries']:
            print("No training data found")
            return
        
        print(f"Loaded {len(training_data['conversations'])} conversations "
              f"and {len(training_data['queries'])} Q&A pairs")
        
        # Run fine-tuning
        if method == 'local':
            output_dir = f"../models/finetuned/{model_name.replace('/', '_')}"
            result = self.fine_tune_local(model_name, training_data, output_dir)
        
        elif method == 'azure_ml':
            experiment_name = f"vectrabank-finetuning-{model_name.replace('/', '-')}"
            result = self.fine_tune_azure_ml(model_name, training_data, experiment_name)
        
        elif method == 'openai':
            result = self.fine_tune_openai(training_data)
        
        else:
            raise ValueError(f"Unknown fine-tuning method: {method}")
        
        # Save fine-tuning report
        report = {
            'method': method,
            'model': model_name,
            'training_data_stats': {
                'conversations': len(training_data['conversations']),
                'qa_pairs': len(training_data['queries'])
            },
            'result': result,
            'timestamp': pd.Timestamp.now().isoformat()
        }
        
        report_path = Path(data_dir) / f"fine_tuning_report_{method}.json"
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"Fine-tuning report saved to: {report_path}")
        return report

def main():
    parser = argparse.ArgumentParser(
        description='Fine-tune agents for banking domain'
    )
    parser.add_argument('--config', type=str,
                       default='../config/environments/development.yaml',
                       help='Configuration file path')
    parser.add_argument('--data-dir', type=str,
                       default='../data/training_data',
                       help='Directory with training data')
    parser.add_argument('--method', type=str, default='local',
                       choices=['local', 'azure_ml', 'openai'],
                       help='Fine-tuning method')
    parser.add_argument('--model', type=str,
                       default='microsoft/DialoGPT-small',
                       help='Base model to fine-tune')
    parser.add_argument('--output-dir', type=str,
                       help='Output directory for local fine-tuning')
    
    args = parser.parse_args()
    
    fine_tuner = AgentFineTuner(args.config)
    fine_tuner.run_fine_tuning(
        data_dir=args.data_dir,
        method=args.method,
        model_name=args.model
    )

if __name__ == "__main__":
    main()