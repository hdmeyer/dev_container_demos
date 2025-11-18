#!/usr/bin/env python3
"""
Simple test script to call the API and see the data flow
"""

import json
import time
import os

# Load environment variables from .env file
def load_env_file():
    """Load .env file into environment variables"""
    try:
        with open('.env', 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    if '=' in line:
                        key, value = line.split('=', 1)
                        os.environ[key] = value
        print("✅ Loaded .env file")
    except FileNotFoundError:
        print("⚠️ No .env file found")
    except Exception as e:
        print(f"❌ Error loading .env file: {e}")

# Load env vars at startup
load_env_file()

def test_api():
    """Simple test of the image generation API"""
    
    print("🚀 Testing Image Generation API")
    print("-" * 40)
    
    # Show environment status
    print("🔧 Environment Check:")
    print(f"   Azure OpenAI Endpoint: {os.getenv('AZURE_OPENAI_ENDPOINT', 'NOT SET')[:50]}...")
    print(f"   Azure OpenAI Key: {'SET' if os.getenv('AZURE_OPENAI_API_KEY') else 'NOT SET'}")
    print(f"   Deployment: {os.getenv('AZURE_OPENAI_DEPLOYMENT_NAME', 'NOT SET')}")
    print()
    
    # The data we'll send
    data = {
        "prompt": "A futuristic city at sunset",
        "size": "1024x1024"
    }
    
    print(f"📤 Sending request: {json.dumps(data, indent=2)}")
    
    # Make the API call using curl (since it's already working)
    import subprocess
    try:
        result = subprocess.run([
            'curl', '-X', 'POST', 
            'http://localhost:8000/generate-image',
            '-H', 'Content-Type: application/json',
            '-d', json.dumps(data)
        ], capture_output=True, text=True, timeout=10)
        
        print(f"📥 Response status: {result.returncode}")
        print(f"📥 Response: {result.stdout}")
        
        if result.stderr:
            print(f"❌ Error: {result.stderr}")
            
    except Exception as e:
        print(f"❌ Failed to call API: {e}")
    
    print("\n🔍 What happens next:")
    print("1. API receives request → sends to RabbitMQ")
    print("2. Service Router picks up message → calls Creative Task")  
    print("3. Creative Task → calls OpenAI → generates image")
    
    print("\n💡 To observe the flow:")
    print("- Check RabbitMQ UI: http://localhost:15672")
    print("- Check service logs: docker logs service-router")
    print("- Check creative task logs: docker logs creative-task-service")

if __name__ == "__main__":
    test_api()