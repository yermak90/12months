import os
import sys
from pathlib import Path

def setup_project():
    """Setup project structure and files"""
    
    print("🚀 Setting up AI Sales Bot...")
    
    # Create directory structure
    dirs = [
        "domains/building_materials/fewshot",
        "domains/building_materials/kb",
        "state",
        "agent",
        "adapters",
        ".data/chroma",
        ".data/index/building_materials"
    ]
    
    for dir_path in dirs:
        Path(dir_path).mkdir(parents=True, exist_ok=True)
        print(f"✓ Created {dir_path}/")
    
    # Create __init__.py files
    init_dirs = ["state", "agent", "adapters", "domains/building_materials"]
    for dir_path in init_dirs:
        init_file = Path(dir_path) / "__init__.py"
        init_file.touch()
        print(f"✓ Created {init_file}")
    
    # Check for .env file
    if not Path(".env").exists():
        if Path(".env.example").exists():
            print("\n⚠️  Please copy .env.example to .env and fill in your credentials:")
            print("   cp .env.example .env")
        else:
            print("\n⚠️  Please create .env file with required credentials")
    else:
        print("✓ .env file exists")
    
    # Check for Google Sheets credentials
    if not Path("credentials.json").exists():
        print("\n⚠️  Google Sheets credentials not found!")
        print("   Please download credentials.json from Google Cloud Console")
        print("   Guide: https://docs.gspread.org/en/latest/oauth2.html")
    else:
        print("✓ credentials.json exists")
    
    print("\n✅ Setup complete!")
    print("\nNext steps:")
    print("1. Install dependencies: pip install -r requirements.txt")
    print("2. Configure .env file with your API keys")
    print("3. Set up Google Sheets with product catalog")
    print("4. Add knowledge base documents to domains/building_materials/kb/")
    print("5. Run the bot: python main.py")

if __name__ == "__main__":
    setup_project()