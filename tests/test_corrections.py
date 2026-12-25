"""The hand-checked corrections in data/conjugation_corrections.json: they are in the shipped
dataset, they re-correct a fresh scrape, and they touch nothing but the wrong form they name."""

import json
import unicodedata
from os.path import dirname, join

import pytest
from click.testing import CliRunner

from greek_utils.cli import cli
from greek_utils.conjugation_checks import conjugation_failures
from greek_utils.conjugation_repair import apply_corrections, load_corrections

ROOT = dirname(dirname(__file__))
PERSONS = ('1sg', '2sg', '3sg', '1pl', '2pl', '3pl')


@pytest.fixture(scope='module')
def data() -> dict:
    with open(join(ROOT, 'verb_conjugations.json'), encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture(scope='module')
def corrections() -> dict:
    return load_corrections()


def cells(data: dict, verb: str, tense: str) -> list[str]:
    return [data[verb]['conjugation'][f'{tense}_{p}'] for p in PERSONS]


def accents(form: str) -> int:
    return unicodedata.normalize('NFD', form).count('\u0301')


def test_every_correction_is_in_the_dataset(data, corrections):
    missing = [(verb, key) for verb, changes in corrections.items() for key, (_, right) in changes.items()
               if data[verb]['conjugation'][key] != right]
    assert missing == []


def test_a_fresh_scrape_is_corrected_again(data, corrections):
    scraped = {verb: {**data[verb], 'conjugation': data[verb]['conjugation']
                      | {key: wrong for key, (wrong, _) in changes.items()}}
               for verb, changes in corrections.items()}
    corrected, changed = apply_corrections(scraped, corrections)
    assert changed == sum(len(c) for c in corrections.values())
    assert corrected == {verb: data[verb] for verb in corrections}


def test_a_cell_that_no_longer_holds_the_wrong_form_is_left_alone(corrections):
    fixed_by_the_site = {'επιλέγω': {'conjugation': {'past_imperfect_1sg': 'κάτι άλλο'}, 'example_usages': {}}}
    corrected, changed = apply_corrections(fixed_by_the_site, corrections)
    assert corrected == fixed_by_the_site and changed == 0


def test_corrected_verbs_pass_the_checks(data, corrections):
    assert [v for v in corrections if conjugation_failures(data[v]['conjugation'])] == []


def test_active_imperfects_have_active_endings(data):
    """cooljugator glued the passive endings onto the active stem: επιλέγω's imperfect was
    επέλεγόμουν, επέλεγόσουν, ... έπελεγόνταν. An active verb takes -α, -ες, -ε, -αμε, -ατε, -αν,
    and the stressed augment goes when the stress moves on (επέλεγα, επιλέγαμε)."""
    assert cells(data, 'επιλέγω', 'past_imperfect') == [
        'επέλεγα', 'επέλεγες', 'επέλεγε', 'επιλέγαμε', 'επιλέγατε', 'επέλεγαν']
    assert cells(data, 'κλέβω', 'past_imperfect') == ['έκλεβα', 'έκλεβες', 'έκλεβε', 'κλέβαμε', 'κλέβατε', 'έκλεβαν']
    assert cells(data, 'θέλω', 'past_imperfect') == ['ήθελα', 'ήθελες', 'ήθελε', 'θέλαμε', 'θέλατε', 'ήθελαν']
    bad = [(verb, form) for verb, entry in data.items()
           if verb.endswith(('ω', 'ώ')) and not conjugation_failures(entry['conjugation'])
           for form in cells(data, verb, 'past_imperfect') if accents(form) > 1]
    assert bad == []


def test_future_and_aorist_belong_to_the_verb(data):
    """Cells that held another verb's, voice's or tense's form."""
    # The simple future shares the aorist's stem: διέταξα, θα διατάξω (was διατάσω).
    for verb, future, aorist in (
        ('διατάζω', 'θα διατάξω', 'διέταξα'),
        ('στάζω', 'θα στάξω', 'έσταξα'),
        ('σωπαίνω', 'θα σωπάσω', 'σώπασα'),  # was σωπύνω
        ('δεσμεύω', 'θα δεσμεύσω', 'δέσμευσα'),  # was δεσμέψω
        ('ξαίνω', 'θα ξάνω', 'έξανα'),  # was ξύνω, another verb
        ('εμπλέκω', 'θα εμπλέξω', 'ενέπλεξα'),  # was the passive εμπλακώ
        ('παράγω', 'θα παραγάγω', 'παρήγαγα'),  # were παραχθώ (passive) and παρήχθα
        ('παραγγέλνω', 'θα παραγγείλω', 'παράγγειλα'),  # was the imperfect παράγγελνα
        ('σκάζω', 'θα σκάσω', 'έσκασα'),  # was the imperfect έσκαζα
        ('διακηρύσσω', 'θα διακηρύξω', 'διακήρυξα'),  # was διακήρυψα
        ('ξεπαλουκώνω', 'θα ξεπαλουκώσω', 'ξεπαλούκωσα'),  # was ξεκαλουπώνω's table
    ):
        assert (cells(data, verb, 'future_simple')[0], cells(data, verb, 'past_aorist')[0]) == (future, aorist)


def test_stress_is_on_the_right_syllable(data):
    assert cells(data, 'χρειάζομαι', 'past_imperfect')[5] == 'χρειάζονταν'  # was χρείαζονταν
    assert cells(data, 'δοκιμάζω', 'past_imperfect') == [
        'δοκίμαζα', 'δοκίμαζες', 'δοκίμαζε', 'δοκιμάζαμε', 'δοκιμάζατε', 'δοκίμαζαν']  # was δόκιμαζα
    assert cells(data, 'καθυστερώ', 'past_aorist') == [  # was καθυστερησα, κάθυστερησαμε
        'καθυστέρησα', 'καθυστέρησες', 'καθυστέρησε', 'καθυστερήσαμε', 'καθυστερήσατε', 'καθυστέρησαν']
    assert cells(data, 'γκρινιάζω', 'past_aorist')[3:5] == ['γκρινιάξαμε', 'γκρινιάξατε']  # was γκρινίαξαμε


def test_imperatives_of_common_verbs(data):
    """The εσύ imperative has no ε- augment (φτάσε, not the past έφτασε), and one of three
    or more syllables is stressed on the third from the end (ύπαρξε)."""
    def imperative(verb, aspect):
        return data[verb]['conjugation'][f'imperative_{aspect}_mood_2sg']

    assert [imperative('φτάνω', a) for a in ('imperfect', 'perfect')] == ['φτάνε', 'φτάσε']
    assert [imperative('νιώθω', a) for a in ('imperfect', 'perfect')] == ['νιώθε', 'νιώσε']
    assert imperative('υπάρχω', 'perfect') == 'ύπαρξε'
    assert imperative('προλαβαίνω', 'perfect') == 'πρόλαβε'  # was πόλαβε


def test_reflexive_verbs_have_their_imperatives_in_the_right_columns(data):
    """cooljugator lists ετοιμάσου / ετοιμαστείτε as the imperfective and "να ετοιμάζεσαι" /
    ετοιμάζεστε as the perfective: the two columns are swapped, so the card was refused."""
    def imperatives(verb):
        conj = data[verb]['conjugation']
        return [conj[f'imperative_{a}_mood_{p}'] for p in ('2sg', '2pl') for a in ('imperfect', 'perfect')]

    assert imperatives('ετοιμάζομαι') == ['—', 'ετοιμάσου', 'ετοιμάζεστε', 'ετοιμαστείτε']
    assert imperatives('φαντάζομαι') == ['—', 'φαντάσου', 'φαντάζεστε', 'φανταστείτε']
    assert imperatives('κάθομαι') == ['—', 'κάτσε', 'κάθεστε', 'καθίστε']
    assert imperatives('κουράζομαι') == ['—', 'κουράσου', 'κουράζεστε', 'κουραστείτε']  # was κουράσσου
    assert cells(data, 'ντύνομαι', 'past_aorist')[0] == 'ντύθηκα'  # was ντήθηκα
    assert cells(data, 'κινούμαι', 'past_imperfect')[0] == 'κινούμουν'  # was κινόμουν


def test_common_reflexive_verbs_get_a_card():
    for verb in ('σηκώνομαι', 'ντύνομαι', 'κάθομαι', 'φαντάζομαι'):
        result = CliRunner().invoke(cli, ['verb-flashcard', '--verb', verb, '--stdout'])
        assert result.exit_code == 0, result.output
        assert '<table' in result.output
