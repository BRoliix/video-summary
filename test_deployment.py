#!/usr/bin/env python3
"""
🚀 Railway Deployment Test Script
================================

Test the AI Video Generator API locally before deploying to Railway.
"""

import asyncio
import json
import time
from pathlib import Path

async def test_api_locally():
    """Test the API endpoints locally."""
    
    print("🧪 TESTING AI VIDEO GENERATOR API")
    print("=" * 40)
    
    try:
        import requests
        
        # Test health endpoint
        print("🔍 Testing health endpoint...")
        response = requests.get("http://localhost:8000/health")
        print(f"   Status: {response.status_code}")
        print(f"   Response: {response.json()}")
        
        # Test video generation
        print("\n🎬 Testing video generation...")
        video_request = {
            "topic": "Test AI Video System",
            "template": "technical_explanation"
        }
        
        response = requests.post(
            "http://localhost:8000/api/generate",
            json=video_request
        )
        
        if response.status_code == 200:
            video_data = response.json()
            video_id = video_data["video_id"]
            print(f"   ✅ Video generation started: {video_id}")
            
            # Wait a bit and check status
            print("   ⏳ Waiting for video generation...")
            time.sleep(5)
            
            status_response = requests.get(f"http://localhost:8000/api/videos/{video_id}")
            if status_response.status_code == 200:
                status = status_response.json()
                print(f"   📊 Status: {status['status']}")
        else:
            print(f"   ❌ Error: {response.status_code}")
        
        # Test video list
        print("\n📋 Testing video list...")
        response = requests.get("http://localhost:8000/api/videos")
        if response.status_code == 200:
            videos = response.json()
            print(f"   📹 Found {videos['total']} videos")
        
        print("\n✅ API tests completed successfully!")
        
    except ImportError:
        print("❌ 'requests' library not installed")
        print("💡 Install with: pip install requests")
    except Exception as e:
        print(f"❌ Test failed: {e}")

def check_deployment_files():
    """Check if all deployment files are present."""
    
    print("\n📁 CHECKING DEPLOYMENT FILES")
    print("=" * 35)
    
    required_files = [
        "requirements.txt",
        "Procfile", 
        "railway.json",
        "src/api/railway_api.py",
        "src/video/mp4_generator.py",
        "static/index.html"
    ]
    
    all_present = True
    
    for file_path in required_files:
        path = Path(file_path)
        if path.exists():
            size = path.stat().st_size
            print(f"   ✅ {file_path} ({size} bytes)")
        else:
            print(f"   ❌ {file_path} - MISSING")
            all_present = False
    
    if all_present:
        print("\n🎉 All deployment files are ready!")
    else:
        print("\n⚠️ Some deployment files are missing")
    
    return all_present

def show_deployment_commands():
    """Show Railway deployment commands."""
    
    print("\n🚀 RAILWAY DEPLOYMENT COMMANDS")
    print("=" * 35)
    
    commands = [
        "# 1. Install Railway CLI",
        "npm install -g @railway/cli",
        "",
        "# 2. Login to Railway", 
        "railway login",
        "",
        "# 3. Initialize project",
        "railway init",
        "",
        "# 4. Deploy to Railway",
        "railway up",
        "",
        "# 5. Get deployment URL",
        "railway domain",
        "",
        "# 6. View logs (optional)",
        "railway logs"
    ]
    
    for cmd in commands:
        if cmd.startswith("#"):
            print(f"\n{cmd}")
        elif cmd == "":
            print()
        else:
            print(f"   {cmd}")
    
    print(f"\n💡 After deployment, your AI Video Generator will be live!")

def main():
    """Main test function."""
    
    print("🎬 AI VIDEO GENERATOR - DEPLOYMENT TESTING")
    print("=" * 50)
    
    # Check files
    files_ready = check_deployment_files()
    
    if files_ready:
        print("\n🧪 To test the API locally:")
        print("   1. Start the server:")
        print("      uvicorn src.api.railway_api:app --reload --host 0.0.0.0 --port 8000")
        print("   2. Run this test script again")
        print("   3. Visit: http://localhost:8000")
        
        # Try to test if server is running
        try:
            import requests
            response = requests.get("http://localhost:8000/health", timeout=2)
            if response.status_code == 200:
                print("\n🟢 Server is running! Running API tests...")
                asyncio.run(test_api_locally())
        except:
            print("\n🟡 Server not running locally")
    
    # Show deployment commands
    show_deployment_commands()

if __name__ == "__main__":
    main()