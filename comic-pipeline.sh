#!/bin/bash

# Log files
LOG_FILE="comic-tagger.log"
NO_MATCH_FILE="no-matches.txt"

# Check if reprocessing unmatched files
if [ "$1" == "--retry-unmatched" ]; then
    # Check for ComicVine API key (needed for tagging)
    if [ -z "$COMICVINE_API_KEY" ]; then
        echo "Error: COMICVINE_API_KEY environment variable is not set."
        echo "Please set it with: export COMICVINE_API_KEY='your_api_key_here'"
        echo "Or add it to your ~/.bashrc or ~/.profile"
        exit 1
    fi
    
    echo "=== Reprocessing unmatched files ==="
    
    if [ ! -f "$NO_MATCH_FILE" ]; then
        echo "No unmatched files found. Run the script normally first."
        exit 1
    fi
    
    while IFS= read -r file; do
        if [ -f "$file" ]; then
            echo "Retrying: $file"
	    # new command comictagger -s -t cr -f  -o -w -e --delete-rar --abort-on-conflict 
            result=$(comictagger -o --delete-original --online --auto-imprint -s comicvine --cv-api-key="$COMICVINE_API_KEY" "$file" < /dev/tty 2>&1 | tee -a "$LOG_FILE")
            
            # Check for API limit (ComicVine rate limit)
            if echo "$result" | grep -qi "rate limit\|api limit\|429"; then
                echo ""
                echo "⚠️  API RATE LIMIT REACHED! Aborting..."
                echo "$result" | grep -i "rate limit"
                exit 1
            fi
            
            echo "---"
        fi
    done < "$NO_MATCH_FILE"
    
    exit 0
fi

# Check for --missing-only flag
MISSING_ONLY=false
if [ "$1" == "--missing-only" ]; then
    MISSING_ONLY=true
fi

# Only check for API key if we're actually tagging (not just scanning for missing)
if [ "$MISSING_ONLY" = false ]; then
    if [ -z "$COMICVINE_API_KEY" ]; then
        echo "Error: COMICVINE_API_KEY environment variable is not set."
        echo "Please set it with: export COMICVINE_API_KEY='your_api_key_here'"
        echo "Or add it to your ~/.bashrc or ~/.profile"
        echo ""
        echo "Note: You can still scan for missing files with --missing-only flag"
        exit 1
    fi
fi

# Normal processing
# Clear previous log (but not no-matches)
> "$LOG_FILE"

# Deduplicate no-matches file if it exists
if [ -f "$NO_MATCH_FILE" ]; then
    sort -u "$NO_MATCH_FILE" -o "$NO_MATCH_FILE"
fi

# Function to check if file has metadata
has_metadata() {
    local file="$1"
    # Check if file has ComicInfo.xml or other metadata
    comictagger -p "$file" 2>&1 | grep -q "series"
    return $?
}

# Process each subfolder except #recycle
for folder in /mnt/synology/comics/*/; do
    # Skip #recycle folder
    if [[ "$folder" == *"#recycle"* ]]; then
        echo "Skipping: $folder"
        continue
    fi
    
    echo ""
    echo "=== Processing folder: $folder ==="
    
    # Find all comic files (cbz, cbr) in the folder
    find "$folder" -type f \( -name "*.cbz" -o -name "*.cbr" \) | while IFS= read -r file; do
        
        # Check if file has metadata
        if ! has_metadata "$file"; then
            echo "Missing metadata: $file"
            
            # If --missing-only flag, just add to no-matches and skip processing
            if [ "$MISSING_ONLY" = true ]; then
                echo "$file" >> "$NO_MATCH_FILE"
                echo "Added to no-matches: $file"
                continue
            fi
            
            # Tag the file
            result=$(comictagger -o --delete-original --online --auto-imprint -s comicvine --cv-api-key="$COMICVINE_API_KEY" --issue-id-only "$file" < /dev/tty 2>&1)
            
            # Check for API limit
            if echo "$result" | grep -qi "rate limit\|api limit\|429"; then
                echo ""
                echo "⚠️  API RATE LIMIT REACHED! Aborting..."
                echo "$result" | grep -i "rate limit"
                echo "$result" >> "$LOG_FILE"
                exit 1
            fi
            
            # Log full output
            echo "$result" | tee -a "$LOG_FILE"
            
            # Check for "No Match" or similar failures in output
            if echo "$result" | grep -qi "no.*match\|not found\|failed"; then
                echo "$file" >> "$NO_MATCH_FILE"
                echo "⚠ No match found for: $file"
            else
                echo "✓ Tagged: $file"
            fi
        fi
    done
    
    # Check if the subshell exited due to rate limit
    if [ $? -eq 1 ]; then
        exit 1
    fi
done

# Final deduplication of no-matches file
if [ -f "$NO_MATCH_FILE" ]; then
    sort -u "$NO_MATCH_FILE" -o "$NO_MATCH_FILE"
fi

echo ""
echo "=== Summary ==="
echo "Full log: $LOG_FILE"
echo "No matches: $NO_MATCH_FILE"
echo "No match count: $(wc -l < "$NO_MATCH_FILE")"
echo ""
if [ "$MISSING_ONLY" = true ]; then
    echo "Missing files have been added to $NO_MATCH_FILE"
else
    echo "To retry unmatched files with different options, run:"
    echo "./comic-pipeline.sh --retry-unmatched"
fi
echo ""
echo "To only scan for missing files without processing, run:"
echo "./comic-pipeline.sh --missing-only"
