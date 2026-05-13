@echo off
cd /d "C:\Users\wamfo\ClaudeDev\EwtinFin"
call "C:\Users\wamfo\anaconda3\condabin\conda.bat" activate EwtinFin
streamlit run src/expense_tracker/app.py
pause
