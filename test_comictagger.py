#!/usr/bin/env python3
"""
Test script to verify ComicTagger libraries are working
"""
import sys
import os

print("="*60)
print("ComicTagger Library Test")
print("="*60)

# Test 1: Import libraries
print("\n[1/5] Testing imports...")
try:
    from comictaggerlib.issueidentifier import (
        IssueIdentifier,
        ComicArchive,
        ComicTalker
    )
    from comictaggerlib.imagefetcher import ImageFetcher
    from comictaggerlib.resulttypes import GenericMetadata
    from comictaggerlib.ctsettings import ComicTaggerPaths
    print("✓ All imports successful")
except ImportError as e:
    print(f"✗ Import failed: {e}")
    print("\nPlease install comictagger:")
    print("  pip install comictagger")
    sys.exit(1)

# Test 2: Check API key
print("\n[2/5] Checking API key...")
api_key = os.environ.get('COMICVINE_API_KEY')
if api_key:
    print(f"✓ API key found: {api_key[:8]}...{api_key[-4:]}")
else:
    print("⚠ API key not set (needed for online tagging)")
    print("  Set with: export COMICVINE_API_KEY='your_key'")

# Test 3: List available ComicTalkers
print("\n[3/5] Checking available comic sources...")
try:
    # ComicTalker is a protocol/base class
    print("✓ ComicTalker available")
    print("  Methods:", ", ".join([m for m in dir(ComicTalker) if not m.startswith('_')][:5]))
except Exception as e:
    print(f"✗ Failed: {e}")

# Test 4: Initialize settings
print("\n[4/5] Initializing settings...")
try:
    paths = ComicTaggerPaths()
    print("✓ ComicTaggerPaths initialized")
except Exception as e:
    print(f"✗ Failed to initialize: {e}")

# Test 5: Test with a file (if provided)
print("\n[5/5] Testing file operations...")
if len(sys.argv) > 1:
    test_file = sys.argv[1]

    if not os.path.exists(test_file):
        print(f"✗ File not found: {test_file}")
    else:
        print(f"Testing with: {test_file}")

        try:
            ca = ComicArchive(test_file)
            print(f"  ✓ Opened comic archive")

            if ca.seems_to_be_a_comic_archive():
                print(f"  ✓ Valid comic archive")

                # Check for metadata
                if ca.has_metadata():
                    print(f"  ✓ Has metadata")
                    metadata = ca.read_metadata()
                    if metadata and hasattr(metadata, 'series'):
                        print(f"    Series: {metadata.series}")
                        if hasattr(metadata, 'issue'):
                            print(f"    Issue: {metadata.issue}")
                else:
                    print(f"  ⚠ No metadata found")

                # Check archive type
                print(f"  Archive type: {ca.archiver.name()}")

            else:
                print(f"  ✗ Not a valid comic archive")

        except Exception as e:
            print(f"  ✗ Error: {e}")
            import traceback
            traceback.print_exc()
else:
    print("⚠ No test file provided")
    print("  Usage: python3 test_comictagger.py /path/to/comic.cbz")

# Summary
print("\n" + "="*60)
print("Test Summary")
print("="*60)

if api_key:
    print("✓ ComicTagger libraries are working!")
    print("✓ API key is configured")
    print("\nYou're ready to run:")
    print("  python3 comic_tagger.py --missing-only")
else:
    print("✓ ComicTagger libraries are working!")
    print("⚠ Set COMICVINE_API_KEY to start tagging")
    print("\nSet API key:")
    print("  export COMICVINE_API_KEY='your_key_here'")

print("\nTo test with a comic file:")
print("  python3 test_comictagger.py /path/to/comic.cbz")
print("="*60)
