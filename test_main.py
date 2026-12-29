import unittest
from unittest.mock import patch
import main

class Tests(unittest.TestCase):
    def test_non_item(self):
        with self.assertRaises(ValueError):
            main.parse('private text')

    def test_unique(self):
        item=main.parse('Item Class: Amulets\r\nRarity: Unique\r\nAstramentis\r\nStellar Amulet\r\n--------\r\nQuality: +20%')
        self.assertEqual(item['base'],'Stellar Amulet')

    @patch('main.request')
    def test_rare(self,req):
        req.return_value={'result':[{'id':'explicit','entries':[{'id':'life','text':'# to maximum Life'}]}]}
        item=main.parse('Rarity: Rare\nGrim Knot\nGold Ring\n--------\n+98 to maximum Life\n+40 to maximum Life (implicit)')
        self.assertEqual([m['min'] for m in item['mods']],[78])

    @patch('main.request')
    def test_grouped(self,req):
        req.side_effect=[{'result':[{'realm':'poe2','id':'Standard'}]},
            {'result':['a','b','c'],'id':'test'},
            {'result':[{'listing':{'price':{'amount':v,'currency':k}}} for k,v in [('chaos',1),('chaos',3),('divine',5)]]}]
        rows=main.price(main.parse('Rarity: Normal\nGold Ring'),'Standard',[])['rows']
        self.assertEqual(rows,['2 chaos  ·  1–3  (n=2)','5 divine  ·  5–5  (n=1)'])

    def test_unidentified(self):
        with self.assertRaises(ValueError):
            main.parse('Rarity: Unique\nGold Ring\n--------\nUnidentified')

    @patch('main.request')
    def test_advanced_roll(self,req):
        req.return_value={'result':[{'id':'explicit','entries':[{'id':'life','text':'# to maximum Life'}]}]}
        item=main.parse('Rarity: Rare\nGrim Knot\nGold Ring\n--------\n{ Prefix Modifier }\n+90(85-99) to maximum Life')
        self.assertEqual(item['mods'][0]['min'],72)

class NetworkTests(unittest.TestCase):
    def setUp(self):
        main.cache.clear()
        main.wait_until.clear()
        main.league_state.clear()

    def tearDown(self):
        self.setUp()

    def test_tls_verification(self):
        self.assertTrue(main.tls_context().check_hostname)
        self.assertEqual(main.tls_context().verify_mode, main.ssl.CERT_REQUIRED)

    @patch('main.request')
    def test_no_providers(self,request):
        request.side_effect=ValueError('Leagues · DNS lookup failed.')
        info=main.run('leagues','','',[])
        self.assertIn('Standard',info['leagues'])
        self.assertIn('DNS',info['warning'])
        self.assertIn('Bundled',info['warning'])
        res=main.run('price','Rarity: Normal\nGold Ring','Standard',[])
        self.assertNotIn('rows',res)
        self.assertIn('DNS',res['error'])

    @patch('main.request')
    def test_league_mirror(self,request):
        request.side_effect=[ValueError('Trade unavailable'),
                             {'economyLeagues':[{'name':'New league','indexed':True}]}]
        info=main.run('leagues','','',[])
        self.assertEqual(info['leagues'],['New league'])
        self.assertIn('poe.ninja',info['warning'])

    @patch('main.urlopen')
    @patch('main.subprocess.run')
    def test_tls_fallback(self,run,open_url):
        open_url.side_effect=main.URLError(main.ssl.SSLCertVerificationError('test'))
        run.return_value.returncode=0
        run.return_value.stdout=b'HTTP/2 200\r\ncontent-type: application/json\r\n\r\n{"result":[{"realm":"poe2","id":"A"}]}'
        with patch('main._read_disk_cache', return_value=None), patch('main._write_disk_cache'):
            self.assertEqual(main.leagues(),['A'])
        self.assertNotIn('-k',run.call_args.args[0])

    @patch('main.urlopen')
    @patch('main.subprocess.run')
    def test_429_no_retry(self,run,open_url):
        open_url.side_effect=main.HTTPError(main.TRADE,429,'slow down',{'Retry-After':'45'},None)
        with patch('main._read_disk_cache', return_value=None), patch('main._save_rate_state'):
            with self.assertRaisesRegex(ValueError,'45s'):
                main.request(main.TRADE+'data/leagues')
        self.assertIn('Trade',main.wait_until)
        self.assertNotIn('poe.ninja',main.wait_until)
        run.assert_not_called()

    def test_ggg_rate_limit_headers(self):
        main.rate_windows.clear()
        main.wait_until.clear()
        with patch('main._save_rate_state'):
            main.update_ggg_limits('Search', {
                'X-Rate-Limit-Policy': 'trade-search-request-limit',
                'X-Rate-Limit-Ip': '5:10:60,15:60:120',
                'X-Rate-Limit-Ip-State': '5:10:0,6:60:0',
            })
        self.assertIn('Trade', main.wait_until)
        self.assertGreater(main.wait_until['Trade'], main.time.monotonic() + 5)
        main.rate_windows.clear()
        main.wait_until.clear()

    @patch('main.urlopen')
    def test_non_json(self,open_url):
        response=open_url.return_value.__enter__.return_value
        response.status=200
        response.headers={}
        response.read.return_value=b'<html>Wi-Fi</html>'
        with patch('main._read_disk_cache', return_value=None):
            with self.assertRaisesRegex(ValueError,'Leagues .*Expected JSON'):
                main.request(main.TRADE+'data/leagues')

