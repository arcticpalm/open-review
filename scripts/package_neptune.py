"""Generate the downloadable, self-contained experiment from the reviewed source."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'experiments/neptune'
ARCHIVE = ROOT / 'docs/neptune/experiment.zip'
FILES = ['README.md','SHA256SUMS','orbit.py','reproduce.py','requirements.txt','results.csv',
         'fetch.py','jpl.json', *(f'vectors{x}.txt' for x in (5,6,7,8,10,'DES'))]


def package():
    with ZipFile(ARCHIVE, 'w') as archive:
        for name in FILES:
            archive.writestr(ZipInfo('neptune/' + name), (SOURCE / name).read_bytes())


if __name__ == '__main__':
    package()
