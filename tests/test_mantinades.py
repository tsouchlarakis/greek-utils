"""mantinades-flashcard: splitting the clipboard into cards, and reporting a bad one."""

import csv

import pytest
from click.testing import CliRunner

from greek_utils import mantinades_flashcard as mf
from greek_utils.cli import cli

ONE = 'Στίχος ένα\nστίχος δύο,\nστίχος τρία\nστίχος τέσσερα.'
TWO = 'Άλλος στίχος; ναι\nκι ο δεύτερος,\nκι ο τρίτος\nκι ο τέταρτος!'


@pytest.fixture
def run(monkeypatch, tmp_path):
    out = tmp_path / 'mantinades_import.csv'
    dialogs = []
    monkeypatch.setattr(mf, 'IMPORT_CSV', str(out))
    monkeypatch.setattr(mf.subprocess, 'run', lambda args, **kwargs: dialogs.append(args))

    def run(clipboard):
        monkeypatch.setattr(mf.pyperclip, 'paste', lambda: clipboard)
        result = CliRunner().invoke(cli, ['mantinades-flashcard'])
        if not out.exists():
            return result, None, dialogs
        with open(out, encoding='utf-8', newline='') as f:
            return result, list(csv.reader(f, delimiter=';')), dialogs

    return run


@pytest.mark.parametrize('gap', ['\n\n', '\n\n\n', '\n \n', '\r\n\r\n'])
def test_each_mantinada_is_a_card_whatever_the_gap(run, gap):
    result, rows, dialogs = run(ONE + gap + TWO)
    assert result.exit_code == 0, result.exception
    assert dialogs == []
    assert rows == [
        ['Στίχος ένα...', 'Στίχος ένα<br>στίχος δύο,<br>στίχος τρία<br>στίχος τέσσερα.'],
        ['Άλλος στίχος; ναι...', 'Άλλος στίχος; ναι<br>κι ο δεύτερος,<br>κι ο τρίτος<br>κι ο τέταρτος!'],
    ]


def test_windows_line_ends(run):
    result, rows, _ = run((ONE + '\n\n' + TWO).replace('\n', '\r\n'))
    assert result.exit_code == 0, result.exception
    assert len(rows) == 2 and '\r' not in rows[0][1]


def test_clipboard_text_is_never_part_of_the_applescript(run):
    """The error dialog quotes the mantinada. Pasted into the script itself, a quotation mark
    broke the script (no dialog), and `" & (do shell script "...") & "` ran the command."""
    clipboard = 'Είπε " & (do shell script "touch /tmp/x") & "\nδύο\nτρία\nτέσσερα.'
    result, rows, dialogs = run(clipboard)
    assert result.exit_code != 0 and rows is None
    [args] = dialogs
    script = args[args.index('-e') + 1]
    assert 'do shell script' not in script
    assert any('do shell script' in arg for arg in args if arg is not script)
