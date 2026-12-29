"""Translate a Spanish PoE2 clipboard item into the English text main.parse() understands.

Modifier lines are matched against the Spanish trade stat list and rewritten with the
English template that has the same stat id, so the rest of the plugin is unchanged.
"""
import re
import unicodedata

ES_TRADE = 'https://es.pathofexile.com/api/trade2/'


def fold(text):
    text = unicodedata.normalize('NFKD', text)
    return re.sub(r'\s+', ' ', ''.join(c for c in text if not unicodedata.combining(c))).strip().lower()


def is_spanish(raw):
    return bool(re.match(r'^(?:[^\n:]+: [^\n]+\r?\n)?Rareza: ', raw))


RARITY = {'normal': 'Normal', 'magico': 'Magic', 'raro': 'Rare', 'unico': 'Unique',
          'objeto monetario': 'Currency', 'moneda': 'Currency', 'gema': 'Gem'}

# Folded prefixes, singular or plural, because the exact wording of the copied text varies.
CLASSES = [
    (r'anillos?', 'Rings'), (r'amuletos?', 'Amulets'), (r'cinturon(es)?', 'Belts'),
    (r'armaduras?( corporal(es)?)?', 'Body Armours'), (r'botas', 'Boots'), (r'guantes', 'Gloves'),
    (r'cascos?', 'Helmets'), (r'escudos?', 'Shields'), (r'rodelas?|broquel(es)?', 'Bucklers'),
    (r'focos?', 'Foci'), (r'carcaj(es)?|aljabas?', 'Quivers'), (r'arcos?', 'Bows'),
    (r'ballestas?', 'Crossbows'), (r'varitas?', 'Wands'), (r'(bastones|baston) de combate', 'Quarterstaves'),
    (r'baston(es)?', 'Staves'), (r'cetros?', 'Sceptres'),
    (r'mazas? (a|de) una mano', 'One Hand Maces'), (r'mazas? (a|de) dos manos', 'Two Hand Maces'),
    (r'espadas? (a|de) una mano', 'One Hand Swords'), (r'espadas? (a|de) dos manos', 'Two Hand Swords'),
    (r'hachas? (a|de) una mano', 'One Hand Axes'), (r'hachas? (a|de) dos manos', 'Two Hand Axes'),
    (r'garras?', 'Claws'), (r'dagas?', 'Daggers'), (r'mangual(es)?', 'Flails'), (r'lanzas?', 'Spears'),
    (r'joyas?', 'Jewels'), (r'piedras? (guia|de ruta)', 'Waystones'), (r'tablillas?|tabletas?', 'Tablets'),
    (r'talisman(es)?|dijes?', 'Charms'),
]

# Header and property keys (folded) -> English key.
KEYS = {
    'nivel de objeto': 'Item Level', 'calidad': 'Quality', 'evasion': 'Evasion Rating',
    'indice de evasion': 'Evasion Rating', 'armadura': 'Armour', 'escudo de energia': 'Energy Shield',
    'espiritu': 'Spirit', 'dano fisico': 'Physical Damage', 'dano elemental': 'Elemental Damage',
    'dano de fuego': 'Elemental Damage', 'dano de hielo': 'Elemental Damage',
    'dano de rayo': 'Elemental Damage', 'dano de caos': 'Chaos Damage',
    'ataques por segundo': 'Attacks per Second', 'probabilidad de impacto critico': 'Critical Hit Chance',
    'engarces': 'Sockets', 'requiere': 'Requires', 'requisitos': 'Requirements',
    'otorga la habilidad': 'Grants Skill', 'nivel': 'Level', 'cantidad de acumulaciones': 'Stack Size',
}

FLAGS = {'corrupto': 'Corrupted', 'sin identificar': 'Unidentified', 'duplicado': 'Mirrored',
         'santificado': 'Sanctified'}

TAGS = {'implicito': 'implicit', 'implicit': 'implicit', 'encantamiento': 'enchant', 'enchant': 'enchant',
        'runa': 'rune', 'rune': 'rune', 'fracturado': 'fractured', 'fractured': 'fractured',
        'profanado': 'desecrated', 'desecrated': 'desecrated', 'fabricado': 'crafted',
        'crafted': 'crafted', 'aumentado': 'augmented', 'augmented': 'augmented'}

AFFIXES = [('prefij', 'Prefix'), ('sufij', 'Suffix'), ('implicit', 'Implicit'),
           ('encantamiento', 'Enchant'), ('runa', 'Rune'), ('fractur', 'Fractured'),
           ('profanad', 'Desecrated')]

NUMBER = re.compile(r'\d+(?:\.\d+)?')
# Advanced descriptions append the roll range, e.g. 3(2-4) or 60(50).
RANGE = re.compile(r'(?<=\d)\([-+]?[\d.]+(?:[-–—][-+]?[\d.]+)?\)|\([-+]?[\d.]+[-–—][-+]?[\d.]+\)')
FIXED = re.compile(r'\s*[-–—]+\s*(?:Valor fijo|Unscalable Value)\s*$', re.I)


def item_class(value):
    value = fold(value)
    for pattern, english in CLASSES:
        if re.fullmatch(pattern, value):
            return english
    return value


def clean_markup(text):
    return re.sub(r'\[(?:[^\]|]*\|)?([^\]|]*)\]', r'\1', text)


