import click

import json
import logging
import pyperclip
import re
import urllib.parse
from os.path import dirname, join

import requests
from bs4 import BeautifulSoup

from greek_utils.conjugation_checks import conjugation_failures, malformed_cells
from greek_utils.helpers import logger_setup, verb_key


class Attribute():
    pass


IMPERATIVE_KEYS = (
    'imperative_imperfect_mood_2sg', 'imperative_imperfect_mood_2pl',
    'imperative_perfect_mood_2sg', 'imperative_perfect_mood_2pl',
)


def has_imperative(conj: dict) -> bool:
    """True when the verb has at least one imperative form in use. A verb without one
    (προκύπτω, an impersonal) gets no imperative table: a table of dashes teaches nothing."""
    return any(str(conj.get(k) or '').strip() not in ('', '—', '-') for k in IMPERATIVE_KEYS)


def conjugation_to_html(conj: dict, logger: logging.Logger) -> str:
    """
    Convert the conjugation dictionary output of `get_conjugation()`
    to HTML that will populate the Anki flashcard and will be automatically
    parsed by Anki in tabular format. Three narrow tables (present and future, the two
    pasts, the imperatives) with fixed column widths, so a phone screen shows every column
    without scrolling sideways (Andoni, 2026-12-20: the five-column table ran off the
    iPhone screen). The imperative table is left out when the verb has no imperative in use.
    """
    logger.debug('Formatting conjugation dictionary to HTML')

    attrs = Attribute()
    for k, v in conj.items():
        setattr(attrs, k, v)

    conj = attrs
    del attrs

    with open(join(dirname(__file__), 'templates', 'verb_flashcard_template.html'), 'r') as f:
        html_template = f.read()
        html_template = html_template.format(**locals())

    if not has_imperative(vars(conj)):
        # the imperative table is the template's last one
        last = html_template.rindex('<table')
        html_template = html_template[:html_template.rindex('</table>', 0, last) + len('</table>')]

    logger.debug('Created conjugation HTML')
    return html_template


# Cooljugator's example usages are TV-subtitle lines, and even the clean ones are often
# mistranslated (συνάδελφος as "fellow resident", ησύχασε as "sit up"). Cards get none by
# default; the knowledge base's flashcard importer writes three per card and checks each
# translation. Pass --num-examples to include the filtered corpus lines anyway.
DEFAULT_NUM_EXAMPLES = 0
EXAMPLE_MAX_CHARS = 120
_LATIN_RE = re.compile(r'[A-Za-z]')
_OCR_I_RE = re.compile(r"\bl(f|t|s|'m|'ll|'d|n)?\b")
_GREEK_RE = re.compile(r'[\u0370-\u03ff\u1f00-\u1fff]')


def bold_forms(text: str, forms) -> str:
    """Bolds the first whole-word occurrence of each conjugated form in `text`, longest form
    first. A form only matches a whole word: συμπαραστάθηκε never matches inside
    συμπαραστάθηκες, so the bold never stops short of the word's ending (cards made before
    3be39ac, 2025-02-22, used str.replace in set order and got <b>συμπαραστάθηκε</b>ς)."""
    for form in sorted({f.strip() for f in forms if f and f.strip() not in ('—', '-')}, key=lambda x: (-len(x), x)):
        m = re.search(rf'(?<!\w){re.escape(form)}(?!\w)', text)
        if m and not _inside_bold(text, m.start()):
            text = text[:m.start()] + f'<b>{form}</b>' + text[m.end():]
    return text


def _inside_bold(text: str, pos: int) -> bool:
    return text.rfind('<b>', 0, pos) > text.rfind('</b>', 0, pos)


def partial_bold(html: str) -> bool:
    """True when a <b>…</b> starts or ends inside a word: a letter right before <b> or
    right after </b>, as in <b>συμπαραστάθηκε</b>ς."""
    return bool(re.search(r'\w<b>|</b>\w', html))


