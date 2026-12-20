@echo off
title Amazing Pizza - Start ngrok
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -NoExit -File "%~dp0scripts\publish-public.ps1" -Mode ngrok -SkipBuild