@patch('main.leagues',return_value=['Standard'])
class AutoTests(unittest.TestCase):
    def setUp(self):
        self.item=dict(name='Grim Knot',base='Gold Ring',rarity='Rare',mods=[
            dict(label='+40% to Fire Resistance',id='fire',roll=40,min=32),
            dict(label='+90 to maximum Life',id='life',roll=90,min=72)])
        self.offer={'result':[{'listing':{'price':{'currency':'chaos','amount':5}}}]}
        self.hit={'result':['1'],'id':'q'}
        self.empty={'result':[]}

    @patch('main.request')
    def test_success_first(self,req,_):
        req.side_effect=[self.hit,self.offer]
        r=main.price(self.item,'Standard',[],auto=True)
        self.assertEqual(r['bounds'],{'fire':32,'life':72})
        self.assertEqual(r['attempts'],1)
        self.assertEqual(req.call_count,2)

    @patch('main.request')
    def test_second_after_unpriced(self,req,_):
        req.side_effect=[self.hit,{'result':[None,{'listing':{}}]},self.hit,self.offer]
        r=main.price(self.item,'Standard',[],auto=True)
        self.assertEqual(r['bounds'],{'life':54})
        self.assertEqual(r['attempts'],2)

    @patch('main.request')
    def test_single_priority(self,req,_):
        req.side_effect=[self.empty,self.hit,self.offer]
        r=main.price(self.item,'Standard',[],auto=True)
        self.assertEqual(r['bounds'],{'life':54})
        self.assertEqual(r['attempts'],2)

    @patch('main.request')
    def test_base_fallback(self,req,_):
        one_mod=dict(name='Grim Knot',base='Gold Ring',rarity='Rare',mods=[
            dict(label='+90 to maximum Life',id='life',roll=90,min=72)])
        req.side_effect=[self.empty,self.hit,self.offer]
        r=main.price(one_mod,'Standard',[],auto=True)
        self.assertEqual(r['match'],'Base only')
        self.assertEqual(r['bounds'],{})
        for call in req.call_args_list[:-1]:
            q=call.args[1]['query']
            self.assertTrue(call.args[0].endswith('/Standard'))
            self.assertEqual(q['type'],'Gold Ring')
            self.assertEqual(q['filters']['type_filters']['filters']['rarity']['option'],'rare')
            self.assertEqual(q['status']['option'],'available')

    @patch('main.request')
    def test_no_matches(self,req,_):
        req.return_value=self.empty
        r=main.price(self.item,'Standard',[],auto=True)
        self.assertNotIn('rows',r)
        self.assertNotIn('fewer filters',r['error'])
        self.assertEqual(req.call_count,2)

    @patch('main.request')
    def test_unique_stays_unique(self,req,_):
        req.side_effect=[self.empty,self.hit,self.offer]
        r=main.run('auto','Rarity: Unique\nAstramentis\nStellar Amulet','Standard',[])
        self.assertIn('Offline possible',r['match'])
        self.assertEqual(req.call_args_list[1].args[1]['query']['name'],'Astramentis')
        self.assertEqual(req.call_args_list[1].args[1]['query']['status']['option'],'any')

    @patch('main.request')
    def test_manual_and_errors(self,req,_):
        req.return_value=self.empty
        main.price(self.item,'Standard',['life'])
        self.assertEqual(req.call_count,1)
        req.reset_mock()
        req.side_effect=ValueError('HTTP 429')
        with self.assertRaisesRegex(ValueError,'429'):
            main.price(self.item,'Standard',[],auto=True)
        self.assertEqual(req.call_count,1)

    def test_deduplicate(self,_):
        self.item['mods']=[dict(label='+1 level',id='level',roll=1,min=1)]
        self.assertEqual(len(list(main.plans(self.item,[],True))),2)

