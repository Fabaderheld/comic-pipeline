#!/bin/bash

# Log files
LOG_FILE="comic-tagger.log"
NO_MATCH_FILE="no-matches.txt"

# Check if reprocessing unmatched files
if [ "$1" == "--retry-unmatched" ]; then
    echo "=== Reprocessing unmatched files ==="
    
    if [ ! -f "$NO_MATCH_FILE" ]; then
        echo "No unmatched files found. Run the script normally first."
        exit 1
    fi
    
    while IFS= read -r file; do
        if [ -f "$file" ]; then
            echo "Retrying: $file"
            metron-tagger -o -mc --delete-original -z "$file" 2>&1 | tee -a "$LOG_FILE"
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

# Normal processing
# Clear previous log (but not no-matches)
> "$LOG_FILE"

# Deduplicate no-matches file if it exists
if [ -f "$NO_MATCH_FILE" ]; then
    sort -u "$NO_MATCH_FILE" -o "$NO_MATCH_FILE"
fi

# Process each subfolder except #recycle
for folder in /mnt/synology/comics/*/; do
    # Skip #recycle folder
    if [[ "$folder" == *"#recycle"* ]]; then
        echo "Skipping: $folder"
        continue
    fi
    
    echo ""
    echo "=== Processing folder: $folder ==="
    
    # Get list of files without metadata
    output=$(metron-tagger -mc --missing "$folder")
    
    # Filter for file paths and strip carriage returns
    echo "$output" | grep '^/' | tr -d '\r' | while IFS= read -r file; do
        if [ -f "$file" ]; then
            
            # If --missing-only flag, just add to no-matches and skip processing
            if [ "$MISSING_ONLY" = true ]; then
                echo "$file" >> "$NO_MATCH_FILE"
                echo "Added to no-matches: $file"
                continue
            fi
            
            # Capture output to check for "No Match"
            result=$(metron-tagger -o -mc --accept-only --delete-original -z --skip-multiple "$file" 2>&1)
            
            # Log full output
            echo "$result" | tee -a "$LOG_FILE"
            
            # Check for "No Match" in output
            if echo "$result" | grep -q "No Match"; then
                echo "$file" >> "$NO_MATCH_FILE"
            fi
        fi
    done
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
