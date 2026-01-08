#!/usr/bin/env python3
"""
Comic Tagger Script - Native Library Version
Processes comic files and tags them using ComicTagger library directly
"""
import os
import sys
import argparse
from pathlib import Path
from typing import List, Tuple, Optional
import logging

# ComicTagger imports
from comictaggerlib.comicarchive import ComicArchive
from comictaggerlib.issueidentifier import IssueIdentifier
from comictaggerlib.comicvinetalker import ComicVineTalker
from comictaggerlib.settings import ComicTaggerSettings
from comictaggerlib.comicinfoxml import ComicInfoXml

from database import ComicDatabase

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ComicTagger:
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.environ.get('COMICVINE_API_KEY')
        self.db = ComicDatabase()
        self.stats = {
            'total': 0,
            'successful': 0,
            'failed': 0,
            'no_match': 0,
            'api_limit_hit': False
        }

        # Initialize ComicVine API
        if self.api_key:
            self.cv_talker = ComicVineTalker()
            self.cv_talker.api_key = self.api_key
        else:
            self.cv_talker = None

        # Initialize settings
        self.settings = ComicTaggerSettings()

    def check_api_key(self):
        """Check if API key is set"""
        if not self.api_key:
            logger.error("COMICVINE_API_KEY environment variable is not set.")
            print("Error: COMICVINE_API_KEY environment variable is not set.")
            print("Please set it with: export COMICVINE_API_KEY='your_api_key_here'")
            sys.exit(1)

    def has_metadata(self, file_path: str) -> bool:
        """Check if comic file has metadata"""
        try:
            ca = ComicArchive(file_path)

            if not ca.seems_to_be_a_comic_archive():
                logger.warning(f"Not a valid comic archive: {file_path}")
                return True  # Skip non-comic files

            # Check if it has ComicInfo.xml metadata
            if ca.has_cix():
                metadata = ca.read_cix()
                # Check if it has essential metadata (series name)
                if metadata and hasattr(metadata, 'series') and metadata.series:
                    return True

            return False

        except Exception as e:
            logger.error(f"Error checking metadata for {file_path}: {e}")
            return True  # Assume it has metadata to avoid reprocessing on error

    def search_and_identify(self, ca: ComicArchive, interactive: bool = True) -> Optional[dict]:
        """Search ComicVine and identify the comic"""
        try:
            # Create identifier
            identifier = IssueIdentifier(ca, self.settings)

            # Set ComicVine talker
            identifier.set_talker(self.cv_talker)

            # Try to get search terms from filename
            identifier.set_additional_metadata()

            # Search for matches
            matches = identifier.search()

            if not matches:
                logger.info("No matches found")
                return None

            # If interactive, let user choose
            if interactive and len(matches) > 1:
                print(f"\nFound {len(matches)} matches:")
                for i, match in enumerate(matches[:10], 1):  # Show top 10
                    print(f"{i}. {match['series']} #{match['issue_number']} ({match['year']})")

                while True:
                    choice = input("\nSelect match (1-10, or 0 to skip): ").strip()
                    if choice == '0':
                        return None
                    try:
                        idx = int(choice) - 1
                        if 0 <= idx < len(matches):
                            return matches[idx]
                    except ValueError:
                        pass
                    print("Invalid choice, try again.")

            # Non-interactive or single match: use best match
            return matches[0] if matches else None

        except Exception as e:
            logger.error(f"Error during search: {e}")
            if "rate limit" in str(e).lower() or "429" in str(e):
                self.stats['api_limit_hit'] = True
            return None

    def apply_metadata(self, ca: ComicArchive, match: dict) -> bool:
        """Apply metadata to comic archive"""
        try:
            # Fetch full issue details from ComicVine
            issue_id = match.get('issue_id')
            if not issue_id:
                logger.error("No issue ID in match")
                return False

            # Get full metadata from ComicVine
            cv_metadata = self.cv_talker.fetch_issue_data(issue_id)

            if not cv_metadata:
                logger.error("Failed to fetch issue metadata")
                return False

            # Write metadata to archive
            if ca.write_cix(cv_metadata):
                logger.info("Metadata written successfully")
                return True
            else:
                logger.error("Failed to write metadata")
                return False

        except Exception as e:
            logger.error(f"Error applying metadata: {e}")
            if "rate limit" in str(e).lower() or "429" in str(e):
                self.stats['api_limit_hit'] = True
            return False

    def convert_to_cbz(self, file_path: str) -> Optional[str]:
        """Convert comic to CBZ format if needed"""
        try:
            ca = ComicArchive(file_path)

            # If already CBZ, return as-is
            if file_path.lower().endswith('.cbz'):
                return file_path

            # Convert to CBZ
            new_path = file_path.rsplit('.', 1)[0] + '.cbz'

            if ca.export_as_zip(new_path):
                # Delete original if conversion successful
                try:
                    os.remove(file_path)
                    logger.info(f"Converted and deleted original: {file_path}")
                except Exception as e:
                    logger.warning(f"Could not delete original: {e}")

                return new_path
            else:
                logger.error("Failed to convert to CBZ")
                return file_path

        except Exception as e:
            logger.error(f"Error converting to CBZ: {e}")
            return file_path

    def tag_file(self, file_path: str, run_id: int, interactive: bool = True) -> Tuple[bool, str]:
        """Tag a single comic file"""
        try:
            # Open comic archive
            ca = ComicArchive(file_path)

            if not ca.seems_to_be_a_comic_archive():
                msg = "Not a valid comic archive"
                logger.warning(f"{file_path}: {msg}")
                self.stats['failed'] += 1
                self.db.log_file_processing(run_id, file_path, 'failed', msg)
                return False, msg

            # Search and identify
            logger.info(f"Searching for: {file_path}")
            match = self.search_and_identify(ca, interactive)

            if self.stats['api_limit_hit']:
                return False, "API rate limit hit"

            if not match:
                msg = "No match found"
                logger.info(f"{file_path}: {msg}")
                self.stats['no_match'] += 1
                self.db.add_unmatched_file(file_path)
                self.db.log_file_processing(run_id, file_path, 'no_match')
                return False, msg

            # Apply metadata
            logger.info(f"Applying metadata: {match.get('series')} #{match.get('issue_number')}")
            if self.apply_metadata(ca, match):

                # Convert to CBZ if needed (and delete original)
                new_path = self.convert_to_cbz(file_path)

                # Success
                self.stats['successful'] += 1
                self.db.log_file_processing(run_id, new_path, 'success')
                self.db.remove_unmatched_file(file_path)
                if new_path != file_path:
                    self.db.remove_unmatched_file(new_path)

                return True, f"Tagged: {match.get('series')} #{match.get('issue_number')}"
            else:
                msg = "Failed to apply metadata"
                logger.error(f"{file_path}: {msg}")
                self.stats['failed'] += 1
                self.db.log_file_processing(run_id, file_path, 'failed', msg)
                return False, msg

        except Exception as e:
            msg = str(e)
            logger.error(f"Error tagging {file_path}: {msg}")

            if "rate limit" in msg.lower() or "429" in msg:
                self.stats['api_limit_hit'] = True
                return False, "API rate limit hit"

            self.stats['failed'] += 1
            self.db.log_file_processing(run_id, file_path, 'failed', msg)
            return False, msg

    def find_comic_files(self, base_path: str) -> List[str]:
        """Find all comic files in directory"""
        comic_files = []
        base = Path(base_path)

        if not base.exists():
            logger.error(f"Base path does not exist: {base_path}")
            return []

        for folder in base.iterdir():
            if not folder.is_dir():
                continue

            # Skip #recycle folder
            if '#recycle' in folder.name.lower():
                logger.info(f"Skipping: {folder}")
                continue

            logger.info(f"Scanning: {folder}")

            # Find all .cbz and .cbr files
            for ext in ['*.cbz', '*.cbr']:
                for file in folder.rglob(ext):
                    comic_files.append(str(file))

        return comic_files

    def process_missing_only(self, base_path: str):
        """Scan for files with missing metadata and add to database"""
        print("=== Scanning for missing metadata ===")
        logger.info("Starting missing metadata scan")

        run_id = self.db.start_run(mode='missing_scan')

        comic_files = self.find_comic_files(base_path)
        print(f"Found {len(comic_files)} comic files")
        logger.info(f"Found {len(comic_files)} comic files")

        missing_count = 0
        for file_path in comic_files:
            if not self.has_metadata(file_path):
                print(f"Missing metadata: {file_path}")
                logger.info(f"Missing metadata: {file_path}")
                self.db.add_unmatched_file(file_path)
                missing_count += 1

        self.stats['total'] = len(comic_files)
        self.stats['no_match'] = missing_count
        self.db.end_run(run_id, self.stats)

        print(f"\n=== Scan Complete ===")
        print(f"Total files scanned: {len(comic_files)}")
        print(f"Files missing metadata: {missing_count}")
        logger.info(f"Scan complete: {missing_count}/{len(comic_files)} missing metadata")

    def process_all(self, base_path: str, interactive: bool = True):
        """Process all files with missing metadata"""
        print("=== Processing files with missing metadata ===")
        logger.info("Starting full processing")

        # Check API key for tagging
        self.check_api_key()

        run_id = self.db.start_run(mode='full_process')

        comic_files = self.find_comic_files(base_path)
        print(f"Found {len(comic_files)} comic files")
        logger.info(f"Found {len(comic_files)} comic files")

        for file_path in comic_files:
            if self.stats['api_limit_hit']:
                print("\n⚠️  API rate limit hit! Stopping...")
                logger.warning("API rate limit hit, stopping processing")
                break

            if not self.has_metadata(file_path):
                print(f"\nProcessing: {file_path}")
                self.stats['total'] += 1

                success, message = self.tag_file(file_path, run_id, interactive)

                if success:
                    print(f"✓ {message}")
                else:
                    print(f"✗ {message}")
                    if self.stats['api_limit_hit']:
                        break

        self.db.end_run(run_id, self.stats)
        self.print_summary()

    def retry_unmatched(self, interactive: bool = True):
        """Retry processing unmatched files"""
        print("=== Retrying unmatched files ===")
        logger.info("Starting retry of unmatched files")

        # Check API key
        self.check_api_key()

        unmatched = self.db.get_unmatched_files()

        if not unmatched:
            print("No unmatched files found.")
            logger.info("No unmatched files to retry")
            return

        print(f"Found {len(unmatched)} unmatched files")
        logger.info(f"Found {len(unmatched)} unmatched files")

        run_id = self.db.start_run(mode='retry_unmatched')

        for file_path in unmatched:
            if self.stats['api_limit_hit']:
                print("\n⚠️  API rate limit hit! Stopping...")
                logger.warning("API rate limit hit, stopping retry")
                break

            if not os.path.exists(file_path):
                print(f"File not found: {file_path}")
                logger.warning(f"File not found: {file_path}")
                continue

            print(f"\nRetrying: {file_path}")
            self.stats['total'] += 1

            success, message = self.tag_file(file_path, run_id, interactive)

            if success:
                print(f"✓ {message}")
            else:
                print(f"✗ {message}")
                if self.stats['api_limit_hit']:
                    break

        self.db.end_run(run_id, self.stats)
        self.print_summary()

    def print_summary(self):
        """Print processing summary"""
        print("\n=== Summary ===")
        print(f"Total files processed: {self.stats['total']}")
        print(f"Successful: {self.stats['successful']}")
        print(f"Failed: {self.stats['failed']}")
        print(f"No match: {self.stats['no_match']}")
        if self.stats['api_limit_hit']:
            print("⚠️  API rate limit was hit during processing")

        logger.info(f"Processing summary: {self.stats}")

def main():
    parser = argparse.ArgumentParser(description='Comic Tagger with Database Tracking')
    parser.add_argument('--missing-only', action='store_true',
                       help='Only scan for missing metadata, don\'t tag')
    parser.add_argument('--retry-unmatched', action='store_true',
                       help='Retry tagging unmatched files')
    parser.add_argument('--base-path', default='/mnt/synology/comics/',
                       help='Base path for comic files')
    parser.add_argument('--non-interactive', action='store_true',
                       help='Run in non-interactive mode (no prompts)')

    args = parser.parse_args()

    tagger = ComicTagger()

    try:
        if args.retry_unmatched:
            tagger.retry_unmatched(interactive=not args.non_interactive)
        elif args.missing_only:
            tagger.process_missing_only(args.base_path)
        else:
            tagger.process_all(args.base_path, interactive=not args.non_interactive)
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        logger.info("Processing interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        print(f"\nError: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
