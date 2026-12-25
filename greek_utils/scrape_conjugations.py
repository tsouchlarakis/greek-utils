# -*- coding: utf-8 -*-


import click

import _pickle as cPickle
import json
import os
import random
import requests
import time
import unicodedata
from bs4 import BeautifulSoup
from os import listdir, makedirs
from os.path import basename, dirname, expanduser, isdir, join, splitext
from send2trash import send2trash
from tqdm import tqdm

base_url = 'https://cooljugator.com/gr'
verb_list_fpath = join(dirname(dirname(__file__)), 'data', 'verb_list.txt')
# One .pkl per scraped verb. Removed when a scrape completes, so whatever is in it at the
# start is the work of a run that was cut short, and the next run picks up from there.
tmp_verb_data_dpath = join(dirname(__file__), '.tmp_verb_data')

TIMEOUT_SECONDS = 30
ATTEMPTS = 3
RETRY_WAIT_SECONDS = 5
# This many verbs failing in a row means the site or the network is down, not the page.
MAX_FAILURES_IN_A_ROW = 5


def fetch_page(url: str) -> BeautifulSoup:
    """
    Fetch and parse a page, trying again after a dropped connection or a server error.
    Raises requests.RequestException when it cannot be fetched: an error page has none of
    the verb's cells, and read as one it would be saved as a verb with no forms.
    """
    for attempt in range(1, ATTEMPTS + 1):
        try:
            page = requests.get(url, timeout=TIMEOUT_SECONDS)
            page.raise_for_status()
            return BeautifulSoup(page.content, 'html.parser')
        except requests.RequestException as exc:
            if attempt == ATTEMPTS or _status(exc) == 404:
                raise
            time.sleep(RETRY_WAIT_SECONDS * attempt)


def _status(exc: requests.RequestException) -> int | None:
    return exc.response.status_code if exc.response is not None else None


def get_element_by_selector(soup: BeautifulSoup, selector: str, attr_name: str=None) -> list:
    """
    Extract HTML text by CSS selector from a parsed page. Optionally extract an attribute
    specified by `attr_name` from the element selected via `selector`.
    """
    if attr_name:
        return [soup.select(selector)[i].attrs[attr_name] for i in range(len(soup.select(selector)))]

    elem = [soup.select(selector)[i].text for i in range(len(soup.select(selector)))]
    return elem


def get_conjugation(soup: BeautifulSoup, verb: str) -> dict:
    """
    Get the Greek conjugation of a given verb from its page.
    """
    selectors = {
        'present_simple_1sg': '#infinitive0 .meta-form',
        'present_simple_2sg': '#present2 .meta-form',
        'present_simple_3sg': '#present3 .meta-form',
        'present_simple_1pl': '#present4 .meta-form',
        'present_simple_2pl': '#present5 .meta-form',
        'present_simple_3pl': '#present6 .meta-form',
        'future_simple_1sg': '#future1 .meta-form',
        'future_simple_2sg': '#future2 .meta-form',
        'future_simple_3sg': '#future3 .meta-form',
        'future_simple_1pl': '#future4 .meta-form',
        'future_simple_2pl': '#future5 .meta-form',
        'future_simple_3pl': '#future6 .meta-form',
        'past_aorist_1sg': '#pastperfect1 .meta-form',
        'past_aorist_2sg': '#pastperfect2 .meta-form',
        'past_aorist_3sg': '#pastperfect3 .meta-form',
        'past_aorist_1pl': '#pastperfect4 .meta-form',
        'past_aorist_2pl': '#pastperfect5 .meta-form',
        'past_aorist_3pl': '#pastperfect6 .meta-form',
        'past_imperfect_1sg': '#pastimperfect1 .meta-form',
        'past_imperfect_2sg': '#pastimperfect2 .meta-form',
        'past_imperfect_3sg': '#pastimperfect3 .meta-form',
        'past_imperfect_1pl': '#pastimperfect4 .meta-form',
        'past_imperfect_2pl': '#pastimperfect5 .meta-form',
        'past_imperfect_3pl': '#pastimperfect6 .meta-form',
        'imperative_imperfect_mood_2sg': '#commandimperfect2 .meta-form',
        'imperative_imperfect_mood_2pl': '#commandimperfect4 .meta-form',
        'imperative_perfect_mood_2sg': '#commandperfect2 .meta-form',
        'imperative_perfect_mood_2pl': '#commandperfect4 .meta-form',
    }

    conjugations = {}

    for tense, conjugation_selector in selectors.items():
        conjugation_greek = get_element_by_selector(soup, conjugation_selector)
        if len(conjugation_greek) == 1:
            # Conjugation found
            conjugation_greek = conjugation_greek[0]
        elif len(conjugation_greek) == 0:
            # Conjugation not found
            conjugation_greek = ''
        else:
            # Multiple conjugations found - disallowed
            raise Exception(f"Multiple conjugations (ambiguous) found for verb {verb} in tense {tense}")

        conjugations[tense] = conjugation_greek

    return conjugations


