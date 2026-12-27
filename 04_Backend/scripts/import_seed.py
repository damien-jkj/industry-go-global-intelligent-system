import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.import_seed import import_seed
if __name__=='__main__':
    print(import_seed())
