#!/usr/bin/env python3
"""VectraBank Startup Script - Quick start for local development"""
import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

def check_environment():
    """Check if required environment variables are set"""
    required_vars = [
        "AZURE_OPENAI_API_KEY",
        "AZURE_OPENAI_ENDPOINT",
        "AZURE_SEARCH_SERVICE_ENDPOINT",
        "AZURE_SEARCH_API_KEY",
        "COSMOS_DB_ENDPOINT",
        "COSMOS_DB_KEY"
    ]
    
    missing = []
    for var in required_vars:
        if not os.getenv(var) or os.getenv(var).startswith("your_"):
            missing.append(var)
    
    if missing:
        print("WARNING: Missing or placeholder Azure credentials:")
        for var in missing:
            print(f"   - {var}")
        print("\nPlease update .env file with your Azure credentials")
        print("   The application will start but API calls will fail without valid credentials\n")
        
        response = input("Continue anyway? (y/n): ")
        if response.lower() != 'y':
            sys.exit(1)

def main():
    """Start the VectraBank application"""
    print("VectraBank Agentic RAG System")
    print("=" * 50)
    
    # Load environment
    from dotenv import load_dotenv
    load_dotenv()
    
    # Check environment
    check_environment()
    
    # Get configuration
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("APP_PORT", "8000"))
    environment = os.getenv("APP_ENVIRONMENT", "development")
    
    print(f"\nEnvironment: {environment}")
    print(f"Starting server on http://{host}:{port}")
    print(f"API Documentation: http://localhost:{port}/docs")
    print(f"Health Check: http://localhost:{port}/health")
    print("\n" + "=" * 50)
    print("Press CTRL+C to stop\n")
    
    # Start uvicorn
    import uvicorn
    uvicorn.run(
        "src.api:app",
        host=host,
        port=port,
        reload=environment == "development",
        log_level="info"
    )

if __name__ == "__main__":
    main()
