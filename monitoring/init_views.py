"""
Initialize database views for monitoring system
"""
import sqlite3
from pathlib import Path


def init_monitoring_views():
    """Initialize monitoring database views"""
    # Find the database paths
    monitoring_db_path = Path("data/monitoring.db")
    ainews_db_path = Path("data/ainews.db")
    
    if not monitoring_db_path.exists():
        print(f"Monitoring database not found at {monitoring_db_path}")
        return False
    
    if not ainews_db_path.exists():
        print(f"AI News database not found at {ainews_db_path}")
        return False
    
    # Read the views SQL file
    views_sql_path = Path(__file__).parent / "database_views.sql"
    if not views_sql_path.exists():
        print(f"Views SQL file not found at {views_sql_path}")
        return False
    
    with open(views_sql_path, 'r') as f:
        views_sql = f.read()
    
    # Since views reference tables from ainews.db, we need to attach both databases
    # and create views in the main ainews.db
    try:
        with sqlite3.connect(str(ainews_db_path)) as conn:
            cursor = conn.cursor()
            
            # Attach monitoring database
            cursor.execute(f"ATTACH DATABASE '{monitoring_db_path}' AS monitoring")
            
            # Execute all view creation statements
            # Split by CREATE VIEW statements
            statements = views_sql.split('CREATE VIEW')
            for statement in statements:
                if statement.strip():
                    # Re-add CREATE VIEW prefix
                    full_statement = 'CREATE VIEW' + statement
                    # Replace table references for monitoring tables
                    full_statement = full_statement.replace('FROM source_metrics', 'FROM monitoring.source_metrics')
                    full_statement = full_statement.replace('FROM article_stats', 'FROM monitoring.article_stats')
                    full_statement = full_statement.replace('FROM error_logs', 'FROM monitoring.error_logs')
                    full_statement = full_statement.replace('FROM performance_metrics', 'FROM monitoring.performance_metrics')
                    full_statement = full_statement.replace('FROM alerts', 'FROM monitoring.alerts')
                    full_statement = full_statement.replace('FROM source_health_reports', 'FROM monitoring.source_health_reports')
                    
                    try:
                        cursor.execute(full_statement)
                        print(f"Created view successfully")
                    except sqlite3.Error as e:
                        print(f"Error creating view: {e}")
                        print(f"Statement: {full_statement[:100]}...")
            
            conn.commit()
            print("All views initialized successfully")
            return True
            
    except Exception as e:
        print(f"Failed to initialize views: {e}")
        import traceback
        traceback.print_exc()
        return False


# Alias for backward compatibility
def initialize_database_views():
    """Alias for init_monitoring_views for backward compatibility"""
    return init_monitoring_views()


if __name__ == "__main__":
    init_monitoring_views()