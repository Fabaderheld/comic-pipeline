"""
Streamlit Dashboard for Comic Tagger
Shows statistics, logs, and unmatched files
"""
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import plotly.express as px
import plotly.graph_objects as go
from database import ComicDatabase
import subprocess
import os

# Page config
st.set_page_config(
    page_title="Comic Tagger Dashboard",
    page_icon="📚",
    layout="wide"
)

# Initialize database
@st.cache_resource
def get_database():
    return ComicDatabase()

db = get_database()

# Title
st.title("📚 Comic Tagger Dashboard")

# Sidebar
st.sidebar.header("Actions")

# Refresh button
if st.sidebar.button("🔄 Refresh Data"):
    st.cache_resource.clear()
    st.rerun()

# Run operations
st.sidebar.subheader("Run Operations")

base_path = st.sidebar.text_input("Base Path", value="/mnt/synology/comics/")

if st.sidebar.button("🔍 Scan for Missing"):
    with st.spinner("Scanning for missing metadata..."):
        result = subprocess.run(
            ['python3', 'comic_tagger.py', '--missing-only', '--base-path', base_path],
            capture_output=True,
            text=True
        )
        st.sidebar.success("Scan complete!")
        st.sidebar.code(result.stdout)

if st.sidebar.button("▶️ Process All"):
    st.sidebar.warning("This will start processing in the terminal. Check your terminal window.")
    subprocess.Popen(['python3', 'comic_tagger.py', '--base-path', base_path])

if st.sidebar.button("🔁 Retry Unmatched"):
    st.sidebar.warning("This will start processing in the terminal. Check your terminal window.")
    subprocess.Popen(['python3', 'comic_tagger.py', '--retry-unmatched'])

# Get stats
stats = db.get_stats()

# Main metrics
st.header("📊 Overview")

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric("Total Runs", stats['total_runs'])

with col2:
    st.metric("Total Files Processed", stats['total_files'])

with col3:
    st.metric("Successful", stats['successful'], 
              delta=f"{(stats['successful']/max(stats['total_files'],1)*100):.1f}%")

with col4:
    st.metric("Failed", stats['failed'])

with col5:
    st.metric("Unmatched Files", stats['unmatched_count'])

# Charts
st.header("📈 Statistics")

col1, col2 = st.columns(2)

with col1:
    # Success rate pie chart
    if stats['total_files'] > 0:
        fig = go.Figure(data=[go.Pie(
            labels=['Successful', 'Failed', 'No Match'],
            values=[stats['successful'], stats['failed'], stats['no_match']],
            hole=.3,
            marker_colors=['#00cc96', '#ef553b', '#ffa15a']
        )])
        fig.update_layout(title="Processing Results")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data available yet. Run a scan first!")

with col2:
    # Recent runs bar chart
    if stats['recent_runs']:
        runs_df = pd.DataFrame(stats['recent_runs'], 
                              columns=['Start', 'End', 'Total', 'Success', 'Failed', 'No Match', 'Mode'])
        runs_df['Start'] = pd.to_datetime(runs_df['Start'])

        fig = px.bar(runs_df, x='Start', y=['Success', 'Failed', 'No Match'],
                    title="Recent Processing Runs",
                    labels={'value': 'Files', 'Start': 'Run Date'},
                    barmode='stack')
        st.plotly_chart(fig, use_container_width=True)

# Recent runs table
st.header("🕐 Recent Runs")

if stats['recent_runs']:
    runs_df = pd.DataFrame(stats['recent_runs'], 
                          columns=['Start Time', 'End Time', 'Total Files', 
                                  'Successful', 'Failed', 'No Match', 'Mode'])
    runs_df['Start Time'] = pd.to_datetime(runs_df['Start Time']).dt.strftime('%Y-%m-%d %H:%M:%S')
    runs_df['End Time'] = pd.to_datetime(runs_df['End Time']).dt.strftime('%Y-%m-%d %H:%M:%S')

    st.dataframe(runs_df, use_container_width=True)
else:
    st.info("No runs recorded yet.")

# Unmatched files
st.header("❌ Unmatched Files")

unmatched = db.get_unmatched_files()

if unmatched:
    st.write(f"Total unmatched files: {len(unmatched)}")

    # Search/filter
    search = st.text_input("🔍 Search files", "")

    if search:
        filtered = [f for f in unmatched if search.lower() in f.lower()]
    else:
        filtered = unmatched

    # Show files
    for i, file_path in enumerate(filtered[:100]):  # Limit to 100 for performance
        st.text(file_path)

    if len(filtered) > 100:
        st.warning(f"Showing first 100 of {len(filtered)} files. Use search to filter.")

    # Export button
    if st.button("📥 Export Unmatched Files"):
        with open('unmatched_export.txt', 'w') as f:
            f.write('\n'.join(unmatched))
        st.success("Exported to unmatched_export.txt")
else:
    st.success("No unmatched files! 🎉")

# Footer
st.sidebar.markdown("---")
st.sidebar.markdown("### About")
st.sidebar.info("""
**Comic Tagger Dashboard**

Monitor your comic tagging operations:
- View processing statistics
- Track unmatched files
- Run scans and processing
- Export data

Made with ❤️ and Python
""")
