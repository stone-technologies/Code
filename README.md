# Energy Flow Observatory

An interactive capacity model for crude oil and LNG trade. Explore supply cuts, bilateral restrictions, replacement supply, and changes in country-to-country flows.

[Website](https://stone-technologies.github.io/maritime_shock/) · [Model documents](docs/README.md) · [Source](https://github.com/stone-technologies/maritime_shock)

[Six-slide presentation](presentations/Energy_Trade_Networks_6_Slides.pdf) · [LaTeX source](presentations/Energy_Trade_Networks_Overleaf.zip)

## Run locally

```bash
python3 -m http.server 8000 --directory dist
```

Open http://localhost:8000. No installation or API key is needed for the demo.

## Model

The allocation first maximizes total imports served, then the minimum country service fraction, then minimizes absolute changes from baseline trade. Existing routes can be compared with a complete set of candidate routes.

The saved UN Comtrade snapshot is dated 24 November 2026. Historical views cover 2021–2025, with 2021 and 2025 available as scenario baselines. Crude is measured in physical barrels and LNG in liquid barrels. The model describes annual capacity under stated assumptions. It does not estimate prices or a causal effect of the 2022 crisis.

## Review

The [documentation](docs/README.md) covers the equations, data, algorithms, sensitivity measures, limitations, and worked examples. The [validation guide](docs/04-validation-and-limits.md) explains how to compare the browser results with independent linear programs in Python.

The application is in `dist/`. The numerical model is in `dist/solver.js`. Natural Earth geography is public domain, as described in [the map notice](dist/data/GEOGRAPHY_NOTICE.txt).
