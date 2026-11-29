from .base import TOOLS
from . import doc, img, social, video, pdf, auto, office, media2, batchc  # noqa: F401  （匯入即註冊）

ORDER = {"doc": 0, "img": 1, "social": 2, "vid": 3, "pdf": 4, "auto": 5}
TOOLS.sort(key=lambda t: ORDER[t["cat"]])
TOOL_MAP = {t["id"]: t for t in TOOLS}


def public_tools():
    return [{k: v for k, v in t.items() if k != "fn"} for t in TOOLS]
