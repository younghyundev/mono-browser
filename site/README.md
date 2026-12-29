# Mono Browser landing page

This is the landing page for [Mono Browser](../README.md): https://younghyundev.github.io/mono-browser/

Changes to this directory on `main` are published to GitHub Pages by `.github/workflows/site.yml`.

## View locally

There is no build tool. From this directory, run:

```sh
python3 -m http.server 5190
```

Open http://localhost:5190.

## Files

- `index.html`: Page content and markup.
- `base.css`: Resets shared by the whole page.
- `metal.css`: Page layout, type, colors and charts.
- `metal.js`: WebGL2 M in the hero. A flat M stands in when it cannot be drawn.
- `logo.js`: M outline.
- `perf.js`: 30-minute session graph and presets.
- `orbit.jpg`: Scene reflected in the metal.

## Measurements

The figures come from `bench/game-compare.md`, `bench/long-session.csv`, and `bench/mac-presets.csv` in this repository. When the app is measured again, update the figures in both `index.html` and `perf.js`.
