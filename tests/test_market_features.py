
import unittest
from scripts.market_features import rsi, macd, summarize_ohlcv, volatility
class MarketFeatureTests(unittest.TestCase):
    def test_rsi_bounds_and_slope_input(self):
        vals=[1,2,3,2,3,4,5,6,5,6,7,8,7,8,9,10,11,10,11,12]
        out=rsi(vals,14)
        self.assertTrue(out)
        self.assertTrue(all(0 <= x <= 100 for x in out))
    def test_macd_histogram(self):
        vals=[float(i)+((i%3)-1)*0.1 for i in range(1,60)]
        m=macd(vals)
        self.assertEqual(len(m['macd']), len(m['signal']))
        self.assertEqual(len(m['signal']), len(m['histogram']))
    def test_summarize_ohlcv(self):
        kl=[]
        for i in range(40): kl.append([0,0,0,0,str(100+i*0.2),0,0,str(1000+i*10)])
        s=summarize_ohlcv(kl)
        self.assertIn('price_returns_bps', s)
        self.assertIn('rsi', s)
        self.assertIn('macd', s)
        self.assertIsNotNone(s['volume_growth_ratio'])
if __name__=='__main__': unittest.main()
