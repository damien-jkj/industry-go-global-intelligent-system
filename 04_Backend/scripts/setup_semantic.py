"""Download public model weights into the user's cache. No credentials needed."""
import hashlib
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

REV='2c4055b12046f11709e9df2c122e59ffbdc2f900'
BASE='https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/'
FILES={
    'tokenizer.json':'b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441',
    'onnx/model_quantized.onnx':'66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc',
}
CACHE=Path.home()/'.cache'/'yuanhang'/'minilm-v1'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    CACHE.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=CACHE) as tmp:
        for name,expected in FILES.items():
            dest=CACHE/Path(name).name
            if dest.exists() and digest(dest)==expected:continue
            target=Path(tmp)/dest.name
            for version in (REV,'main'):
                result=subprocess.run(['curl','-fsSL','--retry','1','--connect-timeout','20','--speed-limit','1024','--speed-time','60',
                                       BASE+version+'/'+name,'-o',str(target)])
                if not result.returncode and digest(target)==expected:
                    target.replace(dest)
                    break
            else:raise RuntimeError('Download or integrity check failed: '+name)
    print('Model verified:',CACHE)


if __name__=='__main__':
    main()