class RuneTests(unittest.TestCase):
    @patch('main.leagues',return_value=['Test'])
    @patch('main.request')
    def test_totals(self,req,_):
        req.return_value={'core':{'primary':'divine','rates':{'exalted':100}},
                          'items':[{'id':'a','name':'Greater Iron Rune'}],
                          'lines':[{'id':'a','primaryValue':.25}]}
        rows=[dict(box=[0,0,.3,.2],name=name,stack=count) for name,count in
              [('Greater Iron Rune',2),('Divine Orb',3),('Unknown reward',1)]]
        result=main.reward_prices(rows,'Test')['entries']
        self.assertEqual([x['price'] for x in result],['50 ex','3 div','N/A'])
        self.assertEqual([x['best'] for x in result],[False,True,False])

    def test_shots(self):
        import tempfile, pathlib
        with tempfile.TemporaryDirectory() as home, patch.dict(main.os.environ,DECKY_USER_HOME=home):
            folder=pathlib.Path(home)/'.local/share/Steam/userdata/1/760/remote/2694490/screenshots'
            folder.mkdir(parents=True)
            shot=folder/'new.jpg'
            shot.write_bytes(b'abc')
            self.assertEqual(main.newest_shot(0)[1],shot)
            self.assertIsNone(main.newest_shot(main.time.time_ns()+1))

