# SPDX-License-Identifier: Apache-2.0
"""Double-click to launch the desktop app with Python 3."""

import sys
from pathlib import Path
from tkinter import messagebox

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
try:
    from live import main
except ImportError as e:
    messagebox.showerror(
        "Koyori-TTS Zero", f"{e}\npython -m pip install -r requirements.txt"
    )
else:
    main()