def template(text):
    text = RANGE.sub('', clean_markup(text))
    return fold(NUMBER.sub('#', text)).replace('+#', '#')


def stat_entries(groups):
    for group in groups:
        if isinstance(group, dict):
            for e in group.get('entries', []):
                if isinstance(e, dict) and e.get('id') and e.get('text') and 'option' not in e:
                    yield group.get('id'), e['id'], e['text']


def stat_table(spanish, english):
    """{kind: {spanish template: english template}}"""
    by_id = {ident: clean_markup(text) for _, ident, text in stat_entries(english)}
    table = {}
    for kind, ident, text in stat_entries(spanish):
        if ident in by_id:
            bucket = table.setdefault(kind, {})
            key = template(text)
            if key not in bucket or '(Local)' in bucket[key]:
                bucket[key] = by_id[ident]
    return table


def translate_mod(line, table):
    """Return the English line, or None when the Spanish wording is unknown."""
    tags = []

    def take(match):
        tag = TAGS.get(fold(match[1]))
        if tag:
            tags.append(tag)
            return ''
        return match[0]

    body = re.sub(r'\s*\(([^()\d]+)\)', take, FIXED.sub('', line)).strip()
    key = template(body)
    first = next((t for t in tags if t in table), 'explicit')
    order = [first, 'explicit'] + [k for k in table if k not in (first, 'explicit')]
    english = next((table[k][key] for k in order if key in table.get(k, {})), None)
    if english is None:
        return None
    numbers = iter(NUMBER.findall(RANGE.sub('', body)))
    out = re.sub(r'#', lambda _: next(numbers, '#'), english)
    if re.match(r'\s*\+', body) and out[:1].isdigit():
        out = '+' + out
    return out + ''.join(f' ({t})' for t in tags)


def advanced_header(line):
    folded = fold(line)
    affix = next((en for es, en in AFFIXES if es in folded), '')
    tier = re.search(r'\((?:grado|nivel|tier):? *(\d+)\)', folded)
    return '{ ' + affix + (f' (Tier: {tier[1]})' if tier else '') + ' }'


def aligned(spanish, english):
    """Pair entries of the two item catalogues; only groups of equal length are trusted."""
    groups = {g.get('id'): g.get('entries', []) for g in english if isinstance(g, dict)}
    for g in spanish:
        other = groups.get(g.get('id'), []) if isinstance(g, dict) else []
        if other and len(other) == len(g.get('entries', [])):
            yield from zip(g['entries'], other)


def names(spanish_items, english_items):
    """({spanish base: english base}, {spanish unique name: english name})"""
    bases, uniques = {}, {}
    for es, en in aligned(spanish_items, english_items):
        if es.get('type') and en.get('type'):
            bases[fold(es['type'])] = en['type']
        if es.get('name') and en.get('name'):
            uniques[fold(es['name'])] = en['name']
    return bases, uniques


def find_base(line, bases):
    value = fold(line)
    waystone = re.search(r'piedra (?:guia|de ruta) \((?:grado|nivel) (\d+)\)', value)
    if waystone:
        return f'Waystone (Tier {waystone[1]})'
    if value in bases:
        return bases[value]
    # Magic items carry affixes around the base name: take the longest base inside the line.
    inside = [k for k in bases if re.search(r'(?<!\w)' + re.escape(k) + r'(?!\w)', value)]
    return bases[max(inside, key=len)] if inside else None


def translate(raw, table, bases, uniques, currencies):
    """Return (english_raw, info). info['base_known'] is False when the base has no English name."""
    parts = re.split(r'\n-{5,}\n', raw.replace('\r', '').strip())
    header = [l.strip() for l in parts[0].splitlines()]
    at = next(i for i, l in enumerate(header) if l.startswith('Rareza: '))
    rarity = RARITY.get(fold(header[at][8:]), 'Currency')
    out = []
    cls = ''
    if at:
        cls = item_class(header[0].split(':', 1)[1])
        out.append('Item Class: ' + cls)
    out.append('Rarity: ' + rarity)
    title = header[at + 1:]
    info = dict(base_known=True, original_names=title)
    if rarity == 'Currency' and title:
        out.append(currencies.get(fold(title[-1]), title[-1]))
    elif title:
        base = find_base(title[-1], bases)
        info['base_known'] = base is not None
        if len(title) > 1:
            name = title[0]
            if rarity == 'Unique':
                # Many unique names (Agnar) are the same in both languages.
                english = {fold(v): v for v in uniques.values()}
                found = uniques.get(fold(name)) or english.get(fold(name))
                info['name_known'] = found is not None or not info['base_known']
                name = found or name
            out.append(name)
        out.append(base or title[-1])
    sections = ['\n'.join(out)]
    for section in parts[1:]:
        lines = []
        for line in (l.strip() for l in section.splitlines()):
            key, sep, value = line.partition(':')
            quality = re.match(r'calidad( \(.*\))?$', fold(key))
            if fold(line) in FLAGS:
                lines.append(FLAGS[fold(line)])
            elif line.startswith('{'):
                lines.append(advanced_header(line))
            elif sep and (quality or fold(key) in KEYS):
                english = 'Quality' if quality else KEYS[fold(key)]
                value = re.sub(r'\((?:aumentado)\)', '(augmented)', value)
                lines.append(f'{english}:{value}')
            else:
                lines.append(translate_mod(line, table) or line)
        sections.append('\n'.join(lines))
    return '\n--------\n'.join(sections), info