def usable_example(greek: str, english: str) -> bool:
    """Cooljugator's example usages are TV-subtitle lines. Many are not card material:
    fragments with "...", run-on lines of several sentences, OCR'd Latin letters inside
    the Greek ("gIasses") and long speeches whose English is a loose subtitle rather than
    a translation. Keep only short single sentences. Their English is still a subtitle
    and unverified: the knowledge base's importer passes --num-examples 0 and writes and
    checks its own (knowledge-base, Greek flashcard examples)."""
    g, e = greek.strip(), english.strip()
    if not g or not e or not _GREEK_RE.search(g) or _LATIN_RE.search(g):
        return False
    if re.search(r'[Α-Ω]{2,}', g) and not re.search(r'[α-ω]', g):
        return False
    if re.search(r'\b[Α-ΩΆ-Ώ]{2,}\b', g) and g.upper() != g:
        return False
    if '...' in g + e or '…' in g + e or len(g) > EXAMPLE_MAX_CHARS or len(e) > EXAMPLE_MAX_CHARS:
        return False
    # a whole sentence, not a line cut mid-clause; no subtitle OCR ("lf you want")
    if not re.search(r'[.!?;]$', g) or not re.search(r'[.!?]$', e) or _OCR_I_RE.search(e):
        return False
    # one sentence: no sentence end before the last character
    return not re.search(r'[.!?;]\s+\S', g) and not re.search(r'[.!?]\s+\S', e)


def format_example_usages(conj: dict, example_usages: dict, num_examples: int, logger: logging.Logger) -> str:
    """
    Extract example usages from the conjugation and format them for
    an Anki flashcard. The input is a dictionary with key:value pairs
    of Greek:English for each example usage. Only usable_example() pairs are kept.
    """
    clean_usage = lambda x: x.replace('#', '').strip().strip('-').strip().strip('"').strip()
    example_usages = {clean_usage(g): clean_usage(e) for g, e in example_usages.items()
                      if usable_example(clean_usage(g), clean_usage(e))}
    if len(example_usages):
        logger.debug(f'Formatting {len(example_usages)} example usages as HTML')
        template = '{greek}<br><em>{english}</em>'

        usages = []
        for i, (greek, english) in enumerate(example_usages.items()):
            logger.debug(f'Example usage {i}', arrow='black')

            if i == num_examples: break

            logger.debug(f'Greek "{greek}"', arrow='black', indent=1)
            greek = clean_usage(greek)
            logger.debug(f'Greek (cleaned) "{greek}"', arrow='black', indent=1)
            logger.debug(f'English "{english}"', arrow='black', indent=1)
            english = clean_usage(english)
            logger.debug(f'English (cleaned) "{english}"', arrow='black', indent=1)
            usage = template.format(greek=greek, english=english)
            logger.debug(f'Sample usage "{usage}"', indent=1)

            usage = bold_forms(usage, conj.values())
            if partial_bold(usage):
                logger.debug(f'Skipping usage with a partly bolded word "{usage}"', indent=1)
                continue

            usages.append(usage)

        usages_str = '<br><br>'.join(usages)
        logger.debug('Created example usages HTML')
        return usages_str
    else:
        logger.debug('No example usages found')
        return ''

def scrape_glosbe_translation(word: str) -> list:
    """
    Scrape glosbe.com for English translations of a Greek word. Returns a list
    of translation strings (empty list if none found).

    NOTE: requests/bs4/urllib.parse are imported at module top (not inside this
    function) because greek_utils.helpers.logger_setup() installs a global
    ExtendedLogger class; importing urllib3 after that makes its internal
    log.debug() calls crash inside _build_message().
    """
    url = f'https://glosbe.com/el/en/{urllib.parse.quote(word)}'
    resp = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
    if resp.status_code != 200:
        return []
    soup = BeautifulSoup(resp.content, 'html.parser')

    # Verified page structure (2026-09-23): the ranked translations are the text
    # of <h3> tags that appear between the <h2>Greek-English dictionary</h2>
    # heading and the NEXT <h2> tag. Other h3/h2 sections on the page (example
    # sentences, phrases, automatic translations) are not translations and must
    # be excluded by only collecting h3 tags in that specific window.
    headings = soup.find_all(['h2', 'h3'])
    translations = []
    in_section = False
    for tag in headings:
        if tag.name == 'h2':
            if in_section:
                break  # left the Greek-English dictionary section
            if tag.get_text(strip=True) == 'Greek-English dictionary':
                in_section = True
        elif tag.name == 'h3' and in_section:
            text = tag.get_text(strip=True)
            if text:
                translations.append(text)
    return translations


