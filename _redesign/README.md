# Local homepage preview

From the repository root, start the preview with the project’s Python environment.

~~~sh
_redesign/.venv/bin/python _redesign/build.py --serve 4173
~~~

Open <http://127.0.0.1:4173/>. To rebuild while the preview is open, run the same command without the serve option, then refresh the browser. The build uses rsync to update changed files in the local dist directory.

For a fresh checkout on macOS or Linux, first create the environment and install its dependencies.

~~~sh
python3 -m venv _redesign/.venv
_redesign/.venv/bin/python -m pip install -r _redesign/requirements.txt
~~~

The build reads the existing About and Writing pages, news Markdown, publication BibTeX, portfolio YAML, and media assets. It verifies the CV against its source manifest and caches responsive images locally. The layout, styles, and browser interactions live under this directory.
