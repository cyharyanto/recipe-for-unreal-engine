"""Heights that follow from the layout and that the level needs too: props stand on the deck."""

import json

from kit.mesh import OUT
from layout import SHOP

(OUT / "levels.json").write_text(json.dumps(dict(deck=SHOP["deck"])))
