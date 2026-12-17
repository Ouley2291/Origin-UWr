# Origin UWr

Desktop app for data analysis: spreadsheet with formulas, plots, curve fitting
and Python scripts in one project file.

## Run from source

```
python -m venv venv
venv\Scripts\activate
pip install -e .[dev]
python -m origin_uwr
```

## Tests

```
pytest
ruff check src tests
```

## Build the Windows app

```
pyinstaller --noconfirm origin-uwr.spec
```

The app appears in `dist/Origin UWr`. Share the whole folder, for example as a
zip file. It runs without Python, start it with `Origin UWr.exe`.
