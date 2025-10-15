#!/usr/bin/env python3
"""
🎬 Complete AI Video System with File Export
=============================================

This creates REAL video files that are saved to disk and can be opened in browsers.
Each video includes slides, narration scripts, and interactive presentations.

WHERE VIDEOS ARE SAVED:
✅ generated_videos/ folder in your project
✅ Each video gets its own subfolder with all files
✅ presentation.html - Interactive slideshow
✅ slides/ - Individual slide HTML files  
✅ audio/ - Complete voice scripts and timing
✅ metadata.json - All video information
"""

import sys
import os
import webbrowser
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent / 'src'))

from video.generator import AIVideoGenerator

def create_and_save_videos():
    """Create AI videos and save them as actual files."""
    
    print("🎬 AI VIDEO GENERATOR - CREATING REAL VIDEO FILES")
    print("=" * 55)
    
    generator = AIVideoGenerator()
    
    # Demo topics that will create impressive videos
    demo_videos = [
        {
            "topic": "Advanced Transformer Architecture & Multi-Head Attention",
            "template": "technical_explanation",
            "description": "Deep technical dive into transformer AI models"
        },
        {
            "topic": "Production RAG Systems with Enterprise Deployment",
            "template": "business_presentation", 
            "description": "Business-focused presentation on AI implementation"
        },
        {
            "topic": "Building AI Systems: Step-by-Step Implementation",
            "template": "tutorial_walkthrough",
            "description": "Hands-on tutorial for developers"
        }
    ]
    
    saved_videos = []
    
    for i, video_info in enumerate(demo_videos, 1):
        print(f"\n🎥 CREATING VIDEO {i}: {video_info['topic']}")
        print(f"📋 Template: {video_info['template'].replace('_', ' ').title()}")
        print(f"📝 Description: {video_info['description']}")
        
        # Generate the video (this will automatically save files)
        video_data = generator.generate_video(video_info["topic"], video_info["template"])
        
        if "exported_file" in video_data:
            saved_videos.append(video_data)
            print(f"💾 ✅ SAVED: {video_data['exported_file']}")
        else:
            print(f"⚠️ Video generated but not saved to file")
        
        if i < len(demo_videos):
            print(f"\n{'─' * 50}")
    
    print(f"\n🎉 ALL VIDEOS CREATED AND SAVED!")
    print(f"📊 Total Videos: {len(saved_videos)}")
    print(f"📂 Location: ./generated_videos/")
    
    return saved_videos

def show_saved_videos():
    """Show all saved video files and how to open them."""
    
    videos_dir = Path("generated_videos/videos")
    
    print(f"\n📁 SAVED VIDEO FILES")
    print("=" * 30)
    
    if not videos_dir.exists():
        print("❌ No videos found. Generate some videos first!")
        return []
    
    saved_videos = []
    for video_dir in videos_dir.iterdir():
        if video_dir.is_dir():
            presentation_file = video_dir / "presentation.html"
            readme_file = video_dir / "README.md"
            
            if presentation_file.exists():
                saved_videos.append({
                    "id": video_dir.name,
                    "path": str(video_dir),
                    "presentation": str(presentation_file),
                    "readme": str(readme_file) if readme_file.exists() else None
                })
    
    if not saved_videos:
        print("❌ No valid video files found")
        return []
    
    print(f"✅ Found {len(saved_videos)} saved videos:")
    
    for i, video in enumerate(saved_videos, 1):
        print(f"\n📹 Video {i}:")
        print(f"   ID: {video['id']}")
        print(f"   📂 Folder: {video['path']}")
        print(f"   🎥 Presentation: {video['presentation']}")
        if video['readme']:
            print(f"   📄 Info: {video['readme']}")
    
    return saved_videos

def open_video_in_browser(video_path: str):
    """Open a saved video in the default browser."""
    
    video_file = Path(video_path)
    
    if video_file.exists():
        file_url = f"file://{video_file.absolute()}"
        
        print(f"🌐 Opening video in browser...")
        print(f"📂 File: {video_file}")
        
        try:
            webbrowser.open(file_url)
            print(f"✅ Video opened successfully!")
            return True
        except Exception as e:
            print(f"⚠️ Could not open browser: {e}")
            print(f"💡 Manually open: {file_url}")
            return False
    else:
        print(f"❌ Video file not found: {video_path}")
        return False

