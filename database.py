"""
Database module for comic tagging operations
Stores processing history, stats, and unmatched files
"""
import sqlite3
from datetime import datetime
from typing import List, Dict, Optional
import json

class ComicDatabase:
    def __init__(self, db_path: str = "comic_tagger.db"):
        self.db_path = db_path
        self.init_database()

    def init_database(self):
        """Initialize database tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Processing runs table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS processing_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_time TIMESTAMP,
                end_time TIMESTAMP,
                total_files INTEGER,
                successful INTEGER,
                failed INTEGER,
                no_match INTEGER,
                api_limit_hit BOOLEAN,
                mode TEXT
            )
        """)

        # Individual file processing table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS file_processing (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER,
                file_path TEXT,
                status TEXT,
                timestamp TIMESTAMP,
                error_message TEXT,
                FOREIGN KEY (run_id) REFERENCES processing_runs(id)
            )
        """)

        # Unmatched files table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS unmatched_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_path TEXT UNIQUE,
                first_seen TIMESTAMP,
                last_attempted TIMESTAMP,
                attempt_count INTEGER DEFAULT 1
            )
        """)

        conn.commit()
        conn.close()

    def start_run(self, mode: str = "normal") -> int:
        """Start a new processing run"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO processing_runs (start_time, mode) VALUES (?, ?)",
            (datetime.now(), mode)
        )
        run_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return run_id

    def end_run(self, run_id: int, stats: Dict):
        """End a processing run with stats"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE processing_runs 
            SET end_time = ?, total_files = ?, successful = ?, 
                failed = ?, no_match = ?, api_limit_hit = ?
            WHERE id = ?
        """, (
            datetime.now(),
            stats.get('total', 0),
            stats.get('successful', 0),
            stats.get('failed', 0),
            stats.get('no_match', 0),
            stats.get('api_limit_hit', False),
            run_id
        ))
        conn.commit()
        conn.close()

    def log_file_processing(self, run_id: int, file_path: str, 
                           status: str, error_message: str = None):
        """Log individual file processing"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO file_processing 
            (run_id, file_path, status, timestamp, error_message)
            VALUES (?, ?, ?, ?, ?)
        """, (run_id, file_path, status, datetime.now(), error_message))
        conn.commit()
        conn.close()

    def add_unmatched_file(self, file_path: str):
        """Add or update unmatched file"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO unmatched_files (file_path, first_seen, last_attempted, attempt_count)
            VALUES (?, ?, ?, 1)
            ON CONFLICT(file_path) DO UPDATE SET
                last_attempted = ?,
                attempt_count = attempt_count + 1
        """, (file_path, datetime.now(), datetime.now(), datetime.now()))
        conn.commit()
        conn.close()

    def get_unmatched_files(self) -> List[str]:
        """Get all unmatched files"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT file_path FROM unmatched_files ORDER BY last_attempted DESC")
        files = [row[0] for row in cursor.fetchall()]
        conn.close()
        return files

    def remove_unmatched_file(self, file_path: str):
        """Remove file from unmatched list (after successful tagging)"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM unmatched_files WHERE file_path = ?", (file_path,))
        conn.commit()
        conn.close()

    def get_stats(self) -> Dict:
        """Get overall statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Total runs
        cursor.execute("SELECT COUNT(*) FROM processing_runs WHERE end_time IS NOT NULL")
        total_runs = cursor.fetchone()[0]

        # Total files processed
        cursor.execute("SELECT SUM(total_files) FROM processing_runs WHERE end_time IS NOT NULL")
        total_files = cursor.fetchone()[0] or 0

        # Success rate
        cursor.execute("SELECT SUM(successful), SUM(failed), SUM(no_match) FROM processing_runs WHERE end_time IS NOT NULL")
        successful, failed, no_match = cursor.fetchone()
        successful = successful or 0
        failed = failed or 0
        no_match = no_match or 0

        # Unmatched files count
        cursor.execute("SELECT COUNT(*) FROM unmatched_files")
        unmatched_count = cursor.fetchone()[0]

        # Recent runs
        cursor.execute("""
            SELECT start_time, end_time, total_files, successful, failed, no_match, mode
            FROM processing_runs 
            WHERE end_time IS NOT NULL
            ORDER BY start_time DESC 
            LIMIT 10
        """)
        recent_runs = cursor.fetchall()

        conn.close()

        return {
            'total_runs': total_runs,
            'total_files': total_files,
            'successful': successful,
            'failed': failed,
            'no_match': no_match,
            'unmatched_count': unmatched_count,
            'recent_runs': recent_runs
        }
