#!/usr/bin/env python3
"""
LLM-Powered Network Observability System
Main entry point for the application
"""
import asyncio
import logging
import os
from pathlib import Path

import uvicorn
import yaml
from dotenv import load_dotenv

from src.ui.app import create_app


def setup_logging(level: str = "INFO") -> None:
    """Configure logging"""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("logs/network_observability.log"),
        ],
    )


def load_config(config_path: str = "config/settings.yaml") -> dict:
    """Load application configuration"""
    config = {}
    
    path = Path(config_path)
    if path.exists():
        with open(path) as f:
            config = yaml.safe_load(f)
    
    config.setdefault("llm", {})
    config.setdefault("rag", {
        "vector": {
            "persist_directory": "./data/chroma_db",
            "collection_name": "network_runbooks",
        }
    })
    config.setdefault("devices_config", "config/devices.yaml")
    config.setdefault("runbooks_dir", "data/runbooks")
    
    return config


def main():
    """Main entry point"""
    load_dotenv()
    
    Path("logs").mkdir(exist_ok=True)
    Path("data/chroma_db").mkdir(parents=True, exist_ok=True)
    
    setup_logging(os.getenv("LOG_LEVEL", "INFO"))
    
    config = load_config()
    
    if not os.getenv("OPENAI_API_KEY"):
        logging.warning(
            "OPENAI_API_KEY not set. Set it in .env or environment variables."
        )
    
    app = create_app(config)
    
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    
    logging.info(f"Starting server on {host}:{port}")
    logging.info("Open http://localhost:8000 in your browser")
    
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
