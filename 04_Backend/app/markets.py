from pathlib import Path
import json
from typing import Literal

MARKETS=json.loads((Path(__file__).resolve().parents[1]/'data/markets.json').read_text(encoding='utf8'))
ISO={code:r['name'] for code,r in MARKETS.items()}
Country=Literal[tuple(ISO.values())]
DEFAULT_MARKETS=['德国','美国','巴西','泰国','澳大利亚','南非']
