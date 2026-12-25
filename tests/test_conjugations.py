"""
Paradigm checks and the kaikki repair of verb_conjugations.json (greek-utils#19).

Known forms come from the kaikki.org Wiktionary extract; the broken cells are the ones
cooljugator.com served and the scraper copied (εργάζομαι's aorist αυτοί εργάστηκα, θέλω's
imperatives θέλσου / να θέλεις).
"""

import json
from os.path import dirname, join

import pytest
from click.testing import CliRunner

from greek_utils.cli import cli
from greek_utils.conjugation_checks import conjugation_failures, malformed_cells, paradigm_failures
from greek_utils.conjugation_repair import KaikkiVerbs, failing_verbs, repair

ROOT = dirname(dirname(__file__))
FIXTURES = join(dirname(__file__), 'fixtures')
# Verbs whose table fails a check after the repair (637 before it). The repair has no
# source for their cells, so verb-flashcard refuses them. Lower this when a repair lands;
# never raise it.
FAILING_CEILING = 397


@pytest.fixture(scope='module')
def data() -> dict:
    with open(join(ROOT, 'verb_conjugations.json'), encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture(scope='module')
def kaikki() -> KaikkiVerbs:
    return KaikkiVerbs.load(join(FIXTURES, 'kaikki-verbs.jsonl'))


def imperatives(conj: dict) -> tuple:
    return (
        conj['imperative_imperfect_mood_2sg'],
        conj['imperative_perfect_mood_2sg'],
        conj['imperative_imperfect_mood_2pl'],
        conj['imperative_perfect_mood_2pl'],
    )


# The scraped cells, put back over the repaired row.
SCRAPED = {
    'εργάζομαι': {
        'past_aorist_3pl': 'εργάστηκα',
        'imperative_imperfect_mood_2sg': 'εργάσου',
        'imperative_perfect_mood_2sg': 'να εργάζεσαι',
        'imperative_imperfect_mood_2pl': 'εργαστείτε',
        'imperative_perfect_mood_2pl': 'εργάζεστε',
    },
    'θέλω': {
        'past_aorist_3pl': 'θέλησα',
        'imperative_imperfect_mood_2sg': 'θέλσου',
        'imperative_perfect_mood_2sg': 'να θέλεις',
        'imperative_imperfect_mood_2pl': 'θελήστε',
        'imperative_perfect_mood_2pl': 'θέλετε',
    },
    'συμβουλεύω': {'past_imperfect_3pl': 'συμβόυλευ', 'past_aorist_3pl': 'συμβούλεψα'},
    # Not in the fixture: only the derivable αυτοί (εγώ + ν) can be repaired.
    'φιγουράρω': {'past_aorist_3pl': 'φιγουράρισα'},
}


def scraped(data: dict, verb: str) -> dict:
    return {**data[verb]['conjugation'], **SCRAPED[verb]}


@pytest.mark.parametrize('verb', sorted(SCRAPED))
def test_scraped_cells_fail_the_checks(data, verb):
    assert conjugation_failures(scraped(data, verb))


def test_dataset_has_the_known_forms(data):
    erg, thelo = data['εργάζομαι']['conjugation'], data['θέλω']['conjugation']
    assert erg['past_aorist_3pl'] == 'εργάστηκαν'
    assert imperatives(erg) == ('—', 'εργάσου', 'εργάζεστε', 'εργαστείτε')
    assert thelo['past_aorist_3pl'] == 'θέλησαν'
    assert imperatives(thelo) == ('θέλε', 'θέλησε', 'θέλετε', 'θελήστε')
    assert data['οργανώνω']['conjugation']['past_aorist_3pl'] == 'οργάνωσαν'
    assert data['συμβουλεύω']['conjugation']['past_imperfect_3pl'] == 'συμβούλευαν'
    for verb in ('εργάζομαι', 'θέλω', 'οργανώνω', 'συμβουλεύω'):
        assert conjugation_failures(data[verb]['conjugation']) == []


def test_repair_takes_the_source_forms(data, kaikki):
    broken = {verb: {'conjugation': scraped(data, verb), 'example_usages': {}} for verb in SCRAPED}
    repaired, changes = repair(broken, kaikki)
    erg, thelo = repaired['εργάζομαι']['conjugation'], repaired['θέλω']['conjugation']
    assert erg['past_aorist_3pl'] == 'εργάστηκαν'
    assert imperatives(erg) == ('—', 'εργάσου', 'εργάζεστε', 'εργαστείτε')
    assert thelo['past_aorist_3pl'] == 'θέλησαν'
    assert imperatives(thelo) == ('θέλε', 'θέλησε', 'θέλετε', 'θελήστε')
    assert repaired['συμβουλεύω']['conjugation']['past_imperfect_3pl'] == 'συμβούλευαν'
    assert repaired['φιγουράρω']['conjugation']['past_aorist_3pl'] == 'φιγουράρισαν'
    assert set(changes) == set(SCRAPED)
    assert failing_verbs(repaired) == ['φιγουράρω']  # its imperatives have no source


def test_repair_never_invents_an_imperative(data, kaikki):
    """Swapping φιγουράρω's columns would pass the checks with φιγούρασου, which is not a
    form; with no source the imperatives stay as scraped and the verb stays failing."""
    conj = scraped(data, 'φιγουράρω')
    repaired, _ = repair({'φιγουράρω': {'conjugation': conj, 'example_usages': {}}}, kaikki)
    assert imperatives(repaired['φιγουράρω']['conjugation']) == imperatives(conj)


def test_repair_leaves_passing_verbs_alone(data, kaikki):
    passing = {verb: data[verb] for verb in ('θέλω', 'οργανώνω')}
    repaired, changes = repair(passing, kaikki)
    assert repaired == passing and changes == {}


def test_source_rare_form_only_without_an_unmarked_one(kaikki):
    assert kaikki.form('εισβάλλω', False, 'imperative_imperfective', '2sg') == 'είσβαλλε'  # tagged rare
    assert kaikki.form('θέλω', False, 'aorist', '3pl') == 'θέλησαν'
    assert kaikki.form('θέλω', False, 'imperfect', '3pl') == 'ήθελαν'
    assert kaikki.form('άγνωστο', False, 'aorist', '3pl') is None


def test_checks_accept_not_in_use_and_impersonal_verbs():
    forms = {
        'present': ['εργάζομαι', 'εργάζεσαι', 'εργάζεται', 'εργαζόμαστε', 'εργάζεστε', 'εργάζονται'],
        'future': ['θα εργαστώ', 'θα εργαστείς', 'θα εργαστεί', 'θα εργαστούμε', 'θα εργαστείτε', 'θα εργαστούν'],
        'aorist': ['εργάστηκα', 'εργάστηκες', 'εργάστηκε', 'εργαστήκαμε', 'εργαστήκατε', 'εργάστηκαν'],
        'imperfect': ['εργαζόμουν', 'εργαζόσουν', 'εργαζόταν', 'εργαζόμασταν', 'εργαζόσασταν', 'εργάζονταν'],
        'imperative_imperfective': ['—', 'εργάζεστε'],
        'imperative_perfective': ['εργάσου', 'εργαστείτε'],
    }
    assert paradigm_failures(forms) == []
    impersonal = {'present': ['χιονίζει'] * 6, 'aorist': ['χιόνισε'] * 5 + ['χιόνισαν']}
    assert paradigm_failures(impersonal) == []
    assert paradigm_failures({'present': ['αιτώ'] * 6, 'aorist': ['αιτούμαι'] + [''] * 5}) == [
        ('aorist', 0, 'εγώ not an aorist form')
    ]
    assert paradigm_failures({'future': ['εργαστώ']}) == [('future', 0, 'future without θα')]


def test_whole_dataset_failures_only_fall(data):
    assert len(failing_verbs(data)) <= FAILING_CEILING


def test_verb_flashcard_refuses_a_failing_table(data):
    verb = next(v for v in failing_verbs(data) if v == 'φιγουράρω')
    result = CliRunner().invoke(cli, ['verb-flashcard', '--verb', verb, '--stdout'])
    assert result.exit_code != 0
    assert '<table' not in result.output
    assert 'fails paradigm checks' in result.output


def test_verb_flashcard_emits_the_repaired_table():
    result = CliRunner().invoke(cli, ['verb-flashcard', '--verb', 'θέλω', '--stdout'])
    assert result.exit_code == 0, result.output
    assert '<table' in result.output and 'θέλησαν' in result.output and 'θέλσου' not in result.output


def test_template_labels_are_accented():
    with open(join(ROOT, 'greek_utils', 'templates', 'verb_flashcard_template.html'), encoding='utf-8') as f:
        template = f.read()
    for label in ('>εγώ<', '>εσύ<', '>αυτ(ός/ή/ό)<', '>εμείς<', '>εσείς<', '>αυτ(οί/ές/ά)<'):
        assert label in template
    for label in ('>εγω<', '>εσυ<', '>αυτ(ος/η/ο)<'):
        assert label not in template


def test_imperative_table_left_out_when_no_imperative_is_in_use():
    from greek_utils.helpers import logger_setup
    from greek_utils.verb_flashcard import conjugation_to_html, has_imperative

    conj = {f'{t}_{p}': f'x{t}{p}' for t in ('present_simple', 'future_simple', 'past_aorist', 'past_imperfect')
            for p in ('1sg', '2sg', '3sg', '1pl', '2pl', '3pl')}
    logger = logger_setup(name='test_imperatives')
    none = conj | {k: '' for k in ('imperative_imperfect_mood_2sg', 'imperative_imperfect_mood_2pl')} \
        | {k: '—' for k in ('imperative_perfect_mood_2sg', 'imperative_perfect_mood_2pl')}
    assert not has_imperative(none)
    out = conjugation_to_html(none, logger)
    assert out.count('<table') == 2 and 'Imperative' not in out and out.rstrip().endswith('</table>')

    some = none | {'imperative_perfect_mood_2sg': 'γράψε'}
    out = conjugation_to_html(some, logger)
    assert out.count('<table') == 3 and 'Imperative' in out and 'γράψε' in out


def test_corpus_examples_filtered_and_capped():
    from greek_utils.verb_flashcard import usable_example

    assert usable_example('Σου συμπαραστάθηκα.', "I've supported you.")
    assert not usable_example('Αν θέλεις μπορούμε να φύγουμε.', 'lf you want we can leave.')
    assert not usable_example('Αν δεν θέλετε να τον δείτε,', "If you don't want to see him,")
    assert not usable_example('" Αγάπη μου, βγάλτε αυτά τα gIasses"', '"Sweetheart, take off those glasses."')
    assert not usable_example('Ο Ντιν υπήρξε γλυκός... και τώρα του φέρεσαι σαν σκουπίδι.', 'Dean has been sweet.')
    assert not usable_example('Σου συμπαραστάθηκα. Ξέρουμε πόσο σου αρέσει.', "I've supported you.")
    assert not usable_example('Μπορείτε να παίζεις με τα αισθήματά μου ΑΠ θέλετε.', 'You can play all you want.')
    # no subtitle examples unless asked for; then at most the number asked for
    none = CliRunner().invoke(cli, ['verb-flashcard', '--verb', 'θέλω', '--stdout'])
    assert none.exit_code == 0, none.output
    assert '<em>' not in none.output
    some = CliRunner().invoke(cli, ['verb-flashcard', '--verb', 'θέλω', '--stdout', '--num-examples', '2'])
    assert 1 <= some.output.count('<em>') <= 2


def test_bold_covers_the_whole_word():
    """Andoni, 2026-12-20: <b>συμπαραστάθηκε</b>ς on a card. A shorter form inside a longer
    word must never be bolded on its own."""
    from greek_utils.verb_flashcard import bold_forms, partial_bold

    forms = ['συμπαραστάθηκε', 'συμπαραστάθηκες', 'συμπαραστάθηκα', 'να συμπαραστέκεσαι', 'συμπαραστέκεσαι']
    for order in (forms, list(reversed(forms))):
        out = bold_forms('Δεν συμπαραστάθηκες στον συνάδελφό σου.', order)
        assert out == 'Δεν <b>συμπαραστάθηκες</b> στον συνάδελφό σου.'
        assert not partial_bold(out)
    assert bold_forms('Μου συμπαραστάθηκε.', forms) == 'Μου <b>συμπαραστάθηκε</b>.'
    assert bold_forms('Πρέπει να συμπαραστέκεσαι.', forms) == 'Πρέπει <b>να συμπαραστέκεσαι</b>.'
    # a form that appears only as part of a longer word is left plain, not half bolded
    assert bold_forms('Οι συμπαραστάτες ήρθαν.', ['συμπαραστ']) == 'Οι συμπαραστάτες ήρθαν.'
    assert partial_bold('Δεν <b>συμπαραστάθηκε</b>ς στο.')
    assert partial_bold('Δεν συμ<b>παραστάθηκες</b> στο.')


def test_every_dataset_example_bolds_whole_words(data):
    from greek_utils.verb_flashcard import bold_forms, partial_bold

    bad = [g for v in data.values() for g in v.get('example_usages') or {}
           if partial_bold(bold_forms(g, v['conjugation'].values()))]
    assert bad == []


def test_tables_fit_a_phone_width():
    """No table has more than three columns (person + two tenses), each fixed-layout with
    wrapping cells, so nothing runs off a phone screen (Andoni, 2026-12-20)."""
    import re
    with open(join(ROOT, 'greek_utils', 'templates', 'verb_flashcard_template.html'), encoding='utf-8') as f:
        template = f.read()
    tables = re.findall(r'<table\b.*?</table>', template, re.DOTALL)
    assert len(tables) == 3
    for t in tables:
        assert 'table-layout: fixed' in t
        for row in re.findall(r'<tr>(.*?)</tr>', t, re.DOTALL):
            assert len(re.findall(r'<t[dh]\b', row)) == 3
        assert all('overflow-wrap: anywhere' in c for c in re.findall(r'<t[dh]\b[^>]*>', t))


# Verbs whose table passes the paradigm checks but holds a cell that is not a written Greek
# word. verb-flashcard refuses them too. Lower this when a repair lands; never raise it.
MALFORMED_CEILING = 22


@pytest.mark.parametrize(('form', 'reason'), [
    ('επέλεγόμουν', 'two stress marks'),
    ('καθυστερησα', 'no stress mark'),
    ('αρμόζεετε', 'stress before the third syllable from the end'),
    ('χρείαζονταν', 'stress before the third syllable from the end'),
    ('απoκλείετε', 'not a plain Greek word'),  # the o is Latin
    (' καθαρίστηκα', 'not a plain Greek word'),
    ('επίκηρυσσ', 'not a Greek word ending'),
])
def test_malformed_cells_are_found(form, reason):
    conj = {'present_simple_1sg': 'γράφω', 'past_aorist_1sg': form}
    assert malformed_cells(conj) == [('aorist', 0, reason)]


@pytest.mark.parametrize('form', [
    'θα πιω', 'πες', 'λες',  # one syllable, no stress mark
    'αγκάλιασα', 'έφτιαξα', 'έλιωσα', 'ένιωθα', 'ήπιαμε',  # ια, ιω read as one syllable
    'κελάηδησα', 'κορόιδεψα', 'καταπράυνα', 'θα πραΰνω',  # άη, όι; άυ and αΰ are two sounds
    'ερχόταν(ε)', 'να ετοιμάζεσαι', '—', '-', '',
    'ερχο\u0301μουν',  # a decomposed accent
])
def test_well_formed_cells_are_accepted(form):
    assert malformed_cells({'present_simple_1sg': 'γράφω', 'past_imperfect_1sg': form}) == []


def test_malformed_tables_only_fall(data):
    malformed = [v for v, e in data.items()
                 if malformed_cells(e['conjugation']) and not conjugation_failures(e['conjugation'])]
    assert len(malformed) <= MALFORMED_CEILING


@pytest.mark.parametrize('verb', ['αντιτίθεμαι', 'μελετιέμαι'])  # αντιτιθεμάόμουν; no forms at all
def test_verb_flashcard_refuses_a_malformed_table(verb):
    result = CliRunner().invoke(cli, ['verb-flashcard', '--verb', verb, '--stdout'])
    assert result.exit_code != 0
    assert '<table' not in result.output
