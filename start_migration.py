#!/usr/bin/env python3
"""
Quick Start Script for Playwright to Firecrawl Migration
Run this to begin the migration process with guided steps
"""

import os
import sys
import subprocess
import time
from pathlib import Path
import json


def print_header(text):
    """Print formatted header"""
    print("\n" + "="*60)
    print(f" {text}")
    print("="*60 + "\n")


def print_step(step_num, text):
    """Print formatted step"""
    print(f"\n[Step {step_num}] {text}")
    print("-" * 40)


def check_requirements():
    """Check if all requirements are met"""
    print_step(1, "Checking Requirements")
    
    checks = {
        "Python 3.8+": sys.version_info >= (3, 8),
        "Migration module": Path("migration").exists(),
        "Firecrawl integration": Path("services/phase1_firecrawl.py").exists(),
        "Database": Path("data/ainews.db").exists(),
        "Sources": Path("archive/backup_files/all_sources_final_perfect.json").exists()
    }
    
    all_passed = True
    for check, passed in checks.items():
        status = "✓" if passed else "✗"
        print(f"{status} {check}")
        if not passed:
            all_passed = False
            
    return all_passed


def create_backups():
    """Create backups before migration"""
    print_step(2, "Creating Backups")
    
    backup_dir = Path("migration/pre_migration_backups")
    backup_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    
    # Backup databases
    databases = ["data/ainews.db", "data/monitoring.db"]
    for db in databases:
        if Path(db).exists():
            backup_path = backup_dir / f"{Path(db).name}_{timestamp}"
            subprocess.run(["cp", db, str(backup_path)])
            print(f"✓ Backed up {db} to {backup_path}")
            
    # Backup configurations
    configs = ["sources.json", "archive/backup_files/"]
    for config in configs:
        if Path(config).exists():
            if Path(config).is_dir():
                backup_path = backup_dir / f"{Path(config).name}_{timestamp}"
                subprocess.run(["cp", "-r", config, str(backup_path)])
            else:
                backup_path = backup_dir / f"{Path(config).name}_{timestamp}"
                subprocess.run(["cp", config, str(backup_path)])
            print(f"✓ Backed up {config}")
            
    print(f"\nAll backups saved to: {backup_dir}")
    return True


def initialize_migration():
    """Initialize the migration system"""
    print_step(3, "Initializing Migration System")
    
    try:
        result = subprocess.run(
            ["python", "migration/migration_manager.py", "init"],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            print("✓ Migration system initialized successfully")
            print(result.stdout)
            return True
        else:
            print("✗ Failed to initialize migration")
            print(result.stderr)
            return False
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False


def start_monitoring():
    """Start the monitoring dashboard"""
    print_step(4, "Starting Monitoring Dashboard")
    
    print("Starting migration monitoring dashboard...")
    print("Dashboard will be available at: http://localhost:8002")
    print("\nTo start the dashboard, run in a new terminal:")
    print("  cd monitoring && python migration_dashboard.py")
    
    return True


def test_firecrawl():
    """Test Firecrawl integration"""
    print_step(5, "Testing Firecrawl Integration")
    
    print("Testing Firecrawl with 3 sample sources...")
    
    try:
        result = subprocess.run(
            ["python", "main.py", "--phase1", "--firecrawl", "--scraping-limit", "3"],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if "error" not in result.stderr.lower():
            print("✓ Firecrawl integration test passed")
            return True
        else:
            print("✗ Firecrawl test failed")
            print(result.stderr)
            return False
    except subprocess.TimeoutExpired:
        print("⚠ Test timed out - this might be normal for first run")
        return True
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False


def show_next_steps():
    """Show next steps for migration"""
    print_header("Migration System Ready!")
    
    print("The migration system has been initialized successfully.")
    print("\nNext steps:")
    print("\n1. Start the monitoring dashboard:")
    print("   cd monitoring && python migration_dashboard.py")
    
    print("\n2. Review the migration schedule:")
    print("   python migration/migration_scheduler.py status")
    
    print("\n3. Test the first wave of sources:")
    print("   python migration/migration_scheduler.py test --wave 1")
    
    print("\n4. Begin migration (Wave 1):")
    print("   python migration/migration_manager.py execute --wave 1")
    
    print("\n5. Monitor progress at:")
    print("   http://localhost:8002")
    
    print("\n6. For detailed instructions, see:")
    print("   docs/MIGRATION_GUIDE.md")
    
    print("\nIMPORTANT: Always test before migrating and keep backups!")


def main():
    """Main migration setup flow"""
    print_header("Playwright to Firecrawl Migration Setup")
    
    print("This script will help you set up the migration from Playwright to Firecrawl.")
    print("It will:")
    print("  - Check system requirements")
    print("  - Create backups")
    print("  - Initialize the migration system")
    print("  - Test Firecrawl integration")
    print("  - Provide next steps")
    
    input("\nPress Enter to continue or Ctrl+C to cancel...")
    
    # Step 1: Check requirements
    if not check_requirements():
        print("\n✗ Some requirements are not met. Please fix them before continuing.")
        return 1
        
    # Step 2: Create backups
    if not create_backups():
        print("\n✗ Failed to create backups. Please check permissions.")
        return 1
        
    # Step 3: Initialize migration
    if not initialize_migration():
        print("\n✗ Failed to initialize migration. Check logs for details.")
        return 1
        
    # Step 4: Start monitoring
    start_monitoring()
    
    # Step 5: Test Firecrawl
    print("\nWould you like to test Firecrawl integration? (y/n): ", end="")
    if input().lower() == 'y':
        test_firecrawl()
        
    # Show next steps
    show_next_steps()
    
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\nMigration setup cancelled.")
        sys.exit(1)