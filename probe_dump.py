"""TEMPORARY: write the token list to the log so it can be saved in the project."""
import json
import phase165_importer as core
import tokens

def run():
    tokens._catalogue.clear()
    found = tokens.catalogue(core)
    markers = [tokens._lookup(core, f'DZ-TBP02/AR{i:02d}EN') for i in range(1, 48)]
    for kind, cards in (('T', found), ('M', [m for m in markers if m])):
        for c in cards:
            keep = {k: c.get(k) for k in ('card_number', 'card_name', 'picture', 'text')}
            print('TOKENDUMP', kind, json.dumps(keep, ensure_ascii=True), flush=True)
    print('TOKENDUMP end', len(found), sum(1 for m in markers if m), len(tokens._errors), flush=True)
