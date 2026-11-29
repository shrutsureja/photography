"""SQL fragments shared by repositories, so an access rule is written once."""

from typing import LiteralString

# Requires `folders fo` joined and a boolean parameter `unlocked`.
FOLDER_VISIBLE: LiteralString = "(fo.visibility = 'public' OR %(unlocked)s)"

# "Not me" given in any search of the session. Requires `photos p` and a parameter `session`.
NOT_REJECTED: LiteralString = """
    NOT EXISTS (
        SELECT 1 FROM match_feedback r JOIN searches rs ON rs.id = r.search_id
        WHERE rs.session_id = %(session)s AND r.photo_id = p.id AND r.verdict = 'not_me')
"""
