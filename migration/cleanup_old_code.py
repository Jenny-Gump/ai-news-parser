"""
Cleanup System for Removing Playwright Dependencies
Handles safe removal of old code after migration
"""

import os
import json
import shutil
import re
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Set
import logging
import ast

# Import centralized logging system
from centralized_logging import get_logger

logger = get_logger(__name__)


class PlaywrightCleanup:
    def __init__(self, project_root: str = "."):
        self.project_root = Path(project_root)
        self.backup_dir = self.project_root / "migration" / "cleanup_backups"
        self.report_path = self.project_root / "migration" / "cleanup_report.json"
        
        # Create backup directory
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        
        # Playwright-related patterns
        self.playwright_imports = [
            "from playwright",
            "import playwright",
            "from web_scraper import",
            "from enhanced_scraper import",
            "PlaywrightScraper",
            "browser.newPage",
            "page.goto",
            "page.waitForSelector"
        ]
        
        self.playwright_files = [
            "web_scraper.py",
            "enhanced_scraper.py",
            "phase1_scraper.py",
            "test_single_source.py",
            "test_updated_sources.py"
        ]
        
        self.playwright_dependencies = [
            "playwright",
            "playwright-stealth",
            "undetected-playwright"
        ]
        
    def identify_playwright_files(self) -> Dict[str, List[str]]:
        """Identify all files containing Playwright code"""
        playwright_files = {
            'direct_files': [],      # Files explicitly for Playwright
            'mixed_files': [],       # Files containing both systems
            'import_files': [],      # Files importing Playwright modules
            'config_files': []       # Configuration files mentioning Playwright
        }
        
        # Scan Python files
        for py_file in self.project_root.rglob("*.py"):
            if py_file.is_file() and not any(skip in str(py_file) for skip in ['venv', '__pycache__', '.git']):
                content = py_file.read_text(encoding='utf-8', errors='ignore')
                
                # Check if it's a direct Playwright file
                if py_file.name in self.playwright_files:
                    playwright_files['direct_files'].append(str(py_file))
                    continue
                    
                # Check for Playwright imports/usage
                playwright_usage = False
                firecrawl_usage = False
                
                for pattern in self.playwright_imports:
                    if pattern in content:
                        playwright_usage = True
                        break
                        
                if 'firecrawl' in content.lower():
                    firecrawl_usage = True
                    
                if playwright_usage and firecrawl_usage:
                    playwright_files['mixed_files'].append(str(py_file))
                elif playwright_usage:
                    playwright_files['import_files'].append(str(py_file))
                    
        # Check configuration files
        config_patterns = ['*.json', '*.yaml', '*.yml', '*.toml', '*.ini']
        for pattern in config_patterns:
            for config_file in self.project_root.rglob(pattern):
                if config_file.is_file() and not any(skip in str(config_file) for skip in ['venv', 'node_modules', '.git']):
                    content = config_file.read_text(encoding='utf-8', errors='ignore')
                    if 'playwright' in content.lower():
                        playwright_files['config_files'].append(str(config_file))
                        
        return playwright_files
        
    def analyze_import_dependencies(self, file_path: str) -> Dict[str, Set[str]]:
        """Analyze import dependencies in a Python file"""
        dependencies = {
            'playwright_imports': set(),
            'local_playwright_imports': set(),
            'other_imports': set()
        }
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                tree = ast.parse(f.read())
                
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if 'playwright' in alias.name:
                            dependencies['playwright_imports'].add(alias.name)
                        else:
                            dependencies['other_imports'].add(alias.name)
                            
                elif isinstance(node, ast.ImportFrom):
                    module = node.module or ''
                    if 'playwright' in module:
                        dependencies['playwright_imports'].add(module)
                    elif any(pw_file.replace('.py', '') in module for pw_file in self.playwright_files):
                        dependencies['local_playwright_imports'].add(module)
                    else:
                        dependencies['other_imports'].add(module)
                        
        except Exception as e:
            logger.error(f"Error analyzing {file_path}: {str(e)}")
            
        return dependencies
        
    def create_comprehensive_backup(self) -> str:
        """Create a comprehensive backup before cleanup"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_path = self.backup_dir / f"playwright_backup_{timestamp}"
        backup_path.mkdir(parents=True, exist_ok=True)
        
        playwright_files = self.identify_playwright_files()
        all_files = set()
        
        for file_list in playwright_files.values():
            all_files.update(file_list)
            
        # Backup all identified files
        backed_up = []
        for file_path in all_files:
            try:
                src = Path(file_path)
                if src.exists():
                    rel_path = src.relative_to(self.project_root)
                    dst = backup_path / rel_path
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    backed_up.append(str(rel_path))
            except Exception as e:
                logger.error(f"Error backing up {file_path}: {str(e)}")
                
        # Backup requirements.txt
        req_file = self.project_root / "requirements.txt"
        if req_file.exists():
            shutil.copy2(req_file, backup_path / "requirements.txt")
            backed_up.append("requirements.txt")
            
        # Create backup manifest
        manifest = {
            'timestamp': timestamp,
            'backed_up_files': backed_up,
            'playwright_files': playwright_files,
            'total_files': len(backed_up)
        }
        
        with open(backup_path / "manifest.json", 'w') as f:
            json.dump(manifest, f, indent=2)
            
        logger.info(f"Created backup at: {backup_path}")
        logger.info(f"Backed up {len(backed_up)} files")
        
        return str(backup_path)
        
    def update_requirements(self) -> Dict[str, List[str]]:
        """Update requirements.txt to remove Playwright dependencies"""
        req_file = self.project_root / "requirements.txt"
        if not req_file.exists():
            logger.warning("requirements.txt not found")
            return {'removed': [], 'kept': []}
            
        with open(req_file, 'r') as f:
            lines = f.readlines()
            
        removed = []
        kept = []
        new_lines = []
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):
                new_lines.append(line)
                continue
                
            # Check if it's a Playwright dependency
            is_playwright = False
            for dep in self.playwright_dependencies:
                if dep in line.lower():
                    is_playwright = True
                    removed.append(line)
                    break
                    
            if not is_playwright:
                new_lines.append(line)
                kept.append(line)
                
        # Write updated requirements
        with open(req_file, 'w') as f:
            f.write('\n'.join(new_lines))
            
        # Add any new Firecrawl dependencies if not present
        firecrawl_deps = ['firecrawl', 'firecrawl-py']
        added = []
        
        for dep in firecrawl_deps:
            if not any(dep in line for line in kept):
                new_lines.append(dep)
                added.append(dep)
                
        if added:
            with open(req_file, 'a') as f:
                f.write('\n' + '\n'.join(added))
                
        return {
            'removed': removed,
            'kept': kept,
            'added': added
        }
        
    def clean_mixed_files(self, file_path: str) -> bool:
        """Clean Playwright code from files that use both systems"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            original_content = content
            
            # Remove Playwright imports
            import_patterns = [
                r'from playwright\..*\n',
                r'import playwright.*\n',
                r'from web_scraper import.*\n',
                r'from enhanced_scraper import.*\n'
            ]
            
            for pattern in import_patterns:
                content = re.sub(pattern, '', content)
                
            # Remove Playwright-specific code blocks
            # This is simplified - in reality would need more sophisticated parsing
            playwright_blocks = [
                r'async with async_playwright\(\) as.*?(?=\n\S|\Z)',
                r'browser = await.*?(?=\n\S|\Z)',
                r'page = await.*?(?=\n\S|\Z)'
            ]
            
            for pattern in playwright_blocks:
                content = re.sub(pattern, '', content, flags=re.DOTALL)
                
            # Save cleaned file
            if content != original_content:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                logger.info(f"Cleaned Playwright code from: {file_path}")
                return True
            else:
                logger.info(f"No Playwright code found in: {file_path}")
                return False
                
        except Exception as e:
            logger.error(f"Error cleaning {file_path}: {str(e)}")
            return False
            
    def remove_playwright_files(self, dry_run: bool = True) -> List[str]:
        """Remove files that are exclusively for Playwright"""
        playwright_files = self.identify_playwright_files()
        removed_files = []
        
        for file_path in playwright_files['direct_files']:
            if dry_run:
                logger.info(f"[DRY RUN] Would remove: {file_path}")
                removed_files.append(file_path)
            else:
                try:
                    os.remove(file_path)
                    logger.info(f"Removed: {file_path}")
                    removed_files.append(file_path)
                except Exception as e:
                    logger.error(f"Error removing {file_path}: {str(e)}")
                    
        return removed_files
        
    def clean_unused_configs(self) -> Dict[str, int]:
        """Clean up unused configuration entries"""
        cleaned = {
            'json_files': 0,
            'yaml_files': 0,
            'other_files': 0
        }
        
        # Clean JSON files
        for json_file in self.project_root.rglob("*.json"):
            if json_file.is_file() and not any(skip in str(json_file) for skip in ['venv', 'node_modules', '.git']):
                try:
                    with open(json_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        
                    modified = False
                    
                    # Remove Playwright-related entries
                    if isinstance(data, dict):
                        keys_to_remove = [k for k in data.keys() if 'playwright' in k.lower()]
                        for key in keys_to_remove:
                            del data[key]
                            modified = True
                            
                    if modified:
                        with open(json_file, 'w', encoding='utf-8') as f:
                            json.dump(data, f, indent=2)
                        cleaned['json_files'] += 1
                        
                except Exception as e:
                    logger.error(f"Error cleaning {json_file}: {str(e)}")
                    
        return cleaned
        
    def generate_cleanup_report(self, 
                               playwright_files: Dict,
                               backup_path: str,
                               requirements_changes: Dict,
                               removed_files: List[str],
                               cleaned_configs: Dict) -> Dict:
        """Generate comprehensive cleanup report"""
        report = {
            'timestamp': datetime.now().isoformat(),
            'backup_path': backup_path,
            'identified_files': {
                'direct_playwright_files': len(playwright_files['direct_files']),
                'mixed_implementation_files': len(playwright_files['mixed_files']),
                'files_importing_playwright': len(playwright_files['import_files']),
                'config_files_with_playwright': len(playwright_files['config_files'])
            },
            'requirements_changes': requirements_changes,
            'removed_files': removed_files,
            'cleaned_configs': cleaned_configs,
            'file_details': playwright_files,
            'recommendations': []
        }
        
        # Add recommendations
        if playwright_files['mixed_files']:
            report['recommendations'].append(
                f"Review {len(playwright_files['mixed_files'])} mixed implementation files for manual cleanup"
            )
            
        if playwright_files['import_files']:
            report['recommendations'].append(
                f"Update {len(playwright_files['import_files'])} files that import Playwright modules"
            )
            
        # Save report
        with open(self.report_path, 'w') as f:
            json.dump(report, f, indent=2)
            
        return report
        
    def validate_cleanup(self) -> Dict[str, bool]:
        """Validate that cleanup was successful"""
        validation = {
            'no_playwright_imports': True,
            'no_playwright_files': True,
            'requirements_clean': True,
            'tests_pass': False
        }
        
        # Check for remaining Playwright imports
        for py_file in self.project_root.rglob("*.py"):
            if py_file.is_file() and not any(skip in str(py_file) for skip in ['venv', '__pycache__', '.git', 'migration']):
                content = py_file.read_text(encoding='utf-8', errors='ignore')
                for pattern in self.playwright_imports:
                    if pattern in content:
                        validation['no_playwright_imports'] = False
                        logger.warning(f"Found Playwright import in: {py_file}")
                        
        # Check for Playwright files
        for pw_file in self.playwright_files:
            file_path = self.project_root / pw_file
            if file_path.exists():
                validation['no_playwright_files'] = False
                logger.warning(f"Playwright file still exists: {file_path}")
                
        # Check requirements.txt
        req_file = self.project_root / "requirements.txt"
        if req_file.exists():
            content = req_file.read_text()
            for dep in self.playwright_dependencies:
                if dep in content:
                    validation['requirements_clean'] = False
                    logger.warning(f"Playwright dependency still in requirements: {dep}")
                    
        return validation
        
    def execute_cleanup(self, dry_run: bool = True) -> Dict:
        """Execute the complete cleanup process"""
        logger.info(f"Starting Playwright cleanup (dry_run={dry_run})")
        
        # Step 1: Identify all Playwright-related files
        logger.info("Step 1: Identifying Playwright files...")
        playwright_files = self.identify_playwright_files()
        
        # Step 2: Create comprehensive backup
        logger.info("Step 2: Creating backup...")
        backup_path = self.create_comprehensive_backup()
        
        # Step 3: Update requirements.txt
        logger.info("Step 3: Updating requirements.txt...")
        requirements_changes = self.update_requirements() if not dry_run else {'removed': [], 'kept': [], 'added': []}
        
        # Step 4: Clean mixed files
        logger.info("Step 4: Cleaning mixed implementation files...")
        if not dry_run:
            for file_path in playwright_files['mixed_files']:
                self.clean_mixed_files(file_path)
                
        # Step 5: Remove Playwright-only files
        logger.info("Step 5: Removing Playwright-only files...")
        removed_files = self.remove_playwright_files(dry_run=dry_run)
        
        # Step 6: Clean configuration files
        logger.info("Step 6: Cleaning configuration files...")
        cleaned_configs = self.clean_unused_configs() if not dry_run else {'json_files': 0, 'yaml_files': 0, 'other_files': 0}
        
        # Step 7: Generate report
        logger.info("Step 7: Generating cleanup report...")
        report = self.generate_cleanup_report(
            playwright_files,
            backup_path,
            requirements_changes,
            removed_files,
            cleaned_configs
        )
        
        # Step 8: Validate cleanup
        if not dry_run:
            logger.info("Step 8: Validating cleanup...")
            validation = self.validate_cleanup()
            report['validation'] = validation
            
        logger.info(f"Cleanup complete. Report saved to: {self.report_path}")
        
        return report


# CLI interface
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Playwright Code Cleanup Tool")
    parser.add_argument('--dry-run', action='store_true', 
                        help='Perform dry run without actual changes')
    parser.add_argument('--identify-only', action='store_true',
                        help='Only identify Playwright files without cleanup')
    parser.add_argument('--validate', action='store_true',
                        help='Validate cleanup results')
    
    args = parser.parse_args()
    
    cleanup = PlaywrightCleanup()
    
    if args.identify_only:
        # Just identify files
        playwright_files = cleanup.identify_playwright_files()
        print("\nPlaywright Files Identified:")
        print(f"Direct files: {len(playwright_files['direct_files'])}")
        for f in playwright_files['direct_files']:
            print(f"  - {f}")
            
        print(f"\nMixed implementation files: {len(playwright_files['mixed_files'])}")
        for f in playwright_files['mixed_files']:
            print(f"  - {f}")
            
        print(f"\nFiles importing Playwright: {len(playwright_files['import_files'])}")
        for f in playwright_files['import_files']:
            print(f"  - {f}")
            
        print(f"\nConfig files mentioning Playwright: {len(playwright_files['config_files'])}")
        for f in playwright_files['config_files']:
            print(f"  - {f}")
            
    elif args.validate:
        # Validate existing cleanup
        validation = cleanup.validate_cleanup()
        print("\nCleanup Validation Results:")
        for check, passed in validation.items():
            status = "✓ PASS" if passed else "✗ FAIL"
            print(f"{status}: {check}")
            
    else:
        # Execute cleanup
        report = cleanup.execute_cleanup(dry_run=args.dry_run)
        
        print("\nCleanup Report Summary:")
        print(f"Backup created at: {report['backup_path']}")
        print(f"Direct Playwright files: {report['identified_files']['direct_playwright_files']}")
        print(f"Mixed implementation files: {report['identified_files']['mixed_implementation_files']}")
        print(f"Files to update: {report['identified_files']['files_importing_playwright']}")
        
        if not args.dry_run:
            print(f"\nRemoved {len(report['removed_files'])} files")
            print(f"Updated requirements.txt: removed {len(report['requirements_changes']['removed'])} dependencies")
            
            if 'validation' in report:
                print("\nValidation:")
                for check, passed in report['validation'].items():
                    print(f"  {check}: {'PASS' if passed else 'FAIL'}")
                    
        if report['recommendations']:
            print("\nRecommendations:")
            for rec in report['recommendations']:
                print(f"  - {rec}")
                
        print(f"\nFull report saved to: {cleanup.report_path}")