"""SQL fragments shared by repositories, so an access rule is written once."""

from typing import LiteralString

# Requires `folders fo` joined and a boolean parameter `unlocked`.
FOLDER_VISIBLE: LiteralString = "(fo.visibility = 'public' OR %(unlocked)s)"
