"""The Cooljugator scraper against synthetic pages: no network, no real site markup beyond
the ids the selectors name."""

import json
import pickle
import shutil
import unicodedata

import pytest
import requests
from click.testing import CliRunner

from greek_utils import scrape_conjugations as sc
from greek_utils.cli import cli

VERBS = ['γράφω', 'παίζω', 'τρέχω']


def page(verb: str) -> bytes:
    return f'''<html><body>
        <div id="infinitive0"><div class="meta-form">{verb}</div></div>
        <div id="present2"><div class="meta-form">{verb[:-1]}εις</div></div>
        <table id="example-sentences"><tr><td>Εγώ {verb}.</td><td>An example.</td></tr></table>
        </body></html>'''.encode()


class Site:
    """Stands in for requests.get. `broken` maps a verb to a status code or an exception."""

    def __init__(self):
        self.broken = {}
        self.calls = []

    def __call__(self, url, **kwargs):
        assert kwargs.get('timeout'), 'a request without a timeout can hang the scrape for ever'
        verb = url.rsplit('/', 1)[1]
        self.calls.append(verb)
        problem = self.broken.get(verb, 200)
        if isinstance(problem, Exception):
            raise problem
        response = requests.Response()
        response.status_code = problem
        response._content = page(verb) if problem == 200 else b'<html>Bad gateway</html>'
        return response


@pytest.fixture
def site(monkeypatch, tmp_path):
    site = Site()
    (tmp_path / 'verb_list.txt').write_text('\n'.join(VERBS), encoding='utf-8')
    monkeypatch.setattr(sc.requests, 'get', site)
    monkeypatch.setattr(sc, 'tmp_verb_data_dpath', str(tmp_path / 'partial'))
    monkeypatch.setattr(sc, 'verb_list_fpath', str(tmp_path / 'verb_list.txt'))
    monkeypatch.setattr(sc, 'RETRY_WAIT_SECONDS', 0)
    monkeypatch.setattr(sc, 'send2trash', shutil.rmtree)
    return site


def scrape(tmp_path):
    out = tmp_path / 'out.json'
    result = CliRunner().invoke(cli, ['scrape-conjugations', '--json-output-fpath', str(out)])
    return result, json.loads(out.read_text(encoding='utf-8')) if out.exists() else None


def test_scrape_writes_every_verb_from_one_request_each(site, tmp_path):
    result, data = scrape(tmp_path)
    assert result.exit_code == 0, result.output
    assert sorted(data) == VERBS
    assert data['γράφω']['conjugation']['present_simple_2sg'] == 'γράφεις'
    assert data['γράφω']['conjugation']['past_aorist_1sg'] == ''
    assert data['γράφω']['example_usages'] == {'Εγώ γράφω.': 'An example.'}
    assert sorted(site.calls) == VERBS
    assert not (tmp_path / 'partial').exists()


@pytest.mark.parametrize('problem', [502, requests.ConnectionError('dropped')])
def test_a_failed_page_is_not_saved_as_an_empty_verb(site, tmp_path, problem):
    site.broken['παίζω'] = problem
    result, data = scrape(tmp_path)
    assert result.exit_code == 1 and isinstance(result.exception, SystemExit)
    assert 'παίζω' in result.output
    assert data is None

    # the next run fetches only what is missing
    site.broken.clear()
    site.calls.clear()
    result, data = scrape(tmp_path)
    assert result.exit_code == 0, result.output
    assert sorted(data) == VERBS and data['παίζω']['conjugation']['present_simple_1sg'] == 'παίζω'
    assert site.calls == ['παίζω']


def test_an_interrupted_scrape_resumes(site, tmp_path):
    site.broken['τρέχω'] = KeyboardInterrupt()
    scrape(tmp_path)
    done = len(list((tmp_path / 'partial').glob('*.pkl')))
    site.broken.clear()
    site.calls.clear()
    result, data = scrape(tmp_path)
    assert result.exit_code == 0 and sorted(data) == VERBS
    assert len(site.calls) == len(VERBS) - done


def test_a_verb_the_site_does_not_have_is_left_out(site, tmp_path):
    site.broken['παίζω'] = 404
    result, data = scrape(tmp_path)
    assert result.exit_code == 0, result.output
    assert sorted(data) == ['γράφω', 'τρέχω']
    assert 'παίζω' in result.output


def test_a_dead_site_stops_the_scrape_instead_of_trying_every_verb(site, tmp_path, monkeypatch):
    many = [f'ρήμα{c}ω' for c in 'αβγδεζηθικ']
    (tmp_path / 'verb_list.txt').write_text('\n'.join(many), encoding='utf-8')
    site.broken = dict.fromkeys(many, 503)
    result, data = scrape(tmp_path)
    assert result.exit_code == 1 and data is None
    assert len(set(site.calls)) == sc.MAX_FAILURES_IN_A_ROW


def test_saved_verbs_are_matched_when_the_disk_decomposes_file_names(site, tmp_path):
    (tmp_path / 'partial').mkdir()
    saved = {'conjugation': {'present_simple_1sg': 'γράφω'}, 'example_usages': {}}
    (tmp_path / 'partial' / (unicodedata.normalize('NFD', 'γράφω') + '.pkl')).write_bytes(pickle.dumps(saved))
    result, data = scrape(tmp_path)
    assert result.exit_code == 0 and data['γράφω'] == saved
    assert 'γράφω' not in site.calls
