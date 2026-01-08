# Comic Tagger with Dashboard

A Python-based comic book tagging system with a web dashboard for monitoring and statistics.

## Features

- 📚 Automatic comic book metadata tagging using ComicVine
- 📊 Web dashboard with statistics and visualizations
- 💾 SQLite database for tracking processing history
- 🔄 Retry failed/unmatched files
- 📈 Success rate tracking
- 🔍 Search and filter unmatched files

## Installation

1. **Install Python dependencies:**
```bash
pip install -r requirements.txt
```

2. **Install ComicTagger:**
```bash
pip install comictagger
```

3. **Set your ComicVine API key:**
```bash
export COMICVINE_API_KEY='your_api_key_here'
```

Or add to your `~/.bashrc` or `~/.profile`:
```bash
echo 'export COMICVINE_API_KEY="your_api_key_here"' >> ~/.bashrc
source ~/.bashrc
```

For Fish shell:
```fish
set -Ux COMICVINE_API_KEY "your_api_key_here"
```

## Usage

### Command Line

**Scan for missing metadata (no API key needed):**
```bash
python3 comic_tagger.py --missing-only
```

**Process all files with missing metadata:**
```bash
python3 comic_tagger.py
```

**Retry unmatched files:**
```bash
python3 comic_tagger.py --retry-unmatched
```

**Custom base path:**
```bash
python3 comic_tagger.py --base-path /path/to/comics/
```

**Non-interactive mode:**
```bash
python3 comic_tagger.py --non-interactive
```

### Dashboard

**Start the dashboard:**
```bash
streamlit run dashboard.py
```

Then open your browser to `http://localhost:8501`

## Dashboard Features

- **Overview Metrics**: Total runs, files processed, success rate
- **Charts**: Success/failure pie chart, recent runs timeline
- **Recent Runs Table**: Detailed history of processing runs
- **Unmatched Files**: List of files that couldn't be matched
- **Actions**: Run scans and processing directly from the dashboard
- **Export**: Export unmatched files list

## File Structure

```
.
├── comic_tagger.py      # Main processing script
├── dashboard.py         # Streamlit web dashboard
├── database.py          # SQLite database operations
├── requirements.txt     # Python dependencies
├── comic_tagger.db      # SQLite database (created on first run)
└── README.md           # This file
```

## Database Schema

### Tables

**processing_runs**: Tracks each processing run
- id, start_time, end_time, total_files, successful, failed, no_match, api_limit_hit, mode

**file_processing**: Individual file processing logs
- id, run_id, file_path, status, timestamp, error_message

**unmatched_files**: Files that couldn't be matched
- id, file_path, first_seen, last_attempted, attempt_count

## Tips

- Run `--missing-only` first to build your unmatched files list
- Use the dashboard to monitor progress and statistics
- The script automatically skips folders named `#recycle`
- API rate limits are detected and processing stops automatically
- Unmatched files are tracked and can be retried later

## Troubleshooting

**"COMICVINE_API_KEY not set"**
- Make sure you've exported the environment variable
- Get a free API key from https://comicvine.gamespot.com/api/

**"comictagger: command not found"**
- Install ComicTagger: `pip install comictagger`

**Dashboard won't start**
- Install dependencies: `pip install -r requirements.txt`
- Make sure you're in the correct directory

**Files not being found**
- Check the `--base-path` parameter
- Make sure the path exists and contains comic files

## License

MIT License - Feel free to modify and use as needed!
