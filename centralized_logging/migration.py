"""
Migration utilities for updating existing code to use centralized logging

This module provides tools to help migrate from the old logger.py
to the new centralized logging system.
"""

import re
import os
from typing import List, Tuple, Dict, Any
from pathlib import Path


class LoggingMigrator:
    """Helper class to migrate old logging code to new centralized logging"""
    
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.migration_report = {
            'files_processed': 0,
            'files_modified': 0,
            'imports_updated': 0,
            'logger_calls_updated': 0,
            'context_suggestions': []
        }
    
    def find_python_files(self) -> List[Path]:
        """Find all Python files in the project"""
        python_files = []
        for file in self.project_root.rglob('*.py'):
            # Skip venv, __pycache__, and our logging directory
            if any(part in str(file) for part in ['venv', '__pycache__', '/logging/']):
                continue
            python_files.append(file)
        return python_files
    
    def analyze_file(self, filepath: Path) -> Dict[str, Any]:
        """Analyze a file for logging patterns"""
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        analysis = {
            'filepath': str(filepath),
            'uses_old_logger': False,
            'logger_imports': [],
            'logger_calls': [],
            'suggested_contexts': []
        }
        
        # Check for old logger imports
        old_import_pattern = r'from logger import (?:logger|Logger)'
        if re.search(old_import_pattern, content):
            analysis['uses_old_logger'] = True
            analysis['logger_imports'] = re.findall(old_import_pattern, content)
        
        # Find logger calls
        logger_call_pattern = r'logger\.(debug|info|warning|error|critical)\((.*?)\)'
        calls = re.findall(logger_call_pattern, content, re.DOTALL)
        analysis['logger_calls'] = calls
        
        # Suggest contexts based on function names and variables
        if 'source' in content or 'source_id' in content:
            analysis['suggested_contexts'].append('source')
        if 'article' in content or 'article_id' in content:
            analysis['suggested_contexts'].append('article')
        if 'api' in content.lower() or 'request' in content:
            analysis['suggested_contexts'].append('api_call')
        if 'parse' in content or 'extract' in content:
            analysis['suggested_contexts'].append('operation')
        
        return analysis
    
    def generate_migration_code(self, analysis: Dict[str, Any]) -> str:
        """Generate migration suggestions for a file"""
        suggestions = []
        
        # Import replacement
        suggestions.append("# Replace old imports:")
        suggestions.append("# OLD: from logger import logger")
        suggestions.append("# NEW: from logging import get_logger")
        suggestions.append("#      logger = get_logger(__name__)")
        suggestions.append("")
        
        # Context suggestions
        if analysis['suggested_contexts']:
            suggestions.append("# Suggested context usage:")
            
            if 'source' in analysis['suggested_contexts']:
                suggestions.append("""
# For source processing:
with LogContext.source(source_id, source_name):
    logger.info("Processing source")
""")
            
            if 'article' in analysis['suggested_contexts']:
                suggestions.append("""
# For article processing:
with LogContext.article(article_id=article_id, article_url=url):
    logger.info("Processing article")
""")
            
            if 'api_call' in analysis['suggested_contexts']:
                suggestions.append("""
# For API calls:
with LogContext.api_call('api_name', endpoint='/endpoint'):
    logger.log_api_request('api_name', endpoint, method='POST')
    # ... make API call ...
    logger.log_api_response('api_name', endpoint, 200, duration, cost)
""")
            
            if 'operation' in analysis['suggested_contexts']:
                suggestions.append("""
# For operations:
with LogContext.operation('operation_name') as op_id:
    logger.info(f"Starting operation {op_id}")
    # ... perform operation ...
""")
        
        # Logging pattern updates
        suggestions.append("\n# Update logging patterns:")
        suggestions.append("""
# OLD: logger.info(f"Processing {source_name}")
# NEW: logger.info("Processing source", source_name=source_name)

# OLD: logger.error(f"Failed to parse {url}: {str(e)}")
# NEW: logger.error("Failed to parse URL", exc_info=e, url=url)

# For performance tracking:
with logger.metrics.timer('operation_name'):
    # ... timed operation ...
""")
        
        return '\n'.join(suggestions)
    
    def create_migration_script(self, filepath: Path) -> str:
        """Create a migration script for a specific file"""
        script = f"""#!/usr/bin/env python3
\"\"\"
Migration script for: {filepath}
Generated by LoggingMigrator
\"\"\"

import re
from pathlib import Path

def migrate_file():
    filepath = Path("{filepath}")
    
    with open(filepath, 'r') as f:
        content = f.read()
    
    # Update imports
    content = re.sub(
        r'from logger import (?:logger|Logger)',
        'from logging import get_logger\\nfrom logging.context import LogContext',
        content
    )
    
    # Add logger initialization after imports
    import_end = content.find('\\n\\n', content.find('import'))
    if import_end > 0:
        content = content[:import_end] + '\\n\\nlogger = get_logger(__name__)' + content[import_end:]
    
    # Update logger calls to use structured data
    # This is a simple example - adjust patterns as needed
    content = re.sub(
        r'logger\\.(\\w+)\\(f["\']([^"\']*?)\\{([^}]+)\\}([^"\']*?)["\']\\)',
        lambda m: f'logger.{m.group(1)}("{m.group(2).strip()}{{}} {m.group(4).strip()}", {m.group(3).strip()}={m.group(3).strip()})',
        content
    )
    
    # Write migrated content
    backup_path = filepath.with_suffix('.py.backup')
    filepath.rename(backup_path)
    
    with open(filepath, 'w') as f:
        f.write(content)
    
    print(f"Migrated {filepath}")
    print(f"Backup saved to {backup_path}")

if __name__ == '__main__':
    migrate_file()
"""
        return script
    
    def generate_full_report(self) -> str:
        """Generate a comprehensive migration report"""
        report_lines = [
            "# Logging System Migration Report",
            "",
            f"## Summary",
            f"- Files analyzed: {self.migration_report['files_processed']}",
            f"- Files using old logger: {self.migration_report['files_modified']}",
            f"- Total logger calls found: {self.migration_report['logger_calls_updated']}",
            "",
            "## Migration Steps",
            "",
            "### 1. Install new logging system",
            "The new logging system is already in place at `ai-news-parser/logging/`",
            "",
            "### 2. Update imports in each file",
            "```python",
            "# Old",
            "from logger import logger",
            "",
            "# New", 
            "from logging import get_logger",
            "from logging.context import LogContext",
            "",
            "logger = get_logger(__name__)",
            "```",
            "",
            "### 3. Add context to operations",
            "```python",
            "# Processing sources",
            "with LogContext.source(source_id, source_name):",
            "    logger.info('Processing source')",
            "",
            "# Processing articles",
            "with LogContext.article(article_id=id, article_url=url):",
            "    logger.info('Processing article')",
            "```",
            "",
            "### 4. Update logging calls",
            "```python",
            "# Old",
            'logger.info(f"Processed {count} articles from {source}")',
            "",
            "# New",
            'logger.info("Processed articles", count=count, source=source)',
            "```",
            "",
            "### 5. Add performance tracking",
            "```python",
            "# Time operations",
            "with logger.metrics.timer('parse_article'):",
            "    article = parse_article(content)",
            "",
            "# Track API calls",
            "logger.log_api_response('firecrawl', '/scrape', 200, duration=1.5, cost=0.05)",
            "```",
            "",
            "## Files to Migrate",
            ""
        ]
        
        # Add file-specific suggestions
        for suggestion in self.migration_report['context_suggestions']:
            report_lines.append(f"### {suggestion['file']}")
            report_lines.append(f"- Suggested contexts: {', '.join(suggestion['contexts'])}")
            report_lines.append("")
        
        return '\n'.join(report_lines)
    
    def run_analysis(self) -> Dict[str, Any]:
        """Run full analysis on the project"""
        python_files = self.find_python_files()
        
        for filepath in python_files:
            self.migration_report['files_processed'] += 1
            analysis = self.analyze_file(filepath)
            
            if analysis['uses_old_logger']:
                self.migration_report['files_modified'] += 1
                self.migration_report['logger_calls_updated'] += len(analysis['logger_calls'])
                
                if analysis['suggested_contexts']:
                    self.migration_report['context_suggestions'].append({
                        'file': str(filepath.relative_to(self.project_root)),
                        'contexts': analysis['suggested_contexts']
                    })
        
        return self.migration_report


