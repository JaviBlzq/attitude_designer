# Spacecraft model assets

The repository includes NASA's small Mir GLB and a PyVista-readable STL derivative.
To refresh both, install `pip install -e ".[model]"` and run
`python scripts/fetch_nasa_model.py`. The application never requires this download: its procedural bus,
panels and payload model is always available offline.
