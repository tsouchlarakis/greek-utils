"""verb-flashcard and show as commands: how the verb is typed, and the Glosbe fallback."""

import unicodedata

import pytest
import requests
from click.testing import CliRunner

from greek_utils import verb_flashcard as vf
from greek_utils.cli import cli


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError('unexpected network call')

    monkeypatch.setattr(vf.requests, 'get', refuse)


@pytest.mark.parametrize('typed', [unicodedata.normalize('NFD', 'γράφω'), ' γράφω ', 'Γράφω'])
def test_a_verb_is_found_however_its_accent_is_encoded(typed):
    """A verb copied from a file name or a Mac app can carry its accent as a separate
    character (α + U+0301); it is the same verb."""
    card = CliRunner().invoke(cli, ['verb-flashcard', '--verb', typed, '--stdout'])
    assert card.exit_code == 0, card.output
    assert card.output.startswith('γράφω<br>') and '<table' in card.output
    shown = CliRunner().invoke(cli, ['show', '--verb', typed, '--num-examples', '0'])
    assert 'έγραψα' in shown.output


def test_the_glosbe_fallback_prints_only_the_card_on_stdout(monkeypatch):
    monkeypatch.setattr(vf, 'scrape_glosbe_translation', lambda word: ['to blip', 'to blop'])
    result = CliRunner().invoke(cli, ['verb-flashcard', '--verb', 'μπλιπάρω', '--stdout'])
    assert result.exit_code == 0
    assert result.stdout == 'μπλιπάρω<br><br>to blip, to blop\n'
    assert 'Glosbe' in result.stderr


def test_glosbe_unreachable_is_an_error_message_not_a_traceback(monkeypatch):
    def offline(*args, **kwargs):
        raise requests.ConnectionError('offline')

    monkeypatch.setattr(vf.requests, 'get', offline)
    result = CliRunner().invoke(cli, ['verb-flashcard', '--verb', 'μπλιπάρω', '--stdout'])
    assert result.exit_code == 1 and isinstance(result.exception, SystemExit)
    assert 'μπλιπάρω' in result.stderr and 'Glosbe' in result.stderr
    assert result.stdout == ''
