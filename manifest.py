# Keep the port's default frozen modules. For a board with its own manifest,
# replace this include with that board's manifest.
include("$(PORT_DIR)/boards/manifest.py")

# Replace this line with freeze("modules", (...)) to select specific files.
freeze("modules")
