"""verb-flashcard and show as commands: how the verb is typed, and the Glosbe fallback."""

import unicodedata

import pytest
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