class GemTests(unittest.TestCase):
    def test_advanced_gem(self):
        item=main.parse('Item Class: Skill Gems\r\nRarity: Gem\r\nSpark\r\n--------\r\nSpell\r\n'
                        'Level: 20 (Max)\r\nQuality: +20%\r\n--------\r\nRequires: Level 90\r\n'
                        '--------\r\nSockets: G G G G G\r\n--------\r\nCorrupted\r\n')
        self.assertEqual(item['name'],'Spark')
        self.assertEqual(item['details'],['Level 20','20% quality','5 sockets','Corrupted'])
        self.assertEqual(main.gem_filters(item),{
            'type_filters':{'filters':{'quality':{'min':20,'max':20}}},
            'misc_filters':{'filters':{'gem_sockets':{'min':5,'max':5},'gem_level':{'min':20,'max':20},
                                       'corrupted':{'option':'true'}}}})

    def test_support_does_not_use_character_level(self):
        item=main.parse('Rarity: Gem\nZenith I\n--------\nRequirements:\nLevel: 80')
        self.assertIsNone(item['level'])
        self.assertEqual(main.gem_filters(item),{'misc_filters':{'filters':{'corrupted':{'option':'false'}}}})

    def test_uncut(self):
        for name in ('Uncut Skill Gem (Level 20)','Uncut Spirit Gem (Level 12)','Uncut Support Gem'):
            item=main.parse('Rarity: Currency\n'+name)
            self.assertEqual((item['rarity'],item['base'],main.gem_filters(item)),('Gem',name,{}))
        item=main.parse('Rarity: Normal\nUncut Skill Gem\n--------\nLevel: 19')
        self.assertEqual(item['base'],'Uncut Skill Gem (Level 19)')
        with self.assertRaisesRegex(ValueError,'level missing'):
            main.parse('Rarity: Currency\nUncut Skill Gem')

    @patch('main.request')
    def test_catalogue(self,req):
        self.assertEqual(main.stage_for(main.TRADE+'data/items'),'Gem catalogue')
        req.return_value={'result':[{'id':'currency','entries':[{'type':'Divine Orb'}]},
            {'id':'gem','entries':[{'type':'Spark'},{'type':'Spark'},{'type':'Uncut Skill Gem'},
                                   {'type':'Uncut Skill Gem (Level 20)'},{'type':'Arc'}]}]}
        self.assertEqual(main.run('gems','','',[])['gems'],['Arc','Spark','Uncut Skill Gem (Level 20)'])

    @patch('main.leagues',return_value=['Standard'])
    @patch('main.request')
    def test_same_gem_across_fallback(self,req,_):
        req.return_value={'total':0,'result':[]}
        data=main.run('auto','Rarity: Gem\nSpark\n--------\nLevel: 18\nQuality: 0\nSockets: 4','Standard',[])
        self.assertEqual((data['total'],data['sample']),('0',0))
        q1,q2=[call.args[1]['query'] for call in req.call_args_list]
        self.assertEqual((q1['status']['option'],q2['status']['option']),('available','any'))
        self.assertEqual(q1['filters'],q2['filters'])
        self.assertEqual(q1['type'],q2['type'])
        self.assertEqual(q2['filters']['type_filters']['filters']['quality'],{'min':0,'max':0})
        self.assertEqual(q2['filters']['misc_filters']['filters']['gem_sockets'],{'min':4,'max':4})

class QuoteTests(unittest.TestCase):
    @patch('main.leagues',return_value=['Standard'])
    @patch('main.request')
    def test_inexact_and_priced_only(self,req,_):
        req.side_effect=[{'result':[str(i) for i in range(12)],'total':10000,'inexact':True,'id':'q'},
            {'result':[None,{'listing':{}},*({'listing':{'price':{'currency':k,'amount':v}}}
                        for k,v in [('exalted',2),('exalted',4),('divine',1),('exalted',0)])]}]
        item=dict(name='Grim Knot',base='Gold Ring',rarity='Rare',
                  mods=[dict(label='+40% to Fire Resistance',id='fire',roll=40,min=32)])
        result=main.price(item,'Standard',[],True)
        self.assertIn('fetch/0,1,2,3,4,5,6,7,8,9?',req.call_args_list[1].args[0])
        self.assertEqual((result['total'],result['sample']),('10,000+',3))
        self.assertEqual(result['details'],['Min +32% to Fire Resistance'])
        self.assertEqual(result['quotes'],[
            dict(code='ex',name='Exalted',amount='3',low='2',high='4',count=2),
            dict(code='div',name='Divine',amount='1',low='1',high='1',count=1)])

    def test_counts(self):
        self.assertIsNone(main.match_total({}))
        self.assertEqual(main.match_total({'total':40}),'40')
        self.assertEqual(main.match_total({'total':10000}),'10,000')


