"""
Migration Monitoring Dashboard
Real-time tracking of Playwright to Firecrawl migration
"""

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
import logging
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
import plotly.graph_objs as go
import plotly.utils

# Import centralized logging system
from centralized_logging import get_logger

logger = get_logger(__name__)

app = Flask(__name__)
CORS(app)


class MigrationMonitor:
    def __init__(self, 
                 migration_db: str = "../data/migration.db",
                 main_db: str = "../data/ainews.db",
                 monitoring_db: str = "../data/monitoring.db"):
        self.migration_db = migration_db
        self.main_db = main_db
        self.monitoring_db = monitoring_db
        
    def get_migration_overview(self) -> Dict:
        """Get high-level migration overview"""
        conn = sqlite3.connect(self.migration_db)
        cursor = conn.cursor()
        
        # Overall progress
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN status = 'migrated' THEN 1 ELSE 0 END) as migrated,
                SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
                SUM(CASE WHEN status = 'testing' THEN 1 ELSE 0 END) as testing,
                SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) as pending,
                SUM(CASE WHEN status = 'rollback' THEN 1 ELSE 0 END) as rollback
            FROM migration_tracking
        """)
        
        stats = cursor.fetchone()
        
        # Wave progress
        cursor.execute("""
            SELECT 
                wave,
                complexity,
                source_count,
                status,
                scheduled_date,
                success_count,
                failure_count
            FROM migration_waves
            ORDER BY wave
        """)
        
        waves = []
        for row in cursor.fetchall():
            waves.append({
                'wave': row[0],
                'complexity': row[1],
                'source_count': row[2],
                'status': row[3],
                'scheduled_date': row[4],
                'success_count': row[5] or 0,
                'failure_count': row[6] or 0
            })
            
        conn.close()
        
        return {
            'total_sources': stats[0] if stats else 0,
            'migrated': stats[1] if stats else 0,
            'failed': stats[2] if stats else 0,
            'testing': stats[3] if stats else 0,
            'pending': stats[4] if stats else 0,
            'rollback': stats[5] if stats else 0,
            'progress_percentage': (stats[1] / stats[0] * 100) if stats and stats[0] > 0 else 0,
            'waves': waves
        }
        
    def get_performance_comparison(self) -> Dict:
        """Compare Playwright vs Firecrawl performance"""
        conn = sqlite3.connect(self.migration_db)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                source_id,
                playwright_success_rate,
                firecrawl_success_rate,
                playwright_avg_time,
                firecrawl_avg_time,
                content_match_score,
                test_timestamp
            FROM test_results
            WHERE test_passed = 1
            ORDER BY test_timestamp DESC
            LIMIT 100
        """)
        
        results = []
        for row in cursor.fetchall():
            results.append({
                'source_id': row[0],
                'playwright_success': row[1],
                'firecrawl_success': row[2],
                'playwright_time': row[3],
                'firecrawl_time': row[4],
                'content_match': row[5],
                'timestamp': row[6]
            })
            
        # Calculate averages
        if results:
            avg_pw_success = sum(r['playwright_success'] for r in results) / len(results)
            avg_fc_success = sum(r['firecrawl_success'] for r in results) / len(results)
            avg_pw_time = sum(r['playwright_time'] for r in results) / len(results)
            avg_fc_time = sum(r['firecrawl_time'] for r in results) / len(results)
            avg_content_match = sum(r['content_match'] for r in results) / len(results)
        else:
            avg_pw_success = avg_fc_success = avg_pw_time = avg_fc_time = avg_content_match = 0
            
        conn.close()
        
        return {
            'recent_tests': results,
            'averages': {
                'playwright_success_rate': avg_pw_success,
                'firecrawl_success_rate': avg_fc_success,
                'playwright_avg_time': avg_pw_time,
                'firecrawl_avg_time': avg_fc_time,
                'content_match_score': avg_content_match,
                'speed_improvement': ((avg_pw_time - avg_fc_time) / avg_pw_time * 100) if avg_pw_time > 0 else 0
            }
        }
        
    def get_cost_analysis(self) -> Dict:
        """Analyze cost implications of migration"""
        # Get Firecrawl usage from monitoring database
        if Path(self.monitoring_db).exists():
            conn = sqlite3.connect(self.monitoring_db)
            cursor = conn.cursor()
            
            # Get daily usage
            cursor.execute("""
                SELECT 
                    DATE(timestamp) as date,
                    COUNT(*) as requests,
                    SUM(CASE WHEN phase = 'phase1' THEN 1 ELSE 0 END) as phase1_requests,
                    SUM(CASE WHEN phase = 'phase2' THEN 1 ELSE 0 END) as phase2_requests
                FROM firecrawl_requests
                WHERE timestamp >= datetime('now', '-30 days')
                GROUP BY DATE(timestamp)
                ORDER BY date DESC
            """)
            
            daily_usage = []
            for row in cursor.fetchall():
                # Estimate costs: $0.001 per phase1, $0.01 per phase2
                phase1_cost = row[2] * 0.001
                phase2_cost = row[3] * 0.01
                total_cost = phase1_cost + phase2_cost
                
                daily_usage.append({
                    'date': row[0],
                    'total_requests': row[1],
                    'phase1_requests': row[2],
                    'phase2_requests': row[3],
                    'estimated_cost': total_cost
                })
                
            conn.close()
        else:
            daily_usage = []
            
        # Calculate projections
        if daily_usage:
            avg_daily_cost = sum(d['estimated_cost'] for d in daily_usage) / len(daily_usage)
            monthly_projection = avg_daily_cost * 30
            yearly_projection = avg_daily_cost * 365
        else:
            avg_daily_cost = monthly_projection = yearly_projection = 0
            
        # Playwright costs (infrastructure)
        playwright_costs = {
            'server_monthly': 50,  # Estimated server costs
            'maintenance_monthly': 100  # Estimated maintenance
        }
        
        return {
            'daily_usage': daily_usage,
            'cost_projections': {
                'daily_average': avg_daily_cost,
                'monthly_projection': monthly_projection,
                'yearly_projection': yearly_projection
            },
            'playwright_costs': playwright_costs,
            'cost_comparison': {
                'monthly_savings': playwright_costs['server_monthly'] + playwright_costs['maintenance_monthly'] - monthly_projection,
                'yearly_savings': (playwright_costs['server_monthly'] + playwright_costs['maintenance_monthly']) * 12 - yearly_projection
            }
        }
        
    def get_source_health(self, limit: int = 50) -> List[Dict]:
        """Get health metrics for migrated sources"""
        conn = sqlite3.connect(self.migration_db)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                mt.source_id,
                mt.source_name,
                mt.complexity,
                mt.status,
                mt.migration_completed,
                mt.success_rate,
                mt.error_count,
                tr.firecrawl_success_rate,
                tr.content_match_score
            FROM migration_tracking mt
            LEFT JOIN test_results tr ON mt.source_id = tr.source_id
            WHERE mt.status IN ('migrated', 'failed', 'rollback')
            ORDER BY mt.migration_completed DESC
            LIMIT ?
        """, (limit,))
        
        sources = []
        for row in cursor.fetchall():
            health_score = self._calculate_health_score(
                row[7] or 0,  # firecrawl_success_rate
                row[8] or 0,  # content_match_score
                row[6] or 0   # error_count
            )
            
            sources.append({
                'source_id': row[0],
                'name': row[1],
                'complexity': row[2],
                'status': row[3],
                'migration_date': row[4],
                'success_rate': row[5],
                'error_count': row[6],
                'firecrawl_success': row[7],
                'content_match': row[8],
                'health_score': health_score,
                'health_status': self._get_health_status(health_score)
            })
            
        conn.close()
        return sources
        
    def _calculate_health_score(self, success_rate: float, content_match: float, error_count: int) -> float:
        """Calculate overall health score for a source"""
        # Weight factors
        success_weight = 0.5
        content_weight = 0.3
        error_weight = 0.2
        
        # Normalize error count (inverse)
        error_score = max(0, 1 - (error_count / 10))
        
        health_score = (
            success_rate * success_weight +
            content_match * content_weight +
            error_score * error_weight
        )
        
        return health_score
        
    def _get_health_status(self, health_score: float) -> str:
        """Get health status label based on score"""
        if health_score >= 0.9:
            return 'excellent'
        elif health_score >= 0.8:
            return 'good'
        elif health_score >= 0.7:
            return 'fair'
        elif health_score >= 0.6:
            return 'poor'
        else:
            return 'critical'
            
    def get_alerts(self) -> List[Dict]:
        """Get migration alerts and issues"""
        alerts = []
        
        conn = sqlite3.connect(self.migration_db)
        cursor = conn.cursor()
        
        # Failed migrations
        cursor.execute("""
            SELECT source_id, source_name, last_error
            FROM migration_tracking
            WHERE status = 'failed' AND last_error IS NOT NULL
            ORDER BY test_completed DESC
            LIMIT 10
        """)
        
        for row in cursor.fetchall():
            alerts.append({
                'type': 'error',
                'severity': 'high',
                'source': row[1],
                'message': f"Migration failed: {row[2]}",
                'timestamp': datetime.now().isoformat()
            })
            
        # Sources with low success rates
        cursor.execute("""
            SELECT mt.source_id, mt.source_name, tr.firecrawl_success_rate
            FROM migration_tracking mt
            JOIN test_results tr ON mt.source_id = tr.source_id
            WHERE mt.status = 'migrated' AND tr.firecrawl_success_rate < 0.7
            ORDER BY tr.test_timestamp DESC
            LIMIT 10
        """)
        
        for row in cursor.fetchall():
            alerts.append({
                'type': 'warning',
                'severity': 'medium',
                'source': row[1],
                'message': f"Low success rate: {row[2]*100:.1f}%",
                'timestamp': datetime.now().isoformat()
            })
            
        # Overdue waves
        cursor.execute("""
            SELECT wave, scheduled_date, source_count
            FROM migration_waves
            WHERE status = 'scheduled' AND scheduled_date < date('now')
        """)
        
        for row in cursor.fetchall():
            alerts.append({
                'type': 'info',
                'severity': 'low',
                'source': f"Wave {row[0]}",
                'message': f"Overdue since {row[1]} ({row[2]} sources)",
                'timestamp': datetime.now().isoformat()
            })
            
        conn.close()
        return alerts
        
    def get_timeline_data(self) -> Dict:
        """Get migration timeline data"""
        conn = sqlite3.connect(self.migration_db)
        cursor = conn.cursor()
        
        # Get migration events
        cursor.execute("""
            SELECT 
                DATE(migration_completed) as date,
                COUNT(*) as migrated_count,
                SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed_count
            FROM migration_tracking
            WHERE migration_completed IS NOT NULL
            GROUP BY DATE(migration_completed)
            ORDER BY date
        """)
        
        timeline = []
        cumulative_migrated = 0
        
        for row in cursor.fetchall():
            cumulative_migrated += row[1]
            timeline.append({
                'date': row[0],
                'daily_migrated': row[1],
                'daily_failed': row[2],
                'cumulative_migrated': cumulative_migrated
            })
            
        conn.close()
        return {'timeline': timeline}


# Flask routes
monitor = MigrationMonitor()

@app.route('/')
def index():
    """Serve the main dashboard page"""
    return render_template('migration_dashboard.html')

@app.route('/api/overview')
def api_overview():
    """Get migration overview data"""
    return jsonify(monitor.get_migration_overview())

@app.route('/api/performance')
def api_performance():
    """Get performance comparison data"""
    return jsonify(monitor.get_performance_comparison())

@app.route('/api/costs')
def api_costs():
    """Get cost analysis data"""
    return jsonify(monitor.get_cost_analysis())

@app.route('/api/health')
def api_health():
    """Get source health data"""
    limit = request.args.get('limit', 50, type=int)
    return jsonify(monitor.get_source_health(limit))

@app.route('/api/alerts')
def api_alerts():
    """Get migration alerts"""
    return jsonify(monitor.get_alerts())

@app.route('/api/timeline')
def api_timeline():
    """Get timeline data"""
    return jsonify(monitor.get_timeline_data())

@app.route('/api/chart/progress')
def api_chart_progress():
    """Get progress chart data"""
    overview = monitor.get_migration_overview()
    
    # Create donut chart
    labels = ['Migrated', 'Failed', 'Testing', 'Pending', 'Rollback']
    values = [
        overview['migrated'],
        overview['failed'],
        overview['testing'],
        overview['pending'],
        overview['rollback']
    ]
    colors = ['#10B981', '#EF4444', '#F59E0B', '#6B7280', '#8B5CF6']
    
    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=values,
        hole=.3,
        marker_colors=colors
    )])
    
    fig.update_layout(
        title="Migration Progress",
        showlegend=True,
        height=400
    )
    
    return json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

@app.route('/api/chart/performance')
def api_chart_performance():
    """Get performance comparison chart"""
    perf_data = monitor.get_performance_comparison()
    averages = perf_data['averages']
    
    # Create comparison bar chart
    categories = ['Success Rate (%)', 'Avg Time (s)']
    playwright_values = [
        averages['playwright_success_rate'] * 100,
        averages['playwright_avg_time']
    ]
    firecrawl_values = [
        averages['firecrawl_success_rate'] * 100,
        averages['firecrawl_avg_time']
    ]
    
    fig = go.Figure(data=[
        go.Bar(name='Playwright', x=categories, y=playwright_values),
        go.Bar(name='Firecrawl', x=categories, y=firecrawl_values)
    ])
    
    fig.update_layout(
        title="Playwright vs Firecrawl Performance",
        barmode='group',
        height=400
    )
    
    return json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

@app.route('/api/chart/costs')
def api_chart_costs():
    """Get cost projection chart"""
    cost_data = monitor.get_cost_analysis()
    daily_usage = cost_data['daily_usage'][:30]  # Last 30 days
    
    if daily_usage:
        dates = [d['date'] for d in daily_usage]
        costs = [d['estimated_cost'] for d in daily_usage]
        
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=dates,
            y=costs,
            mode='lines+markers',
            name='Daily Cost',
            line=dict(color='#3B82F6', width=2)
        ))
        
        # Add average line
        avg_cost = cost_data['cost_projections']['daily_average']
        fig.add_hline(
            y=avg_cost,
            line_dash="dash",
            line_color="red",
            annotation_text=f"Average: ${avg_cost:.2f}"
        )
        
        fig.update_layout(
            title="Firecrawl Daily Cost Trend",
            xaxis_title="Date",
            yaxis_title="Cost ($)",
            height=400
        )
    else:
        fig = go.Figure()
        fig.add_annotation(
            text="No cost data available yet",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False
        )
        
    return json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

@app.route('/api/chart/timeline')
def api_chart_timeline():
    """Get migration timeline chart"""
    timeline_data = monitor.get_timeline_data()
    timeline = timeline_data['timeline']
    
    if timeline:
        dates = [t['date'] for t in timeline]
        cumulative = [t['cumulative_migrated'] for t in timeline]
        daily = [t['daily_migrated'] for t in timeline]
        
        fig = go.Figure()
        
        # Cumulative line
        fig.add_trace(go.Scatter(
            x=dates,
            y=cumulative,
            mode='lines',
            name='Cumulative Migrated',
            line=dict(color='#10B981', width=3)
        ))
        
        # Daily bars
        fig.add_trace(go.Bar(
            x=dates,
            y=daily,
            name='Daily Migrations',
            marker_color='#3B82F6',
            yaxis='y2'
        ))
        
        fig.update_layout(
            title="Migration Timeline",
            xaxis_title="Date",
            yaxis_title="Cumulative Sources",
            yaxis2=dict(
                title="Daily Migrations",
                overlaying='y',
                side='right'
            ),
            height=400
        )
    else:
        fig = go.Figure()
        fig.add_annotation(
            text="No migration data available yet",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False
        )
        
    return json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)


# Create templates directory and HTML template
def create_dashboard_template():
    """Create the HTML template for the dashboard"""
    template_dir = Path(__file__).parent / 'templates'
    template_dir.mkdir(exist_ok=True)
    
    html_content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Playwright to Firecrawl Migration Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <script src="https://unpkg.com/axios/dist/axios.min.js"></script>
</head>
<body class="bg-gray-100">
    <div class="container mx-auto px-4 py-8">
        <h1 class="text-3xl font-bold mb-8 text-gray-800">Migration Dashboard</h1>
        
        <!-- Overview Cards -->
        <div class="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-4 mb-8">
            <div class="bg-white rounded-lg shadow p-6">
                <h3 class="text-sm font-medium text-gray-500">Total Sources</h3>
                <p class="text-2xl font-bold text-gray-900" id="total-sources">-</p>
            </div>
            <div class="bg-white rounded-lg shadow p-6">
                <h3 class="text-sm font-medium text-gray-500">Migrated</h3>
                <p class="text-2xl font-bold text-green-600" id="migrated">-</p>
            </div>
            <div class="bg-white rounded-lg shadow p-6">
                <h3 class="text-sm font-medium text-gray-500">Failed</h3>
                <p class="text-2xl font-bold text-red-600" id="failed">-</p>
            </div>
            <div class="bg-white rounded-lg shadow p-6">
                <h3 class="text-sm font-medium text-gray-500">Testing</h3>
                <p class="text-2xl font-bold text-yellow-600" id="testing">-</p>
            </div>
            <div class="bg-white rounded-lg shadow p-6">
                <h3 class="text-sm font-medium text-gray-500">Pending</h3>
                <p class="text-2xl font-bold text-gray-600" id="pending">-</p>
            </div>
            <div class="bg-white rounded-lg shadow p-6">
                <h3 class="text-sm font-medium text-gray-500">Progress</h3>
                <p class="text-2xl font-bold text-blue-600" id="progress">-</p>
            </div>
        </div>
        
        <!-- Charts Row 1 -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
            <div class="bg-white rounded-lg shadow p-6">
                <div id="progress-chart"></div>
            </div>
            <div class="bg-white rounded-lg shadow p-6">
                <div id="performance-chart"></div>
            </div>
        </div>
        
        <!-- Charts Row 2 -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
            <div class="bg-white rounded-lg shadow p-6">
                <div id="cost-chart"></div>
            </div>
            <div class="bg-white rounded-lg shadow p-6">
                <div id="timeline-chart"></div>
            </div>
        </div>
        
        <!-- Alerts Section -->
        <div class="bg-white rounded-lg shadow p-6 mb-6">
            <h2 class="text-xl font-bold mb-4">Alerts & Issues</h2>
            <div id="alerts-container" class="space-y-2"></div>
        </div>
        
        <!-- Source Health Table -->
        <div class="bg-white rounded-lg shadow p-6">
            <h2 class="text-xl font-bold mb-4">Source Health Status</h2>
            <div class="overflow-x-auto">
                <table class="min-w-full divide-y divide-gray-200">
                    <thead class="bg-gray-50">
                        <tr>
                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Source</th>
                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Complexity</th>
                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Success Rate</th>
                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Health</th>
                        </tr>
                    </thead>
                    <tbody id="health-table" class="bg-white divide-y divide-gray-200"></tbody>
                </table>
            </div>
        </div>
    </div>
    
    <script>
        // Auto-refresh every 30 seconds
        let refreshInterval;
        
        async function fetchData() {
            try {
                // Fetch overview
                const overview = await axios.get('/api/overview');
                updateOverview(overview.data);
                
                // Fetch and update charts
                const progressChart = await axios.get('/api/chart/progress');
                Plotly.newPlot('progress-chart', JSON.parse(progressChart.data));
                
                const performanceChart = await axios.get('/api/chart/performance');
                Plotly.newPlot('performance-chart', JSON.parse(performanceChart.data));
                
                const costChart = await axios.get('/api/chart/costs');
                Plotly.newPlot('cost-chart', JSON.parse(costChart.data));
                
                const timelineChart = await axios.get('/api/chart/timeline');
                Plotly.newPlot('timeline-chart', JSON.parse(timelineChart.data));
                
                // Fetch alerts
                const alerts = await axios.get('/api/alerts');
                updateAlerts(alerts.data);
                
                // Fetch health data
                const health = await axios.get('/api/health');
                updateHealthTable(health.data);
                
            } catch (error) {
                console.error('Error fetching data:', error);
            }
        }
        
        function updateOverview(data) {
            document.getElementById('total-sources').textContent = data.total_sources;
            document.getElementById('migrated').textContent = data.migrated;
            document.getElementById('failed').textContent = data.failed;
            document.getElementById('testing').textContent = data.testing;
            document.getElementById('pending').textContent = data.pending;
            document.getElementById('progress').textContent = data.progress_percentage.toFixed(1) + '%';
        }
        
        function updateAlerts(alerts) {
            const container = document.getElementById('alerts-container');
            container.innerHTML = '';
            
            if (alerts.length === 0) {
                container.innerHTML = '<p class="text-gray-500">No active alerts</p>';
                return;
            }
            
            alerts.forEach(alert => {
                const alertClass = alert.severity === 'high' ? 'bg-red-100 border-red-400 text-red-700' :
                                  alert.severity === 'medium' ? 'bg-yellow-100 border-yellow-400 text-yellow-700' :
                                  'bg-blue-100 border-blue-400 text-blue-700';
                
                const alertDiv = document.createElement('div');
                alertDiv.className = `border-l-4 p-4 ${alertClass}`;
                alertDiv.innerHTML = `
                    <p class="font-medium">${alert.source}</p>
                    <p class="text-sm">${alert.message}</p>
                `;
                container.appendChild(alertDiv);
            });
        }
        
        function updateHealthTable(sources) {
            const tbody = document.getElementById('health-table');
            tbody.innerHTML = '';
            
            sources.forEach(source => {
                const healthClass = source.health_status === 'excellent' ? 'text-green-600' :
                                   source.health_status === 'good' ? 'text-blue-600' :
                                   source.health_status === 'fair' ? 'text-yellow-600' :
                                   source.health_status === 'poor' ? 'text-orange-600' :
                                   'text-red-600';
                
                const statusClass = source.status === 'migrated' ? 'text-green-600' :
                                   source.status === 'failed' ? 'text-red-600' :
                                   'text-purple-600';
                
                const row = document.createElement('tr');
                row.innerHTML = `
                    <td class="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">${source.name}</td>
                    <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">${source.complexity}</td>
                    <td class="px-6 py-4 whitespace-nowrap text-sm ${statusClass}">${source.status}</td>
                    <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">${(source.firecrawl_success * 100).toFixed(1)}%</td>
                    <td class="px-6 py-4 whitespace-nowrap text-sm font-medium ${healthClass}">${source.health_status.toUpperCase()}</td>
                `;
                tbody.appendChild(row);
            });
        }
        
        // Initial load
        fetchData();
        
        // Set up auto-refresh
        refreshInterval = setInterval(fetchData, 30000);
        
        // Clean up on page unload
        window.addEventListener('beforeunload', () => {
            if (refreshInterval) {
                clearInterval(refreshInterval);
            }
        });
    </script>
</body>
</html>'''
    
    template_path = template_dir / 'migration_dashboard.html'
    with open(template_path, 'w') as f:
        f.write(html_content)
        
    logger.info(f"Created dashboard template at: {template_path}")


if __name__ == "__main__":
    # Create template if it doesn't exist
    create_dashboard_template()
    
    # Run the Flask app
    app.run(host='0.0.0.0', port=8002, debug=True)