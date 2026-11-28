@echo off
cd /d %~dp0
if not exist data\register.csv python scripts\make_sample_data.py
python -m asha.app