def create_migration_guide():
    """Create a migration guide for the project"""
    guide = """# Migration Guide: Old Logger to Centralized Logging

## Quick Migration Checklist

- [ ] Update imports in all Python files
- [ ] Initialize logger with `get_logger(__name__)`
- [ ] Add context managers for operations
- [ ] Convert f-strings to structured logging
- [ ] Add performance tracking
- [ ] Update error handling
- [ ] Test migrated code

## Component-Specific Migration

### news_parser.py
```python
# Add at top
from logging import get_logger
from logging.context import LogContext

logger = get_logger(__name__)

# In parse_source method
def parse_source(self, source):
    with LogContext.source(source['id'], source['name']):
        with self.logger.metrics.timer('source_parsing'):
            # ... existing code ...
```

### firecrawl_service.py
```python
# Update scrape_url method
def scrape_url(self, url, wait_for=None):
    with LogContext.api_call('firecrawl', '/scrape') as call_id:
        start_time = time.time()
        
        logger.log_api_request(
            api_name='firecrawl',
            endpoint='/scrape',
            method='POST',
            url=url,
            request_id=call_id
        )
        
        try:
            response = self.app.scrape_url(url, params)
            duration = time.time() - start_time
            
            logger.log_api_response(
                api_name='firecrawl',
                endpoint='/scrape',
                status_code=200,
                duration=duration,
                cost=self.calculate_cost(response)
            )
            
            return response
        except Exception as e:
            logger.error("Firecrawl API error", exc_info=e, url=url)
            raise
```

### content_validator.py
```python
# Update validate_all method
def validate_all(self, content, source):
    with LogContext.operation('content_validation', source_id=source.get('id')):
        start_time = time.time()
        
        # ... validation logic ...
        
        duration = time.time() - start_time
        logger.log_validation(
            source_id=source.get('id'),
            validation_type='comprehensive',
            passed=is_valid,
            details=validation_details,
            duration=duration
        )
```

### database.py
```python
# Wrap database operations
def insert_article(self, article_data):
    with logger.metrics.timer('db.insert_article'):
        try:
            # ... existing insert logic ...
            
            logger.log_database_operation(
                operation='insert',
                table='articles',
                duration=time.time() - start_time,
                rows_affected=1,
                success=True
            )
            
            return article_id
        except Exception as e:
            logger.error("Database insert failed", exc_info=e, table='articles')
            raise
```

## Testing Migration

After migration, test that:

1. All log files are being created
2. JSON format is valid
3. Context is properly included
4. Performance metrics are collected
5. Errors are properly logged with stack traces
6. API costs are tracked

Run the example script to verify:
```bash
python -m logging.examples
```
"""
    return guide


if __name__ == '__main__':
    # Example usage
    import sys
    
    if len(sys.argv) > 1:
        project_root = sys.argv[1]
    else:
        project_root = '/Users/skynet/Desktop/AI DEV/ainews/ai-news-parser'
    
    migrator = LoggingMigrator(project_root)
    report = migrator.run_analysis()
    
    print(migrator.generate_full_report())
    
    # Save migration guide
    guide_path = Path(project_root) / 'logging' / 'MIGRATION_GUIDE.md'
    with open(guide_path, 'w') as f:
        f.write(create_migration_guide())
    
    print(f"\nMigration guide saved to: {guide_path}")