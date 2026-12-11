"""搭子：角色定义、人设提示词、记忆。"""

from studypal.buddy.memory import BuddyMemory, get_memory
from studypal.buddy.persona import (
    BUDDY_ROLES,
    DEFAULT_ROLE_ID,
    build_system_prompt,
    get_role,
    normalize_role_id,
)

__all__ = [
    "BUDDY_ROLES",
    "DEFAULT_ROLE_ID",
    "build_system_prompt",
    "get_role",
    "normalize_role_id",
    "BuddyMemory",
    "get_memory",
]