def interactive_video_viewer():
    """Interactive interface to view saved videos."""
    
    saved_videos = show_saved_videos()
    
    if not saved_videos:
        print("\n💡 Generate some videos first using option 1!")
        return
    
    print(f"\n🎬 SELECT VIDEO TO OPEN:")
    for i, video in enumerate(saved_videos, 1):
        print(f"   {i}. {video['id']}")
    
    try:
        choice = input(f"\nEnter video number (1-{len(saved_videos)}): ").strip()
        video_num = int(choice)
        
        if 1 <= video_num <= len(saved_videos):
            selected_video = saved_videos[video_num - 1]
            open_video_in_browser(selected_video["presentation"])
        else:
            print("Invalid choice!")
    
    except ValueError:
        print("Please enter a valid number!")

def show_file_locations():
    """Show exactly where video files are saved."""
    
    print(f"\n📂 VIDEO FILE LOCATIONS")
    print("=" * 30)
    
    base_dir = Path("generated_videos").absolute()
    videos_dir = base_dir / "videos"
    
    print(f"🏠 Base Directory: {base_dir}")
    print(f"🎬 Videos Folder: {videos_dir}")
    
    if videos_dir.exists():
        video_count = len(list(videos_dir.iterdir()))
        print(f"📊 Total Video Folders: {video_count}")
        
        print(f"\n📁 Each video folder contains:")
        print(f"   • presentation.html - Main interactive video")
        print(f"   • slides/ - Individual slide HTML files")  
        print(f"   • audio/ - Voice scripts and timing data")
        print(f"   • metadata.json - Video information")
        print(f"   • README.md - Usage instructions")
        
        print(f"\n🌐 HOW TO VIEW VIDEOS:")
        print(f"   1. Navigate to any video folder")
        print(f"   2. Double-click presentation.html")
        print(f"   3. It opens in your web browser")
        print(f"   4. Use controls to navigate slides")
        print(f"   5. Click 'Play' for auto-advance")
    else:
        print(f"❌ Videos directory doesn't exist yet")
        print(f"💡 Generate videos first to create files")

def main():
    """Main interactive demo."""
    
    print("🎬 AI VIDEO SYSTEM - FILE EXPORT DEMO")
    print("=" * 45)
    print("🎯 This system creates REAL video files you can open and share")
    print("💾 All videos are saved to the 'generated_videos/' folder")
    print("=" * 45)
    
    while True:
        print(f"\n🚀 Choose action:")
        print("   1. 🎥 Create New AI Videos (saves to files)")
        print("   2. 📂 View Saved Videos")
        print("   3. 🌐 Open Video in Browser")
        print("   4. 📁 Show File Locations")  
        print("   5. ❌ Exit")
        
        try:
            choice = input(f"\nSelect option (1-5): ").strip()
            
            if choice == '1':
                saved_videos = create_and_save_videos()
                
                if saved_videos:
                    print(f"\n🎉 SUCCESS! Created {len(saved_videos)} video files")
                    print(f"📂 Location: ./generated_videos/videos/")
                    
                    # Offer to open first video
                    first_video_path = saved_videos[0].get("exported_file")
                    if first_video_path:
                        open_choice = input(f"\nOpen first video in browser? (y/n): ").strip().lower()
                        if open_choice == 'y':
                            open_video_in_browser(first_video_path)
            
            elif choice == '2':
                show_saved_videos()
            
            elif choice == '3':
                interactive_video_viewer()
            
            elif choice == '4':
                show_file_locations()
            
            elif choice == '5':
                print(f"\n👋 Thanks for using the AI Video System!")
                print(f"🎬 Your videos are saved in: ./generated_videos/")
                break
            
            else:
                print(f"Please select 1-5")
                
        except KeyboardInterrupt:
            print(f"\n\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"⚠️ Error: {e}")

if __name__ == "__main__":
    main()