class OverlayTests(unittest.TestCase):
    @patch('main.request')
    def test_parse_rich_poe2_rare(self, req):
        req.return_value = {'result': [
            {'id': 'implicit', 'entries': [
                {'id': 'imp_rar', 'text': '#% increased Rarity of Items found'}
            ]},
            {'id': 'explicit', 'entries': [
                {'id': 'exp_life', 'text': '# to maximum Life'},
                {'id': 'exp_phys', 'text': 'Adds # to # Physical Damage to Attacks'},
                {'id': 'exp_acc', 'text': '# to Accuracy Rating'},
                {'id': 'exp_ms', 'text': '#% increased Movement Speed'},
            ]},
            {'id': 'rune', 'entries': [
                {'id': 'rune_fire', 'text': '#% to Fire Resistance'}
            ]},
        ]}
        raw = (
            "Item Class: Boots\nRarity: Rare\nStorm Stride\nExpert Greaves\n--------\n"
            "Item Level: 82\n--------\n"
            "{ Implicit Modifier — Rarity }\n12(6-15)% increased Rarity of Items found (implicit)\n--------\n"
            "+12% to Fire Resistance (rune)\n--------\n"
            "{ Prefix Modifier \"Fine\" (Tier: 4) }\n+15(10-20) to Accuracy Rating\n"
            "{ Prefix Modifier \"Flaring\" (Tier: 1) }\nAdds 10(8-12) to 20(18-24) Physical Damage to Attacks\n"
            "{ Prefix Modifier \"Vigorous\" (Tier: 2) }\n+100(90-109) to maximum Life\n"
            "{ Suffix Modifier \"of Speed\" (Tier: 1) }\n35(35-35)% increased Movement Speed\n"
            "--------\nCorrupted\n"
        )
        item = main.parse(raw)
        self.assertEqual(item['category'], 'armour.boots')
        self.assertEqual(item['category_label'], 'Boots')
        self.assertEqual(item['ilvl'], 82)
        self.assertTrue(item['corrupted'])
        by_id = {m['id']: m for m in item['mods']}
        self.assertEqual(by_id['imp_rar']['kind'], 'implicit')
        self.assertEqual(by_id['rune_fire']['kind'], 'rune')
        self.assertEqual(by_id['exp_phys']['roll'], 15)
        self.assertEqual(by_id['exp_phys']['min'], 12)
        self.assertEqual(by_id['exp_ms']['tier'], 1)
        self.assertEqual(by_id['exp_life']['tier'], 2)

    @patch('main.leagues', return_value=['Standard'])
    @patch('main.request')
    def test_auto_picks_top_priority_mods_and_category(self, req, _):
        req.side_effect = [
            {'result': ['1'], 'total': 5, 'id': 'q1'},
            {'result': [{'listing': {'indexed': '2026-12-27T21:55:00Z', 'price': {'currency': 'exalted', 'amount': 25}}}]}
        ]
        item = dict(
            name='Storm Stride', base='Expert Greaves', rarity='Rare',
            category='armour.boots', category_label='Boots', ilvl=82,
            mods=[
                dict(label='+15 to Accuracy Rating', id='acc', roll=15, min=12, kind='explicit'),
                dict(label='15% increased Stun Threshold', id='stun', roll=15, min=12, kind='explicit'),
                dict(label='35% increased Movement Speed', id='ms', roll=35, min=28, kind='explicit'),
                dict(label='+100 to maximum Life', id='life', roll=100, min=80, kind='explicit'),
                dict(label='+40% to Fire Resistance', id='fire', roll=40, min=32, kind='explicit'),
            ],
        )
        res = main.price(item, 'Standard', [], auto=True)
        self.assertEqual(set(res['bounds'].keys()), {'ms', 'life'})
        self.assertEqual(res['scope'], 'Any Boots')
        sent_q = req.call_args_list[0].args[1]['query']
        self.assertNotIn('type', sent_q)
        self.assertEqual(sent_q['filters']['type_filters']['filters']['category'], {'option': 'armour.boots'})
        self.assertEqual(len(res['listings']), 1)
        self.assertEqual(res['listings'][0]['amount'], '25')

    @patch('main.leagues', return_value=['Standard'])
    @patch('main.request')
    def test_manual_rich_options(self, req, _):
        req.side_effect = [
            {'result': ['1'], 'total': 2, 'id': 'q2'},
            {'result': [{'listing': {'price': {'currency': 'divine', 'amount': 3}}}]}
        ]
        item = dict(
            name='Grim Knot', base='Gold Ring', rarity='Rare',
            category='accessory.ring', category_label='Ring', ilvl=84,
            mods=[dict(label='+100 to maximum Life', id='life', roll=100, min=80, kind='explicit')],
        )
        opts = dict(mods=['life'], percent=90, match_base=True, use_ilvl=True, corrupted='false', status='any')
        res = main.price(item, 'Standard', opts, auto=False)
        self.assertEqual(res['bounds'], {'life': 90})
        self.assertEqual(res['scope'], 'Gold Ring')
        sent_q = req.call_args_list[0].args[1]['query']
        self.assertEqual(sent_q['type'], 'Gold Ring')
        self.assertEqual(sent_q['status'], {'option': 'any'})
        self.assertEqual(sent_q['filters']['type_filters']['filters']['ilvl'], {'min': 84})
        self.assertEqual(sent_q['filters']['misc_filters']['filters']['corrupted'], {'option': 'false'})

    def test_currency_icon_attachment(self):
        try:
            main.register_icon_url('exalted', '/gen/image/exalted.png')
            c = main.coin('exalted')
            self.assertEqual(c['icon'], 'https://web.poecdn.com/gen/image/exalted.png')
            c2 = main.coin('exalted-orb')
            self.assertEqual(c2['icon'], 'https://web.poecdn.com/gen/image/exalted.png')
        finally:
            main.ICON_URLS.clear()
            main.ICON_FILES.clear()
            main.ICON_DATA.clear()

    @patch('main.leagues', return_value=['Standard'])
    @patch('main.request')
    def test_listing_item_details(self, req, _):
        req.side_effect = [
            {'result': ['1'], 'total': 1, 'id': 'q3'},
            {'result': [{
                'listing': {'indexed': '2026-12-27T21:55:00Z', 'price': {'currency': 'divine', 'amount': 2}},
                'item': {
                    'name': 'Kraken Jack',
                    'baseType': 'Abyssal Cuirass',
                    'ilvl': 82,
                    'corrupted': True,
                    'properties': [{'name': 'Armour', 'values': [['1100', 1]]}],
                    'implicitMods': ['+20 to [Spirit]'],
                    'explicitMods': [
                        {'description': '15% increased [ItemRarity|Rarity of Items] found', 'mods': [{'tier': 'S1'}]},
                        {'description': 'Gain 5 Life per Enemy Hit with [Attack|Attacks]', 'mods': [{'tier': 'P4'}]},
                    ],
                }
            }]}
        ]
        item = dict(name='Test', base='Abyssal Cuirass', rarity='Rare', mods=[])
        res = main.price(item, 'Standard', [], auto=True)
        l = res['listings'][0]
        self.assertEqual(l['item_name'], 'Kraken Jack')
        self.assertEqual(l['base'], 'Abyssal Cuirass')
        self.assertEqual(l['ilvl'], 82)
        self.assertTrue(l['corrupted'])
        self.assertEqual(l['props'], ['Armour: 1100'])
        self.assertEqual(l['implicits'], ['+20 to Spirit'])
        self.assertEqual(l['explicits'], [
            '[S1] 15% increased Rarity of Items found',
            '[P4] Gain 5 Life per Enemy Hit with Attacks',
        ])

    def test_unload_fast_and_idle(self):
        import asyncio
        import sys
        import types

        async def run_lifecycle():
            p = main.Plugin()
            fake_decky = types.SimpleNamespace(emit=lambda *a, **k: asyncio.sleep(0))
            with patch.dict(sys.modules, {'decky': fake_decky}), \
                 patch('main.poe2_running', return_value=False), \
                 patch('main.Hotkey') as hk, \
                 patch('main.prefetch_common_icons'):
                main.ICON_DATA['chaos'] = 'data:image/png;base64,AA=='
                try:
                    await p._main()
                    await asyncio.sleep(0.05)
                    self.assertIsNone(p.monitor)
                    hk.assert_not_called()
                    t0 = main.time.monotonic()
                    await p._unload()
                    elapsed = main.time.monotonic() - t0
                    self.assertLess(elapsed, 0.5)
                    self.assertIsNone(p.watcher)
                finally:
                    main.ICON_DATA.clear()
                    main._shutting_down = False

        asyncio.run(run_lifecycle())



