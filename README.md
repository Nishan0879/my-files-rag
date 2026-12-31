# My Files

Ask questions about your own files and see where each answer came from.
It runs on your own Windows computer. No API key, no account, no cost.

- **Private:** your files are read on your computer. After setup, no internet is needed.
- **Honest:** if your files do not have the answer, it says "I don't know."
- **Sources:** each answer shows the file, the page (for PDFs) and the text it used.

## What you need

- Windows 10 or 11
- 16 GB of RAM (a graphics card helps, but is not required)
- About 9 GB of free disk space
- [Python 3.12 or newer](https://www.python.org/downloads/)
- [Ollama](https://ollama.com/download)

## Set up (one time)

1. On this GitHub page, click **Code**, then **Download ZIP**. Right-click the ZIP and choose **Extract All**.
2. Install Python and Ollama from the links above.
3. Double-click `setup.bat`. It installs a few small packages and downloads two AI models (6.4 GB).

Windows may warn you about `.bat` files from the internet. You can open them in Notepad to read them first.

## Use it

1. Copy files into the `my_files` folder. PDF, DOCX, TXT, MD and CSV work. To try it first, copy the files from `examples`.
2. Double-click `start.bat`. Your browser opens the page. Keep the black window open.
3. Type a question and press Enter.

After you add or change files, click **Update files**. The program never changes your files.

Tip: do not put this folder inside OneDrive or Dropbox if your files are private, because they copy files to the cloud.

## Limits

- The AI can make mistakes. Check important facts in the source text.
- It cannot read scanned pages or text inside pictures.
- Each question stands alone. It does not remember earlier questions.
- It is made for one person on one computer. Do not put it on a public server.

## Privacy

The `data` folder keeps the index and a log of every question and answer on your computer.
To erase them, stop the program and delete the `data` folder.

## How it works

```
Add files:  read text -> cut into pieces -> bge-m3 -> SQLite
Ask:        question -> search by meaning + exact words -> best 5 pieces -> qwen3:8b -> answer + sources
```

All settings are in `config.py`.

## Test it

Copy the `examples` files into an empty `my_files` folder. Then run:

```
.venv\Scripts\python ingest.py
.venv\Scripts\python tests\run_test.py
```

To check only that codes like `AB-123` do not also match look-alikes like `AB-124` or `XY-123`
(no Ollama needed, about one second):

```
.venv\Scripts\python tests\test_codes.py
```

If you use other files or models, write your own `tests/questions.csv` and set `MIN_CLOSENESS` in `config.py` from the results.

## License

MIT. See `LICENSE`. The AI models and Python packages have their own licenses.
