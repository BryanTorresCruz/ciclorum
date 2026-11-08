"""Download the official YOLO26x COCO model for local inference."""
import hashlib
from pathlib import Path
from urllib.request import urlopen

DESTINATION = Path(__file__).resolve().parents[1] / 'data' / 'model-artifacts'
FILES = {
    'yolo26x.pt': 'https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26x.pt',
}


def main():
    DESTINATION.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        target = DESTINATION / name
        temporary = target.with_suffix(target.suffix + '.part')
        try:
            with urlopen(url, timeout=90) as source, temporary.open('wb') as output:
                while chunk := source.read(1024 * 1024):
                    output.write(chunk)
            if temporary.stat().st_size < (100_000_000):
                raise RuntimeError('The model download is incomplete: ' + name)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        print(name + ': SHA256 ' + hashlib.sha256(target.read_bytes()).hexdigest())
    print('YOLO26x is ready. Restart the app if needed.')

if __name__ == '__main__':
    main()
