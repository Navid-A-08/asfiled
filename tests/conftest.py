from pathlib import Path

import pytest

from asfiled.corpus import Corpus

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    return FIXTURES


@pytest.fixture(scope="session")
def corpus(fixtures_dir: Path) -> Corpus:
    return Corpus.load(fixtures_dir)


@pytest.fixture(scope="session")
def corpus_with_constructed(fixtures_dir: Path) -> Corpus:
    return Corpus.load(fixtures_dir, include_constructed=True)
