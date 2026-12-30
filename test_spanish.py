import unittest
from unittest.mock import patch

import main


def stats(rows):
    return [{'id': 'explicit', 'entries': [{'id': i, 'text': t} for i, t in rows]}]


ES = stats([('explicit.a', '+#% a la resistencia al hielo'), ('explicit.b', '+# a la [Accuracy|precisión]'),
            ('explicit.c', 'Agrega de # a # de daño físico a los ataques'),
            ('explicit.d', 'Evasión y escudo de energía aumentados un #%')])
EN = stats([('explicit.a', '+#% to Cold Resistance'), ('explicit.b', '+# to Accuracy Rating'),
            ('explicit.c', 'Adds # to # Physical Damage to Attacks'),
            ('explicit.d', '#% increased Evasion and Energy Shield')])


def items(ring):
    return [{'id': 'accessory', 'entries': [{'type': ring}]}]


def fake_request(url, body=None, ttl=300):
    es = url.startswith(main.spanish.ES_TRADE)
    if url.endswith('data/stats'):
        return {'result': ES if es else EN}
    return {'result': items('Anillo inconcluso' if es else 'Unfinished Ring')}


RING = """Clase de objeto: Anillos
Rareza: Raro
Sujeción de tormenta
Anillo inconcluso
--------
Requiere: Nivel 56
--------
Nivel de objeto: 80
--------
+428 a la precisión
+36% a la resistencia al hielo
Agrega de 11 a 18 de daño físico a los ataques
--------
Corrupto"""


class SpanishTests(unittest.TestCase):
    def setUp(self):
        main._last_translation.clear()

    @patch('main.save_last_item')
    @patch('main.request', fake_request)
    def test_translates_once_and_saves_only_failures(self, save):
        with patch('main.spanish.translate', wraps=main.spanish.translate) as translate:
            main.parse(RING)
            main.parse(RING)
        self.assertEqual(translate.call_count, 1)
        save.assert_not_called()
        main.translate_item(RING.replace('a la precisión', 'a algo desconocido'))
        self.assertIn('algo desconocido', save.call_args[0][0])

    @patch('main.save_last_item')
    @patch('main.request', fake_request)
    def test_rare_ring(self, _):
        item = main.parse(RING)
        self.assertEqual((item['rarity'], item['base'], item['ilvl']), ('Rare', 'Unfinished Ring', 80))
        self.assertTrue(item['corrupted'])
        self.assertEqual({m['id']: m['roll'] for m in item['mods']},
                         {'explicit.a': 36, 'explicit.b': 428, 'explicit.c': 14.5})

    @patch('main.save_last_item')
    @patch('main.request', fake_request)
    def test_unknown_base_searches_by_category(self, _):
        item = main.parse(RING.replace('Anillo inconcluso', 'Anillo raruno'))
        self.assertTrue(item['base_unknown'])
        self.assertEqual(item['category'], 'accessory.ring')

    def test_properties(self):
        raw = 'Rareza: Raro\nA\nB\n--------\nCalidad (mods. de vida): +20%\nEvasión: 449\nEscudo de energía: 137'
        out, _ = main.spanish.translate(raw, {}, {}, {}, {})
        self.assertEqual(main.parse_properties(out), {'quality': 20, 'ev': 449, 'es': 137})

    @patch('main.save_last_item')
    @patch('main.request', fake_request)
    def test_unique_without_base(self, _):
        raw = ('Clase de objeto: Espadas a dos manos\nRareza: Único\nAgnar\n'
               'Espada larga vampírica perfeccionada con runas\n--------\nCorrupto')
        item = main.parse(raw)
        self.assertEqual((item['name'], item['category'], item['base_unknown']),
                         ('Agnar', 'weapon.twosword', True))

    def test_ranges_and_fixed_value(self):
        table = main.spanish.stat_table(
            stats([('explicit.e', 'Penetran el #% de la resistencia'), ('explicit.f', 'Recupera vida')]),
            stats([('explicit.e', 'Penetrate #% Resistance'), ('explicit.f', 'Recovers Life')]))
        self.assertEqual(main.spanish.translate_mod('Penetran el 60(50)% de la resistencia', table),
                         'Penetrate 60% Resistance')
        self.assertEqual(main.spanish.translate_mod('Recupera vida — Valor fijo', table), 'Recovers Life')

    @patch('main.save_last_item')
    @patch('main.request', fake_request)
    def test_waystone(self, _):
        raw = ('Clase de objeto: Piedras guía\nRareza: Raro\nElección manchada\nPiedra guía (grado 15)\n'
               '--------\nRareza de objetos: +53%')
        item = main.parse(raw)
        self.assertEqual((item['base'], item['category']), ('Waystone (Tier 15)', 'map.waystone'))

    def test_spanish_is_accepted(self):
        self.assertTrue(main.valid(RING))


if __name__ == '__main__':
    unittest.main()