@click.option('--verb', type=str, required=True,
              help='Verb to prepare flashcard for.')
@click.option('--conjugations-json', type=str, default=join(dirname(dirname(__file__)), 'verb_conjugations.json'),
              help='Path to conjugations JSON file.')
@click.option('--num-examples', type=int, default=DEFAULT_NUM_EXAMPLES, show_default=True,
              help='Corpus example usages to include (default none). They are TV-subtitle lines '
                   'whose English is often a loose or wrong translation.')
@click.option('--stdout', is_flag=True, default=False,
              help='Print the flashcard to stdout instead of copying it to the clipboard.')
@click.option('--debug', is_flag=True, default=False,
              help='Enable verbose debug logging.')

@click.command()
def verb_flashcard(verb: str, conjugations_json: str, num_examples: int, stdout: bool, debug: bool) -> None:
    """
    Build Anki flashcard for a given verb.
    """
    logging_level = logging.DEBUG if debug else logging.ERROR
    logger = logger_setup(name='verb_flashcard', level=logging_level)
    logger.debug(f"Creating Anki flashcard for '{verb}'")

    with open(conjugations_json, 'r') as f:
        logger.debug(f'Loading verb conjugations at "{conjugations_json}"')
        verb_conjugations = json.load(f)

    verb = verb_key(verb)
    conjugation = verb_conjugations[verb]['conjugation'] if verb in verb_conjugations else None
    failures = conjugation_failures(conjugation) + malformed_cells(conjugation) if conjugation is not None else []
    if failures:
        # greek-utils#19: the scraped table has cells that fail the paradigm checks and the
        # repair had no source for them, or cells that are not written Greek
        # (αντιτιθεμάόμουν). Refuse rather than put a wrong form on a card; callers (the KB
        # importer) fall back to another table.
        reasons = '; '.join(f'{tense} {i + 1}: {why}' for tense, i, why in failures[:3])
        raise click.ClickException(f"'{verb}' has a conjugation table that fails paradigm checks ({reasons})")
    if verb in verb_conjugations:
        conjugation_table_str = conjugation_to_html(
            conj=verb_conjugations[verb]['conjugation'],
            logger=logger,
        )
        example_usage_str = format_example_usages(
            conj=verb_conjugations[verb]['conjugation'],
            example_usages=verb_conjugations[verb]['example_usages'],
            num_examples=num_examples,
            logger=logger,
        )

        logger.debug('Assembling flashcard')

        verb_flashcard_str = verb
        verb_flashcard_str += '<br><br>'
        verb_flashcard_str+= conjugation_table_str

        if len(example_usage_str) > 0:
            verb_flashcard_str += '<br>'
            verb_flashcard_str += example_usage_str

        if stdout:
            print(verb_flashcard_str)
        else:
            pyperclip.copy(verb_flashcard_str)
            print('Flashcard copied to clipboard!')
        logger.debug('Flashcard assembled')
    else:
        try:
            translations = scrape_glosbe_translation(verb)
        except requests.RequestException as exc:
            raise click.ClickException(
                f"'{verb}' is not in the conjugations JSON, and Glosbe could not be reached") from exc
        if translations:
            # stderr: with --stdout, stdout is the card and nothing else
            click.echo(f"'{verb}' not found in conjugations JSON -- used Glosbe translations instead.", err=True)
            glosbe_flashcard_str = f'{verb}<br><br>' + ', '.join(translations[:5])
            if stdout:
                print(glosbe_flashcard_str)
            else:
                pyperclip.copy(glosbe_flashcard_str)
                print('Flashcard copied to clipboard!')
        else:
            print(f"No such verb found '{verb}'!")