def get_example_usages(soup: BeautifulSoup) -> dict:
    """
    Extract example usages of the verb from its page, if any.
    """
    examples_lst = get_element_by_selector(soup, '#example-sentences td')

    if len(examples_lst):
        i = iter(examples_lst)
        examples_dct = dict(zip(i, i))
        return examples_dct
    else:
        return {}


def _saved_verb(pkl_fpath: str) -> str:
    """
    The verb a .pkl holds. NFC, because some Mac volumes give file names back decomposed.
    """
    return unicodedata.normalize('NFC', splitext(basename(pkl_fpath))[0])


@click.option('--json-output-fpath', type=str, default=join(expanduser('~'), 'Desktop', 'verb_conjugations.json'),
              help='Desired path to output JSON file.')

@click.command()
def scrape_conjugations(json_output_fpath: str) -> None:
    """
    Scrape Cooljugator site for all Modern Greek verb conjugations.
    """
    json_output_fpath = expanduser(json_output_fpath)
    assert splitext(json_output_fpath)[1] == '.json', 'Output file must be a JSON file.'

    # Get universe of verbs to scrape
    with open(verb_list_fpath, 'r', encoding='utf-8') as f:
        full_verb_list = f.read().splitlines()

    makedirs(tmp_verb_data_dpath, exist_ok=True)

    # Skip the verbs an earlier, interrupted run already saved, and shuffle the rest
    already_done = {_saved_verb(f) for f in listdir(tmp_verb_data_dpath) if f.endswith('.pkl')}
    scrape_verb_list = [x for x in dict.fromkeys(full_verb_list) if x not in already_done]
    if already_done:
        print(f'Resuming an interrupted scrape: {len(already_done)} verbs already saved in {tmp_verb_data_dpath}')
    random.shuffle(scrape_verb_list)

    # Initialize progress bar
    pbar = tqdm(scrape_verb_list)

    # Scrape each verb and dump each to a temporary .pkl file
    failed, not_found, failures_in_a_row = [], [], 0
    for verb in pbar:
        pbar.set_description(verb)
        try:
            soup = fetch_page('/'.join([base_url, verb]))
        except requests.RequestException as exc:
            if _status(exc) == 404:
                not_found.append(verb)
                continue
            failed.append(verb)
            failures_in_a_row += 1
            if failures_in_a_row == MAX_FAILURES_IN_A_ROW:
                raise click.ClickException(
                    f'Stopped after {MAX_FAILURES_IN_A_ROW} failures in a row ({exc}). '
                    'What was scraped is saved; run the command again to go on.')
            continue
        failures_in_a_row = 0

        verb_data = {}
        verb_data['conjugation'] = get_conjugation(soup, verb)
        verb_data['example_usages'] = get_example_usages(soup)

        # Written under another name first, so an interruption never leaves half a .pkl
        save_fpath = join(tmp_verb_data_dpath, verb + '.pkl')
        with open(save_fpath + '.part', 'wb') as f:
            cPickle.dump(verb_data, f)
        os.replace(save_fpath + '.part', save_fpath)

    if not_found:
        print(f'Not on the site, left out: {", ".join(sorted(not_found))}')
    if failed:
        raise click.ClickException(
            f'{len(failed)} verbs could not be fetched ({", ".join(sorted(failed)[:5])}{", ..." if len(failed) > 5 else ""}). '
            'The others are saved; run the command again to fetch only these.')

    # Load all temporary .pkl files and consolidate all verb data into a single JSON dictionary
    scraped_verb_fpaths = sorted([join(tmp_verb_data_dpath, f) for f in listdir(tmp_verb_data_dpath) if f.endswith('.pkl')])
    all_verb_data = {}
    for verb_fpath in tqdm(scraped_verb_fpaths):
        verb_name = _saved_verb(verb_fpath)
        with open(verb_fpath, 'rb') as f:
            all_verb_data[verb_name] = cPickle.load(f)

    # Save dictionary `all_verb_data` to disk as JSON`
    with open(json_output_fpath, 'w', encoding='utf-8') as f:
        json.dump(all_verb_data, f, ensure_ascii=False)
        print(f'Verb conjugations outputted to: {json_output_fpath}')

    # Remove temporary directory
    if isdir(tmp_verb_data_dpath):
        send2trash(tmp_verb_data_dpath)
