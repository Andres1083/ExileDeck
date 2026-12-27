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
        run.return_value.stdout=b'{"result":[{"realm":"poe2","id":"A"}]}\n200'
        self.assertEqual(main.leagues(),['A'])
        self.assertNotIn('-k',run.call_args.args[0])

    @patch('main.urlopen')
    @patch('main.subprocess.run')
    def test_429_no_retry(self,run,open_url):
        open_url.side_effect=main.HTTPError(main.TRADE,429,'slow down',{'Retry-After':'45'},None)
        with self.assertRaisesRegex(ValueError,'45s'):
            main.request(main.TRADE+'data/leagues')
        self.assertIn('Trade',main.wait_until)
        self.assertNotIn('poe.ninja',main.wait_until)
        run.assert_not_called()

    @patch('main.urlopen')
    def test_non_json(self,open_url):
        response=open_url.return_value.__enter__.return_value
        response.status=200
        response.read.return_value=b'<html>Wi-Fi</html>'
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
        self.assertEqual(r['bounds'],{'fire':24,'life':54})
        self.assertEqual(r['attempts'],2)

    @patch('main.request')
    def test_single_priority(self,req,_):
        req.side_effect=[self.empty,self.empty,self.hit,self.offer]
        r=main.price(self.item,'Standard',[],auto=True)
        self.assertEqual(r['bounds'],{'life':54})
        self.assertEqual(r['attempts'],3)

    @patch('main.request')
    def test_base_fallback(self,req,_):
        req.side_effect=[self.empty]*3+[self.hit,self.offer]
        r=main.price(self.item,'Standard',[],auto=True)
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
        self.assertEqual(req.call_count,4)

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
