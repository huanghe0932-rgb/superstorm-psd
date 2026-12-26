---
name: superstorm-psd
description: List fonts and text in existing PSD files, export a CSV font inventory, or generate layered PSD and PNG variants from local JSON templates.
---

Use Python 3.11 and the dependencies in requirements.txt. Run the bundled `superstorm_psd.py` by its full path when outside the repository. For a small test from this directory use

```sh
python superstorm_psd.py build demo/print.json trial.psd --set title=ECHO
python superstorm_psd.py inspect trial.psd
python superstorm_psd.py fonts trial.psd -o fonts.csv
```

For a font inventory, pass one or more existing PSDs or folders to `fonts`. Omit `-o` for a JSON report. Check warnings before summarizing. The CSV contains document text. Keep it local unless the user authorizes sharing it. Report the stored PostScript names only. Smart object contents, font availability and licensing require separate checks.

Keep images under the manifest directory. Use a new output basename for each variant, including previews. Templates list layers from bottom to top. Start with demo/print.json for a poster, or consult README.md for batch syntax. For new text, check that the font supports the target language and that the box is large enough.

Inspect the resulting PSD and compare canvas, ordered layer names and actual text to the request. Review the PNG for clipping. State which checks ran. Only claim application-level editing when the file was opened and edited in that application. Never use the builder to overwrite a user's existing PSD.
